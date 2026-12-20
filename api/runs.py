"""Background run queue and run state for the local API."""
import contextlib
import io
import json
import queue
import re
import threading
import time
import uuid
from pathlib import Path

from api import contracts as api_contracts
from pipeline import cancellation, notices
from pipeline import run as pipeline_run
from pipeline.stages import redact

TERMINAL_STATUSES = frozenset({"succeeded", "failed", "cancelled"})
TERMINAL_KINDS = frozenset({"done", "error", "cancelled"})
STEP_FIELDS = (
    "step", "status", "started_at", "ended_at", "duration_s", "title",
    "heading_count", "image_count", "code_file_count", "prompt_version",
    "chars", "layers", "profile", "profile_reason", "profile_reason_code",
    "phase", "request_sent", "tokens", "tokens_reported",
    "block_count", "warnings", "warning_entries", "summaries_kept", "summaries_dropped",
    "output_states", "message", "attempt",
)
TOKEN_KEYS = ("input", "output", "reasoning", "cache_read", "cache_write")


class RunNotFound(KeyError):
    pass


class RunNotReady(RuntimeError):
    pass


class RunAssetNotFound(RuntimeError):
    pass


class _Run:
    def __init__(self, run_id, lesson_path, adapter, model):
        self.run_id = run_id
        self.lesson_path = lesson_path
        self.lesson = lesson_path.name
        self.adapter = adapter
        self.model = model
        self.status = "queued"
        self.created_at = round(time.time(), 6)
        self.started_at = None
        self.ended_at = None
        self.error = None
        self.warnings = []
        self.warning_entries = []
        self.result_available = False
        self.blocks_path = None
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

    def _finish(self, run, status, kind, *, message=None, validation_errors=None):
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

    def start(self, lesson_path, adapter, model):
        run_id = "run-" + uuid.uuid4().hex[:16]
        run = _Run(run_id, Path(lesson_path).resolve(), adapter, model)
        with self._condition:
            if self._closed:
                raise RuntimeError("run manager is closed")
            self._runs[run_id] = run
            self._emit(run, "queued")
            self._queue.put(run_id)
            return self._public(run)

    def get(self, run_id):
        with self._lock:
            return self._public(self._require(run_id))

    def runs(self):
        with self._lock:
            return [self._public(run) for run in self._runs.values()]

    def cancel(self, run_id):
        with self._condition:
            run = self._require(run_id)
            if run.terminal:
                return self._public(run)
            run.cancel_event.set()
            if run.status == "queued":
                self._finish(run, "cancelled", "cancelled", message="Run cancelled")
            return self._public(run)

    def result(self, run_id):
        with self._lock:
            run = self._require(run_id)
            if run.status != "succeeded" or not run.result_available or run.blocks_path is None:
                raise RunNotReady(run_id)
            path = Path(run.blocks_path).resolve()
            if not path.is_file() or not path.is_relative_to(self.output_root):
                raise RunNotReady(run_id)
            warnings = list(run.warnings)
            entries = [dict(entry) for entry in run.warning_entries]
        document = json.loads(path.read_text(encoding="utf-8"))
        return {"schema_version": 1, "run_id": run_id, "blocks": document,
                "warnings": warnings, "warning_entries": entries}

    def asset(self, run_id, asset_path):
        with self._lock:
            run = self._require(run_id)
            if run.status != "succeeded" or not run.result_available or run.blocks_path is None:
                raise RunNotReady(run_id)
            run_dir = Path(run.blocks_path).resolve().parent
        root = (run_dir / "assets").resolve()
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
        text = redact(str(value))
        pairs = [(str(self.output_root), "[runs]"),
                 (str(run.lesson_path), run.lesson)]
        if event:
            if event.get("output_dir"):
                pairs.append((str(event["output_dir"]), "[run]"))
            if event.get("log_path"):
                pairs.append((str(event["log_path"]), "[log]"))
        for old, new in sorted(pairs, key=lambda pair: len(pair[0]), reverse=True):
            if old:
                text = text.replace(old, new)
        text = re.sub(r'(?<![A-Za-z0-9_:/])/(?!/)[^\n"\'<>()\[\]{}]+', "[path]", text)
        text = re.sub(r'(?<![A-Za-z0-9_])[A-Za-z]:\\[^\n"\'<>()\[\]{}]+', "[path]", text)
        return text

    def _sanitize_entries(self, run, entries, event=None):
        cleaned = []
        for item in entries or []:
            if not isinstance(item, dict) or not isinstance(item.get("code"), str):
                continue
            entry = {"code": item["code"]}
            if isinstance(item.get("detail"), str):
                entry["detail"] = self._sanitize(run, item["detail"], event)
            cleaned.append(entry)
        return cleaned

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
            else:
                payload[key] = value
        return payload

    def _execute(self, run):
        def on_event(event):
            kind = event.get("kind")
            if kind == "done":
                summary = event.get("summary") if isinstance(event.get("summary"), dict) else {}
                warnings = [self._sanitize(run, item, event) for item in summary.get("warnings", [])]
                entries = summary.get("warning_entries")
                if not isinstance(entries, list):
                    entries = notices.warning_entries(summary.get("warnings", []))
                entries = self._sanitize_entries(run, entries, event)
                bits = event.get("blocks_path")
                with self._condition:
                    if run.terminal:
                        return
                    run.warnings = warnings
                    run.warning_entries = entries
                    if bits is not None:
                        run.blocks_path = Path(bits)
                    self._finish(run, "succeeded", "done")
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
                    adapter=run.adapter, model=run.model)
            with self._condition:
                if not run.terminal:
                    run.blocks_path = Path(blocks_path)
                    self._finish(run, "succeeded", "done")
        except Exception as exc:
            with self._condition:
                if run.terminal:
                    return
                message = self._sanitize(run, str(exc) or "Run failed")
                if run.cancel_event.is_set() or str(exc) == "Run cancelled":
                    self._finish(run, "cancelled", "cancelled", message=message or "Run cancelled")
                else:
                    self._finish(run, "failed", "error", message=message or "Run failed")
