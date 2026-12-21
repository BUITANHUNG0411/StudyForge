"""Background run queue and run state for the local API."""
import contextlib
import hashlib
import io
import json
import os
import queue
import re
import shutil
import stat
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

from api import contracts as api_contracts
from pipeline import cancellation, notices
from pipeline import run as pipeline_run
from pipeline.stages import redact

TERMINAL_STATUSES = frozenset({"succeeded", "succeeded_with_errors", "failed", "cancelled"})
TERMINAL_KINDS = frozenset({"done", "error", "cancelled"})
STEP_FIELDS = (
    "step", "status", "started_at", "ended_at", "duration_s", "title",
    "heading_count", "image_count", "code_file_count", "prompt_version",
    "chars", "output_chars", "layers", "profile", "profile_reason", "profile_reason_code",
    "mode", "summary_words", "source_words", "summary_fraction", "target_words_min",
    "target_words_max", "images_used", "images_dropped", "scenes_kept", "scenes_dropped",
    "phase", "request_sent", "tokens", "tokens_reported",
    "block_count", "warnings", "warning_entries", "summaries_kept", "summaries_dropped",
    "output_states", "message", "attempt",
    "parts_total", "parts_done", "parts_running", "parts_failed", "parts", "failed_parts",
)
TOKEN_KEYS = ("input", "output", "reasoning", "cache_read", "cache_write")
_RUN_DIR_NAME = re.compile(r"^\d{8}-\d{6}-[A-Za-z0-9_]+$")
_MAX_SUMMARY_BYTES = 5_000_000
_MAX_META_BYTES = 2_000_000
_MAX_BLOCKS_BYTES = 50_000_000


class RunNotFound(KeyError):
    pass


class RunNotReady(RuntimeError):
    pass


class RunAssetNotFound(RuntimeError):
    pass


class RunActive(RuntimeError):
    pass


class RunDeleteRefused(RuntimeError):
    pass


class RunRetryUnavailable(RuntimeError):
    pass


class RunModeUnavailable(RuntimeError):
    pass


class _Run:
    def __init__(self, run_id, lesson_path, adapter, model, retry_from=None, mode="summary",
                 parallel_parts=None):
        self.run_id = run_id
        self.lesson_path = lesson_path
        self.lesson = lesson_path.name
        self.adapter = adapter
        self.model = model
        self.mode = mode
        self.parallel_parts = parallel_parts
        self.retry_from = retry_from
        self.status = "queued"
        self.created_at = round(time.time(), 6)
        self.started_at = None
        self.ended_at = None
        self.error = None
        self.warnings = []
        self.warning_entries = []
        self.failed_parts = []
        self.result_available = False
        self.blocks_path = None
        self.output_dir = None
        self.cancel_event = threading.Event()
        self.events = []
        self.terminal = False


class RunManager:
    """Single FIFO background worker; run requests queue behind the active run."""

    def __init__(self, *, output_root=None):
        self.output_root = (Path(output_root) if output_root else pipeline_run.default_output_root()).resolve()
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._runs = {}
        self._queue = queue.Queue()
        self._closed = False
        self._worker = threading.Thread(target=self._worker_loop, name="studyforge-api-worker", daemon=True)
        self._worker.start()

    def _public(self, run):
        return {
            "run_id": run.run_id,
            "lesson": run.lesson,
            "status": run.status,
            "adapter": run.adapter,
            "model": run.model,
            "mode": run.mode,
            "created_at": run.created_at,
            "started_at": run.started_at,
            "ended_at": run.ended_at,
            "error": run.error,
            "warnings": list(run.warnings),
            "warning_entries": [dict(entry) for entry in run.warning_entries],
            "result_available": run.result_available,
        }

    def _emit(self, run, kind, **fields):
        event = {
            "schema_version": 1,
            "run_id": run.run_id,
            "seq": len(run.events),
            "kind": kind,
            "timestamp": round(time.time(), 6),
        }
        event.update(fields)
        api_contracts.validate(event, "event")
        run.events.append(event)
        self._condition.notify_all()

    def _finish(self, run, status, kind, *, message=None, validation_errors=None,
                failed_parts=None):
        if run.terminal:
            return
        run.terminal = True
        run.status = status
        run.ended_at = round(time.time(), 6)
        fields = {}
        if kind == "done":
            if run.blocks_path is not None:
                path = Path(run.blocks_path).resolve()
                run.result_available = path.is_file() and path.is_relative_to(self.output_root)
            run.error = None
            if failed_parts:
                run.failed_parts = [dict(item) for item in failed_parts]
                fields["failed_parts"] = [dict(item) for item in failed_parts]
        elif kind == "cancelled":
            run.error = message or "Run cancelled"
            fields["message"] = run.error
        else:
            run.error = message or "Run failed"
            fields["message"] = run.error
            if validation_errors:
                fields["validation_errors"] = list(validation_errors)
        self._emit(run, kind, **fields)

    def _require(self, run_id):
        run = self._runs.get(run_id)
        if run is None:
            raise RunNotFound(run_id)
        return run

    def start(self, lesson_path, adapter, model, retry_from=None, mode="summary",
              parallel_parts=None):
        if mode not in ("summary", "full"):
            raise ValueError(f"unknown mode: {mode!r}")
        if parallel_parts is not None and parallel_parts not in (1, 2):
            raise ValueError("parallel_parts must be 1 or 2")
        run_id = "run-" + uuid.uuid4().hex[:16]
        run = _Run(run_id, Path(lesson_path).resolve(), adapter, model, retry_from=retry_from,
                   mode=mode, parallel_parts=parallel_parts)
        with self._condition:
            if self._closed:
                raise RuntimeError("run manager is closed")
            self._runs[run_id] = run
            self._emit(run, "queued")
            self._queue.put(run_id)
            return self._public(run)

    def _safe_run_dir(self, path):
        """Resolve a pipeline run directory strictly inside output_root without symlinks."""
        try:
            resolved = Path(path).resolve(strict=True)
        except (OSError, RuntimeError):
            return None
        if not resolved.is_relative_to(self.output_root) or resolved == self.output_root:
            return None
        relative = resolved.relative_to(self.output_root)
        if len(relative.parts) != 2 or not _RUN_DIR_NAME.match(relative.parts[1]):
            return None
        current = self.output_root
        for part in relative.parts:
            current = current / part
            try:
                info = current.lstat()
            except OSError:
                return None
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                return None
        return resolved

    def _safe_regular_file(self, path, *, max_bytes, parent):
        try:
            if path.is_symlink() or not path.is_file():
                return None
            resolved = path.resolve(strict=True)
            if resolved.parent != parent and not resolved.is_relative_to(parent):
                return None
            if path.stat().st_size > max_bytes:
                return None
            return resolved
        except (OSError, RuntimeError):
            return None

    def _sanitize_text(self, value, *, lesson_path=None, lesson="", output_dir=None, log_path=None):
        text = redact(str(value))
        pairs = [(str(self.output_root), "[runs]")]
        if lesson_path:
            pairs.append((str(lesson_path), lesson or "[lesson]"))
        if output_dir:
            pairs.append((str(output_dir), "[run]"))
        if log_path:
            pairs.append((str(log_path), "[log]"))
        for old, new in sorted(pairs, key=lambda pair: len(pair[0]), reverse=True):
            if old:
                text = text.replace(old, new)
        text = re.sub(r'(?<![A-Za-z0-9_:/])/(?!/)[^\n"\'<>()\[\]{}]+', "[path]", text)
        text = re.sub(r'(?<![A-Za-z0-9_])[A-Za-z]:\\[^\n"\'<>()\[\]{}]+', "[path]", text)
        return text

    def _sanitize_entries_text(self, entries, *, lesson_path=None, lesson="", output_dir=None, log_path=None):
        cleaned = []
        for item in entries or []:
            if not isinstance(item, dict) or not isinstance(item.get("code"), str):
                continue
            entry = {"code": item["code"]}
            if isinstance(item.get("detail"), str):
                entry["detail"] = self._sanitize_text(
                    item["detail"], lesson_path=lesson_path, lesson=lesson,
                    output_dir=output_dir, log_path=log_path)
            cleaned.append(entry)
        return cleaned

    def _load_persisted(self, lesson_dir_name, run_name, run_dir):
        summary_path = self._safe_regular_file(
            run_dir / "summary.json", max_bytes=_MAX_SUMMARY_BYTES, parent=run_dir)
        if summary_path is None:
            return None
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            return None
        if not isinstance(summary, dict):
            return None
        status = {"done": "succeeded", "done_with_errors": "succeeded_with_errors",
                  "failed": "failed", "cancelled": "cancelled"}.get(summary.get("status"))
        if status is None:
            return None
        lesson = ""
        source_path = None
        meta = {}
        meta_path = self._safe_regular_file(run_dir / "meta.json", max_bytes=_MAX_META_BYTES, parent=run_dir)
        if meta_path is not None:
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                meta = {}
            if isinstance(meta, dict):
                raw_lesson = meta.get("lesson")
                if isinstance(raw_lesson, str) and raw_lesson.strip():
                    lesson = Path(raw_lesson.strip()).name
                raw_source = meta.get("source_path")
                if isinstance(raw_source, str) and raw_source:
                    source_path = raw_source
        if not lesson:
            lesson = lesson_dir_name
        raw_mode = summary.get("mode") if summary.get("mode") in ("summary", "full") else None
        if raw_mode is None and isinstance(meta, dict) and meta.get("run_mode") in ("summary", "full"):
            raw_mode = meta.get("run_mode")
        run_mode = raw_mode or "full"
        adapter = summary.get("adapter")
        if not isinstance(adapter, str) or not adapter.strip():
            adapter = "unknown"
        model = summary.get("model") or summary.get("requested_model")
        if not isinstance(model, str) or not model.strip():
            model = "unknown"
        raw_warnings = summary.get("warnings")
        if not isinstance(raw_warnings, list):
            raw_warnings = []
        warnings = [self._sanitize_text(
            item, lesson_path=source_path, lesson=lesson, output_dir=run_dir,
            log_path=run_dir / "logs" / "run.log")
            for item in raw_warnings if isinstance(item, str)]
        raw_entries = summary.get("warning_entries")
        if not isinstance(raw_entries, list):
            raw_entries = notices.warning_entries(warnings)
        entries = self._sanitize_entries_text(
            raw_entries, lesson_path=source_path, lesson=lesson, output_dir=run_dir,
            log_path=run_dir / "logs" / "run.log")
        try:
            stamp = datetime.strptime(run_name[:15], "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            stamp = summary_path.stat().st_mtime
        error = summary.get("error")
        error = self._sanitize_text(
            error, lesson_path=source_path, lesson=lesson, output_dir=run_dir,
            log_path=run_dir / "logs" / "run.log") if error else None
        blocks_path = self._safe_regular_file(
            run_dir / "blocks.json", max_bytes=_MAX_BLOCKS_BYTES, parent=run_dir)
        result_available = status in ("succeeded", "succeeded_with_errors") and blocks_path is not None
        relative = run_dir.relative_to(self.output_root).as_posix()
        run_id = "run-" + hashlib.sha256(relative.encode("utf-8")).hexdigest()[:24]
        return {
            "run_id": run_id,
            "lesson": lesson,
            "status": status,
            "adapter": adapter,
            "model": model,
            "mode": run_mode,
            "created_at": round(stamp, 6),
            "started_at": round(stamp, 6),
            "ended_at": round(stamp, 6),
            "error": error,
            "warnings": warnings,
            "warning_entries": entries,
            "result_available": result_available,
        }

    def _scan_persisted(self):
        entries = []
        if not self.output_root.is_dir() or self.output_root.is_symlink():
            return entries
        try:
            lesson_entries = sorted(os.scandir(self.output_root), key=lambda entry: entry.name)
        except OSError:
            return entries
        for lesson_entry in lesson_entries:
            if lesson_entry.is_symlink() or not lesson_entry.is_dir(follow_symlinks=False):
                continue
            try:
                run_entries = sorted(os.scandir(lesson_entry.path), key=lambda entry: entry.name)
            except OSError:
                continue
            for run_entry in run_entries:
                if run_entry.is_symlink() or not run_entry.is_dir(follow_symlinks=False):
                    continue
                if not _RUN_DIR_NAME.match(run_entry.name):
                    continue
                run_dir = self._safe_run_dir(Path(run_entry.path))
                if run_dir is None:
                    continue
                try:
                    public = self._load_persisted(lesson_entry.name, run_entry.name, run_dir)
                except OSError:
                    public = None
                if public is not None:
                    entries.append((public, run_dir))
        entries.sort(key=lambda item: (item[0]["created_at"], item[0]["run_id"]))
        return entries

    def _persisted_entry(self, run_id):
        for public, run_dir in self._scan_persisted():
            if public["run_id"] == run_id:
                return public, run_dir
        return None

    def get(self, run_id):
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None:
                return self._public(run)
        entry = self._persisted_entry(run_id)
        if entry is None:
            raise RunNotFound(run_id)
        return entry[0]

    def runs(self):
        with self._lock:
            in_memory = [self._public(run) for run in self._runs.values()]
            known_dirs = {
                run.output_dir for run in self._runs.values()
                if isinstance(run.output_dir, Path)
            }
        persisted = [
            public for public, run_dir in self._scan_persisted()
            if run_dir not in known_dirs
        ]
        combined = in_memory + persisted
        ids = set()
        unique = []
        for item in combined:
            if item["run_id"] in ids:
                continue
            ids.add(item["run_id"])
            unique.append(item)
        unique.sort(key=lambda item: (item["created_at"], item["run_id"]))
        return unique

    def retry_info(self, run_id):
        """Return the stored source/adapter/model and run directory for retrying failed parts."""
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None:
                if not run.terminal:
                    raise RunActive(run_id)
                if run.status != "succeeded_with_errors" or not run.failed_parts:
                    raise RunRetryUnavailable(run_id)
                target = run.output_dir
                source_path = run.lesson_path
                adapter, model = run.adapter, run.model
                mode = run.mode
                parallel_parts = run.parallel_parts
            else:
                entry = self._persisted_entry(run_id)
                if entry is None:
                    raise RunNotFound(run_id)
                public, persisted_dir = entry
                if public["status"] != "succeeded_with_errors" \
                        or not self._persisted_failed_parts(persisted_dir):
                    raise RunRetryUnavailable(run_id)
                target = persisted_dir
                meta_path = self._safe_regular_file(
                    persisted_dir / "meta.json", max_bytes=_MAX_META_BYTES, parent=persisted_dir)
                if meta_path is None:
                    raise RunRetryUnavailable(run_id)
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                except (OSError, UnicodeDecodeError, ValueError):
                    raise RunRetryUnavailable(run_id) from None
                if not isinstance(meta, dict) or not isinstance(meta.get("source_path"), str):
                    raise RunRetryUnavailable(run_id)
                source_path = Path(meta["source_path"])
                adapter, model = public["adapter"], public["model"]
                mode = public["mode"]
                raw_parallel = meta.get("parallel_parts")
                parallel_parts = raw_parallel if raw_parallel in (1, 2) else None
        if target is None:
            raise RunRetryUnavailable(run_id)
        resolved = self._safe_run_dir(target)
        if resolved is None:
            raise RunRetryUnavailable(run_id)
        return {"source_path": Path(source_path), "adapter": adapter, "model": model,
                "run_dir": resolved, "mode": mode, "parallel_parts": parallel_parts}

    def other_mode_info(self, run_id):
        """Stored source/adapter/model for generating the other mode of a successful run."""
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None:
                if not run.terminal:
                    raise RunActive(run_id)
                if run.status not in ("succeeded", "succeeded_with_errors") or not run.result_available:
                    raise RunModeUnavailable(run_id)
                return {"source_path": run.lesson_path, "adapter": run.adapter,
                        "model": run.model, "parallel_parts": run.parallel_parts}
            entry = self._persisted_entry(run_id)
            if entry is None:
                raise RunNotFound(run_id)
            public, persisted_dir = entry
            if public["status"] not in ("succeeded", "succeeded_with_errors") or not public["result_available"]:
                raise RunModeUnavailable(run_id)
            meta_path = self._safe_regular_file(
                persisted_dir / "meta.json", max_bytes=_MAX_META_BYTES, parent=persisted_dir)
            if meta_path is None:
                raise RunModeUnavailable(run_id)
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                raise RunModeUnavailable(run_id) from None
            if not isinstance(meta, dict) or not isinstance(meta.get("source_path"), str):
                raise RunModeUnavailable(run_id)
            # Runs persisted before parallel_parts was recorded fall back to the
            # config default; only an explicit recorded 1|2 choice is reused.
            raw_parallel = meta.get("parallel_parts")
            return {"source_path": Path(meta["source_path"]), "adapter": public["adapter"],
                    "model": public["model"],
                    "parallel_parts": raw_parallel if raw_parallel in (1, 2) else None}

    def cancel(self, run_id):
        with self._condition:
            run = self._require(run_id)
            if run.terminal:
                return self._public(run)
            run.cancel_event.set()
            if run.status == "queued":
                self._finish(run, "cancelled", "cancelled", message="Run cancelled")
            return self._public(run)

    def delete(self, run_id):
        with self._condition:
            run = self._runs.get(run_id)
            if run is not None:
                if not run.terminal:
                    raise RunActive(run_id)
                target = run.output_dir
                if target is None and run.blocks_path is not None:
                    target = Path(run.blocks_path).parent
            else:
                entry = self._persisted_entry(run_id)
                if entry is None:
                    raise RunNotFound(run_id)
                _public, target = entry
        if target is not None:
            resolved = self._safe_run_dir(target)
            if resolved is None:
                raise RunDeleteRefused(run_id)
            if not resolved.is_dir() or resolved.is_symlink():
                raise RunDeleteRefused(run_id)
            summary_path = self._safe_regular_file(
                resolved / "summary.json", max_bytes=_MAX_SUMMARY_BYTES, parent=resolved)
            if summary_path is None:
                raise RunDeleteRefused(run_id)
            try:
                shutil.rmtree(resolved)
            except OSError as exc:
                raise RunDeleteRefused(run_id) from exc
        with self._condition:
            self._runs.pop(run_id, None)
        return {"schema_version": 1, "run_id": run_id, "deleted": True}

    def _failed_parts_payload(self, run, items, event=None):
        cleaned = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            part = item.get("part")
            if type(part) is not int or part < 1:
                continue
            heading = self._sanitize(run, item.get("heading") or f"Part {part}", event)
            cause = self._sanitize(run, item.get("cause") or "generation failed", event)
            block_id = item.get("block_id")
            if not isinstance(block_id, str) or not block_id:
                continue
            entry = {"part": part, "heading": heading, "cause": cause, "block_id": block_id}
            attempts = item.get("attempts")
            if type(attempts) is int and attempts >= 1:
                entry["attempts"] = attempts
            cleaned.append(entry)
        return cleaned

    def _persisted_failed_parts(self, run_dir):
        summary_path = self._safe_regular_file(
            run_dir / "summary.json", max_bytes=_MAX_SUMMARY_BYTES, parent=run_dir)
        if summary_path is None:
            return []
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            return []
        if not isinstance(summary, dict) or not isinstance(summary.get("failed_parts"), list):
            return []
        lesson = ""
        source_path = None
        meta_path = self._safe_regular_file(run_dir / "meta.json", max_bytes=_MAX_META_BYTES,
                                            parent=run_dir)
        if meta_path is not None:
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                meta = {}
            if isinstance(meta, dict):
                if isinstance(meta.get("lesson"), str):
                    lesson = Path(meta["lesson"].strip()).name
                if isinstance(meta.get("source_path"), str):
                    source_path = meta["source_path"]
        cleaned = []
        for item in summary["failed_parts"]:
            if not isinstance(item, dict):
                continue
            part = item.get("part")
            block_id = item.get("block_id")
            if type(part) is not int or part < 1 or not isinstance(block_id, str) or not block_id:
                continue
            entry = {
                "part": part,
                "heading": self._sanitize_text(item.get("heading") or "", lesson_path=source_path,
                                               lesson=lesson, output_dir=run_dir,
                                               log_path=run_dir / "logs" / "run.log"),
                "cause": self._sanitize_text(item.get("cause") or "", lesson_path=source_path,
                                             lesson=lesson, output_dir=run_dir,
                                             log_path=run_dir / "logs" / "run.log"),
                "block_id": block_id,
            }
            attempts = item.get("attempts")
            if type(attempts) is int and attempts >= 1:
                entry["attempts"] = attempts
            cleaned.append(entry)
        return cleaned

    def result(self, run_id):
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None:
                if run.status not in ("succeeded", "succeeded_with_errors") or not run.result_available or run.blocks_path is None:
                    raise RunNotReady(run_id)
                path = Path(run.blocks_path).resolve()
                if not path.is_file() or not path.is_relative_to(self.output_root):
                    raise RunNotReady(run_id)
                warnings = list(run.warnings)
                entries = [dict(entry) for entry in run.warning_entries]
                document = json.loads(path.read_text(encoding="utf-8"))
                return {"schema_version": 1, "run_id": run_id, "mode": run.mode,
                        "blocks": document, "warnings": warnings,
                        "warning_entries": entries,
                        "failed_parts": [dict(item) for item in run.failed_parts]}
        entry = self._persisted_entry(run_id)
        if entry is None:
            raise RunNotFound(run_id)
        public, run_dir = entry
        if public["status"] not in ("succeeded", "succeeded_with_errors") or not public["result_available"]:
            raise RunNotReady(run_id)
        blocks_path = self._safe_regular_file(
            run_dir / "blocks.json", max_bytes=_MAX_BLOCKS_BYTES, parent=run_dir)
        if blocks_path is None:
            raise RunNotReady(run_id)
        try:
            document = json.loads(blocks_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            raise RunNotReady(run_id) from None
        return {"schema_version": 1, "run_id": run_id, "mode": public["mode"],
                "blocks": document, "warnings": list(public["warnings"]),
                "warning_entries": [dict(entry) for entry in public["warning_entries"]],
                "failed_parts": self._persisted_failed_parts(run_dir)}

    def asset(self, run_id, asset_path):
        with self._lock:
            run = self._runs.get(run_id)
            if run is not None:
                if run.status not in ("succeeded", "succeeded_with_errors") or not run.result_available or run.blocks_path is None:
                    raise RunNotReady(run_id)
                run_dir = Path(run.blocks_path).resolve().parent
            else:
                run_dir = None
        if run_dir is None:
            entry = self._persisted_entry(run_id)
            if entry is None:
                raise RunNotFound(run_id)
            public, persisted_dir = entry
            if public["status"] not in ("succeeded", "succeeded_with_errors") or not public["result_available"]:
                raise RunNotReady(run_id)
            run_dir = persisted_dir
        assets_root = run_dir / "assets"
        if assets_root.is_symlink() or not assets_root.is_dir():
            raise RunAssetNotFound(run_id)
        root = assets_root.resolve()
        if not root.is_relative_to(run_dir):
            raise RunAssetNotFound(run_id)
        if not isinstance(asset_path, str) or not asset_path or "\x00" in asset_path or "\\" in asset_path:
            raise RunAssetNotFound(run_id)
        relative = Path(asset_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise RunAssetNotFound(run_id)
        try:
            candidate = (root / relative).resolve(strict=True)
        except (OSError, RuntimeError):
            raise RunAssetNotFound(run_id) from None
        if not candidate.is_relative_to(root) or not candidate.is_file():
            raise RunAssetNotFound(run_id)
        content_type = {
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }.get(candidate.suffix.lower())
        if content_type is None or candidate.stat().st_size > 50_000_000:
            raise RunAssetNotFound(run_id)
        try:
            data = candidate.read_bytes()
        except OSError:
            raise RunAssetNotFound(run_id) from None
        return data, content_type

    def wait_events(self, run_id, after_seq, timeout=0.5):
        with self._condition:
            run = self._require(run_id)
            pending = [event for event in run.events if event["seq"] >= after_seq]
            if pending or run.terminal:
                return pending, run.terminal
            self._condition.wait(timeout)
            pending = [event for event in run.events if event["seq"] >= after_seq]
            return pending, run.terminal

    def close(self):
        with self._condition:
            if self._closed:
                return
            self._closed = True
            for run in self._runs.values():
                if not run.terminal:
                    run.cancel_event.set()
                    if run.status == "queued":
                        self._finish(run, "cancelled", "cancelled", message="Run cancelled")
            self._queue.put(None)
            self._condition.notify_all()
        self._worker.join(timeout=5)

    def _worker_loop(self):
        while True:
            run_id = self._queue.get()
            if run_id is None:
                return
            with self._condition:
                run = self._runs.get(run_id)
                if run is None or run.status == "cancelled":
                    continue
                cancellation.install(run.cancel_event)
                run.status = "running"
                run.started_at = round(time.time(), 6)
                self._emit(run, "started")
            try:
                self._execute(run)
            finally:
                cancellation.install(None)

    def _sanitize(self, run, value, event=None):
        return self._sanitize_text(
            value, lesson_path=run.lesson_path, lesson=run.lesson,
            output_dir=event.get("output_dir") if event else None,
            log_path=event.get("log_path") if event else None)

    def _sanitize_entries(self, run, entries, event=None):
        return self._sanitize_entries_text(
            entries, lesson_path=run.lesson_path, lesson=run.lesson,
            output_dir=event.get("output_dir") if event else None,
            log_path=event.get("log_path") if event else None)

    def _step_payload(self, run, event):
        payload = {}
        for key in STEP_FIELDS:
            if key not in event:
                continue
            value = event[key]
            if key == "warnings":
                payload[key] = [self._sanitize(run, item, event) for item in value]
            elif key == "warning_entries":
                payload[key] = self._sanitize_entries(run, value, event)
            elif key == "message":
                payload[key] = self._sanitize(run, value, event)
            elif key == "tokens":
                if isinstance(value, dict):
                    payload[key] = {name: value.get(name) for name in TOKEN_KEYS
                                    if name in value}
                else:
                    payload[key] = None
            elif key == "output_states":
                if isinstance(value, dict):
                    payload[key] = {name: value.get(name, 0) for name in ("known_empty", "unknown")}
            elif key == "parts":
                if isinstance(value, list):
                    cleaned = []
                    for item in value:
                        if not isinstance(item, dict) or type(item.get("part")) is not int:
                            continue
                        entry = {"part": item["part"],
                                 "heading": self._sanitize(run, str(item.get("heading") or ""), event),
                                 "status": item.get("status")}
                        if type(item.get("level")) is int:
                            entry["level"] = item["level"]
                        if "started_at" in item:
                            entry["started_at"] = item["started_at"]
                        if "elapsed_s" in item:
                            entry["elapsed_s"] = item["elapsed_s"]
                        if type(item.get("attempt")) is int:
                            entry["attempt"] = item["attempt"]
                        if type(item.get("prompt_chars")) is int:
                            entry["prompt_chars"] = item["prompt_chars"]
                        if isinstance(item.get("message"), str) and item["message"]:
                            entry["message"] = self._sanitize(run, item["message"], event)
                        cleaned.append(entry)
                    payload[key] = cleaned
            elif key == "failed_parts":
                payload[key] = self._failed_parts_payload(run, value, event)
            else:
                payload[key] = value
        return payload

    def _execute(self, run):
        def remember_output_dir(value):
            if not value:
                return
            try:
                candidate = Path(value).resolve()
            except (OSError, RuntimeError):
                return
            if candidate.is_relative_to(self.output_root) and candidate != self.output_root:
                run.output_dir = candidate

        def on_event(event):
            kind = event.get("kind")
            remember_output_dir(event.get("output_dir"))
            if kind == "done":
                summary = event.get("summary") if isinstance(event.get("summary"), dict) else {}
                warnings = [self._sanitize(run, item, event) for item in summary.get("warnings", [])]
                entries = summary.get("warning_entries")
                if not isinstance(entries, list):
                    entries = notices.warning_entries(summary.get("warnings", []))
                entries = self._sanitize_entries(run, entries, event)
                bits = event.get("blocks_path")
                failed_parts = self._failed_parts_payload(
                    run, event.get("failed_parts") or summary.get("failed_parts") or [], event)
                with self._condition:
                    if run.terminal:
                        return
                    run.warnings = warnings
                    run.warning_entries = entries
                    if bits is not None:
                        run.blocks_path = Path(bits)
                        remember_output_dir(Path(bits).parent)
                    status = "succeeded_with_errors" if (
                        summary.get("status") == "done_with_errors" or failed_parts
                    ) else "succeeded"
                    self._finish(run, status, "done", failed_parts=failed_parts)
                return
            if kind == "error":
                summary = event.get("summary") if isinstance(event.get("summary"), dict) else {}
                warnings = [self._sanitize(run, item, event) for item in summary.get("warnings", [])]
                entries = summary.get("warning_entries")
                if not isinstance(entries, list):
                    entries = notices.warning_entries(summary.get("warnings", []))
                entries = self._sanitize_entries(run, entries, event)
                message = self._sanitize(run, event.get("message") or summary.get("error") or "Run failed", event)
                errors = event.get("validation_errors") or summary.get("validation_errors") or []
                errors = [self._sanitize(run, item, event) for item in errors]
                cancelled = run.cancel_event.is_set() or summary.get("status") == "cancelled"
                with self._condition:
                    if run.terminal:
                        return
                    run.warnings = warnings
                    run.warning_entries = entries
                    if cancelled:
                        self._finish(run, "cancelled", "cancelled", message=message or "Run cancelled")
                    else:
                        self._finish(run, "failed", "error", message=message or "Run failed",
                                     validation_errors=errors)
                return
            with self._condition:
                if run.terminal:
                    return
                if kind == "stage":
                    self._emit(run, "stage", stage=str(event.get("stage") or "input"))
                elif kind == "master_prompt":
                    self._emit(run, "master_prompt", text=str(event.get("text") or ""))
                elif kind == "review_round":
                    self._emit(run, "review_round", attempt=max(0, int(event.get("attempt", 0))))
                elif kind == "step":
                    self._emit(run, "step", **self._step_payload(run, event))
                elif kind == "progress":
                    self._emit(run, "progress", **self._step_payload(run, event))
                elif kind == "warning":
                    message = event.get("message") or ""
                    entries = event.get("warning_entries")
                    if not isinstance(entries, list) or not entries:
                        entries = notices.warning_entries([message])
                    self._emit(run, "warning", message=self._sanitize(run, message, event),
                               warning_entries=self._sanitize_entries(run, entries, event))

        try:
            with contextlib.redirect_stdout(io.StringIO()):
                blocks_path = pipeline_run.main(
                    run.lesson_path, on_event, output_root=self.output_root,
                    adapter=run.adapter, model=run.model, retry_from=run.retry_from,
                    mode=run.mode, max_parallel=run.parallel_parts)
            with self._condition:
                if not run.terminal:
                    run.blocks_path = Path(blocks_path)
                    status = "succeeded_with_errors" if run.failed_parts else "succeeded"
                    self._finish(run, status, "done", failed_parts=run.failed_parts)
        except Exception as exc:
            with self._condition:
                if run.terminal:
                    return
                message = self._sanitize(run, str(exc) or "Run failed")
                if run.cancel_event.is_set() or str(exc) == "Run cancelled":
                    self._finish(run, "cancelled", "cancelled", message=message or "Run cancelled")
                else:
                    self._finish(run, "failed", "error", message=message or "Run failed")
