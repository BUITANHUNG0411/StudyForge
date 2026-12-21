"""Vertical slice: lesson.md -> master prompt -> blocks.json. Usage: python3 -m pipeline.run samples/vi-gpio/lesson.md"""
import concurrent.futures, hashlib, json, os, re, shutil, sys, tempfile, threading, time, tomllib
from datetime import datetime
from pathlib import Path
from pipeline import inputs, stages, cancellation, notices, schema, splitting, contracts, headings
from pipeline.stages import redact
from backends import select_adapter
from backends.base import GenerationTimeout

ROOT = Path(__file__).resolve().parent.parent

def default_output_root():
    """Use the repo out/ in source; frozen installers write to user data."""
    override = os.environ.get("STUDYFORGE_OUTPUT_ROOT")
    if override:
        return Path(override)
    if getattr(sys, "frozen", False):
        data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        return data_home / "studyforge" / "out"
    return ROOT / "out"

def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip()


def universal_rules():
    return section((ROOT / "profiles" / "universal.md").read_text(encoding="utf-8"),
                   "Universal content rules (all subjects)")


def summary_rules():
    return section((ROOT / "profiles" / "universal.md").read_text(encoding="utf-8"),
                   "Summary mode content rules")


def _summary_plan(md_text, md_path):
    """Single whole-lesson part for Summary mode so the model sees the full source."""
    lines = md_text.splitlines(keepends=True) or [""]
    title = _lesson_title(md_text, md_path)
    outline = [{"level": node["level"], "title": node["title"]}
               for node in stages.source_outline(md_text)]
    part = splitting.Part(1, title, 1, 0, len(lines), md_text, len(md_text), [], heading_line=0)
    return splitting.SplitPlan(title=title, outline=outline, parts=[part])


def main(md_path, on_event=None, *, output_root=None, adapter=None, model=None, retry_from=None,
         mode="summary", max_parallel=None):
    """Return a blocks.json path for a file, or ordered paths for a folder.

    `adapter` and `model` override ``config.toml`` for this run only; unknown
    selections raise instead of falling back to another CLI or model.
    `retry_from` is a previous completed-with-errors run directory: its
    successful parts are reused and only its failed parts are generated again.
    `mode` is "summary" (default) or "full"; `max_parallel` overrides
    `[flow].max_parallel_generate` for this run only.
    """
    if mode not in ("summary", "full"):
        raise ValueError(f"unknown mode: {mode!r}")
    if max_parallel is not None and (type(max_parallel) is not int or max_parallel < 1):
        raise ValueError("max_parallel must be a positive integer")
    path = Path(md_path).absolute()
    output_root = Path(output_root or default_output_root()).absolute()
    if not path.is_dir():
        return _one(path, output_root, on_event, adapter=adapter, model=model, retry_from=retry_from,
                    mode=mode, max_parallel=max_parallel)
    try:
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        selected_adapter, selected_model, _module = select_adapter(cfg, adapter, model)
        lessons = inputs.load(path, cfg["input"], exclude=output_root)
    except Exception as exc:
        if on_event is not None:
            on_event(dict(kind="error", stage="input", output_dir=None, log_path=None, message=redact(str(exc))))
        raise
    names = [lesson.path.relative_to(path).as_posix() for lesson in lessons]
    folder_hashes = _folder_source_hashes(path)
    return [_one(lesson.path, output_root, on_event, lesson, names, name,
                 source_root=path, folder_hashes=folder_hashes,
                 adapter=selected_adapter, model=selected_model,
                 mode=mode, max_parallel=max_parallel)
            for lesson, name in zip(lessons, names, strict=True)]


_TOKEN_KEYS = ("input", "output", "reasoning", "cache_read", "cache_write")


def _aggregate_usage(results, requested_model):
    """Aggregate event-reported usage. Unreported fields stay None (unknown)."""
    actual_models, models_seen = [], []
    tokens = {key: None for key in _TOKEN_KEYS}
    tokens_reported = False
    cost_reported = False
    cost = 0.0
    aux = None
    for result in results:
        if not isinstance(result, dict):
            continue
        actual = result.get("actual_model")
        if isinstance(actual, str) and actual and actual not in actual_models:
            actual_models.append(actual)
        seen = result.get("models_seen")
        if isinstance(seen, list):
            for item in seen:
                if isinstance(item, dict):
                    entry = {"provider": item.get("provider"), "model": item.get("model")}
                    if entry not in models_seen:
                        models_seen.append(entry)
        toks = result.get("tokens")
        if isinstance(toks, dict):
            for key in _TOKEN_KEYS:
                value = toks.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    tokens[key] = (tokens[key] or 0) + value
                    tokens_reported = True
        value = result.get("cost")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            cost += float(value)
            cost_reported = True
        if isinstance(result.get("auxiliary_requests"), int) and not isinstance(result.get("auxiliary_requests"), bool):
            aux = (aux or 0) + result["auxiliary_requests"]
    actual_model = actual_models[0] if len(actual_models) == 1 else None
    return {
        "requested_model": requested_model,
        "actual_model": actual_model,
        "models_seen": models_seen,
        "tokens": tokens if tokens_reported else {key: None for key in _TOKEN_KEYS},
        "tokens_reported": tokens_reported,
        "reported_cost": cost if cost_reported else None,
        "cost_reported": cost_reported,
        "auxiliary_requests": aux,
    }


class _StepTracker:
    """Structured step events for the run timeline. Running updates are live
    only; finalized step records (started_at/ended_at/duration_s/facts) are
    appended to state["events"] and persisted in summary.json."""

    def __init__(self, emit, state):
        self.emit = emit
        self.state = state
        self.current = None
        self._lock = threading.RLock()

    def _send(self, step, status, started_at, ended_at, duration_s, **facts):
        payload = {"step": step, "status": status, "started_at": started_at,
                   "ended_at": ended_at, "duration_s": duration_s}
        payload.update(facts)
        self.emit("step", **payload)
        if status in ("done", "failed", "cancelled"):
            record = {"kind": "step", **payload}
            self.state.setdefault("events", []).append(record)

    def start(self, step, **facts):
        with self._lock:
            now = round(time.time(), 6)
            self.current = {"step": step, "started_at": now}
            self._send(step, "running", now, None, None, **facts)

    def update(self, step, **facts):
        with self._lock:
            if not self.current or self.current["step"] != step:
                return
            now = time.time()
            started = self.current["started_at"]
            self._send(step, "running", started, None, round(max(0.0, now - started), 3), **facts)

    def progress(self, step, **facts):
        """Live measured progress for an active step; never persisted to summary."""
        with self._lock:
            if not self.current or self.current["step"] != step:
                return
            now = time.time()
            started = self.current["started_at"]
            payload = {"step": step, "status": "running", "started_at": started,
                       "duration_s": round(max(0.0, now - started), 3)}
            payload.update(facts)
            self.emit("progress", **payload)

    def finish(self, step, status="done", **facts):
        with self._lock:
            now = time.time()
            if self.current and self.current["step"] == step:
                started = self.current["started_at"]
                self.current = None
            else:
                started = now
            self._send(step, status, round(started, 6), round(now, 6),
                       round(max(0.0, now - started), 3), **facts)

    def fail(self, exc, status="failed"):
        with self._lock:
            if not self.current:
                return
            step = self.current["step"]
            lines = redact(str(exc)).strip().splitlines()
            message = (lines[0] if lines else status)[:200]
            self.finish(step, status=status, message=message)


def _lesson_title(md_text, md_path):
    return next((line[2:].strip() for line in md_text.splitlines() if line.startswith("# ")),
                md_path.stem)


def _read_facts(lesson):
    md = lesson.path
    md_text = lesson.sources[md.name]
    return {
        "title": _lesson_title(md_text, md),
        "heading_count": len(stages.source_outline(md_text)),
        "image_count": len(lesson.assets),
        "code_file_count": max(0, len(lesson.sources) - 1),
        "warnings": list(lesson.warnings),
        "warning_entries": notices.warning_entries(lesson.warnings),
    }


def _read_json_mapping(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _folder_source_hashes(root):
    root = Path(root).resolve()
    hashes = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        if path.suffix.lower() not in (inputs.IMAGES | {".md"}) and not inputs.is_code_path(path):
            continue
        hashes[path.relative_to(root).as_posix()] = _sha256_file(path)
    return hashes


def _source_meta_fields(md, lesson, *, folder_input=False, source_root=None, folder_hashes=None):
    md = Path(md).resolve()
    files = {md.name: md}
    for name in lesson.sources:
        if name != md.name:
            files[name] = (md.parent / name).resolve()
    hashes = {}
    for name, path in files.items():
        if path.is_file():
            hashes[name] = _sha256_file(path)
    if folder_input:
        if source_root is not None:
            root = Path(source_root).resolve()
            hashes = dict(folder_hashes) if folder_hashes is not None else _folder_source_hashes(root)
        fields = {"source_path": str(md), "source_sha256": hashes}
        if source_root is not None:
            fields["source_root"] = str(Path(source_root).resolve())
        return fields
    fields = {"source_path": str(md), "source_sha256": hashes.get(md.name, "")}
    if len(hashes) > 1:
        fields["source_files_sha256"] = hashes
    return fields


def _latest_attempt_file(run_dir):
    candidates = []
    for path in Path(run_dir).glob("attempt*.raw.txt"):
        match = re.fullmatch(r"attempt(\d+)\.raw\.txt", path.name)
        if match and not path.is_symlink() and path.is_file():
            candidates.append((int(match.group(1)), path))
    return max(candidates)[1] if candidates else None


def _resolve_override_source(value, old_meta):
    if not value:
        return None
    path = Path(str(value)).expanduser()
    if path.is_dir():
        lesson = old_meta.get("lesson")
        if not isinstance(lesson, str) or not lesson.strip():
            return None
        path = path / lesson
    try:
        path = path.resolve(strict=True)
    except (OSError, ValueError):
        return None
    return path if path.is_file() else None


def _verify_hash_map(base_dir, mapping):
    if not isinstance(mapping, dict) or not mapping:
        return False
    base = Path(base_dir)
    for name, expected in mapping.items():
        if not isinstance(name, str) or not isinstance(expected, str):
            return False
        candidate = Path(name)
        if not candidate.is_absolute():
            candidate = base / candidate
        try:
            candidate = candidate.resolve(strict=True)
        except (OSError, ValueError):
            return False
        if not candidate.is_file() or _sha256_file(candidate) != expected:
            return False
    return True


def _build_summary(state, status, stage):
    requested = state.get("requested_model")
    usage = _aggregate_usage(state.get("results", []), requested)
    summary = {
        "status": status,
        "stage": stage,
        "adapter": state.get("adapter"),
        "requested_model": requested,
        "actual_model": usage["actual_model"],
        "models_seen": usage["models_seen"],
        "model": requested or "",
        "pipeline_requests": int(state.get("pipeline_requests", 0)),
        "ai_requests": int(state.get("pipeline_requests", 0)),
        "auxiliary_requests": usage["auxiliary_requests"],
        "auxiliary_requests_reported": usage["auxiliary_requests"] is not None,
        "context_window": int(state.get("context_window", 0) or 0),
        "mode": state.get("mode", "full"),
        "split": bool(state.get("split", False)),
        "parts": [dict(part) for part in state.get("parts", [])],
        "failed_parts": [dict(part) for part in state.get("failed_parts", [])],
        "fix_rounds": state.get("fix_rounds"),
        "tokens": usage["tokens"],
        "tokens_reported": usage["tokens_reported"],
        "reported_cost": usage["reported_cost"],
        "cost_reported": usage["cost_reported"],
        "elapsed_s": round(time.monotonic() - state["started"], 3),
        "prompt_version": state.get("prompt_version", stages.PROMPT_VERSION),
        "profile": state.get("profile"),
        "profile_reason": state.get("profile_reason"),
        "profile_reason_code": state.get("profile_reason_code"),
        "warnings": list(state.get("warnings", [])),
        "warning_entries": list(state.get("warning_entries", [])),
        "validation_errors": list(state.get("validation_errors", [])),
        "error": state.get("error"),
        "events": [dict(event) for event in state.get("events", [])],
    }
    for key in ("revalidated_from", "source_verified", "retried_from"):
        if key in state:
            summary[key] = state[key]
    return summary


def _write_summary(out, summary):
    if out is not None:
        try:
            (Path(out) / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        except OSError:
            pass


def _one(md, output_root, on_event, lesson=None, batch=None, name=None, source_root=None,
         folder_hashes=None, adapter=None, model=None, retry_from=None, mode="summary",
         max_parallel=None):
    if mode not in ("summary", "full"):
        raise ValueError(f"unknown mode: {mode!r}")
    stage = "input"
    out = log_path = None
    state = {"started": time.monotonic(), "results": [], "warnings": [],
             "warning_entries": [],
             "validation_errors": [], "pipeline_requests": 0, "fix_rounds": None,
             "context_window": 0, "mode": mode, "split": False, "parts": [], "failed_parts": [],
             "adapter": None, "requested_model": None, "error": None, "events": [],
             "profile": None, "profile_reason": None, "profile_reason_code": None}
    emit_lock = threading.RLock()

    def emit(kind, **payload):
        if on_event is not None:
            with emit_lock:
                on_event(dict(kind=kind, stage=stage, output_dir=out, log_path=log_path, **payload))

    def change_stage(name):
        nonlocal stage
        cancellation.check()
        stage = name
        emit("stage")

    steps = _StepTracker(emit, state)
    try:
        if ".." in md.parts:
            raise ValueError("select a lesson without parent components")
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        selected_adapter, selected_model, _module = select_adapter(cfg, adapter, model)
        cfg.setdefault("backend", {})["adapter"] = selected_adapter
        cfg["backend"]["model"] = selected_model
        if max_parallel is not None:
            cfg["flow"]["max_parallel_generate"] = int(max_parallel)
        state["adapter"] = selected_adapter
        parent = output_root / md.parent.name
        parent.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=parent))
        (out / "logs").mkdir()
        path = out / "logs" / "run.log"
        with path.open("w", encoding="utf-8") as stream:
            log_path = path

            def log(message):
                message = redact(message)
                print(message, flush=True)
                print(message, file=stream, flush=True)
                if message.startswith("WARNING: "):
                    msg = message.removeprefix("WARNING: ")
                    state["warnings"].append(msg)
                    entry = notices.warning_entry(msg)
                    state["warning_entries"].append(entry)
                    emit("warning", message=msg, warning_entries=[entry])

            try:
                change_stage("input")
                steps.start("read")
                state["requested_model"] = selected_model
                if lesson is None:
                    lesson, = inputs.load(md, cfg["input"], exclude=output_root)
                meta = {"mode": "folder" if batch else "file", "lessons": batch or [md.name],
                        "lesson": name or md.name, "run_mode": mode}
                if max_parallel is not None:
                    meta["parallel_parts"] = max_parallel
                meta.update(_source_meta_fields(
                    lesson.path, lesson, folder_input=bool(batch),
                    source_root=source_root if batch else None,
                    folder_hashes=folder_hashes if batch else None))
                (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
                steps.finish("read", **_read_facts(lesson))
                blocks_path = _generate(lesson, cfg, out, log, emit, change_stage, state, steps,
                                        retry_from=retry_from, mode=mode)
            except Exception as exc:
                print(redact(f"ERROR [{stage}]: {exc}"), file=stream, flush=True)
                raise
    except Exception as exc:
        status = "cancelled" if str(exc) == "Run cancelled" else "failed"
        state["error"] = redact(str(exc))
        steps.fail(exc, status)
        summary = _build_summary(state, status, stage) if out is not None else None
        if summary is not None:
            _write_summary(out, summary)
        emit("error", message=state["error"],
             validation_errors=state.get("validation_errors", []), summary=summary)
        raise
    done_status = "done_with_errors" if state.get("failed_parts") else "done"
    summary = _build_summary(state, done_status, "done")
    _write_summary(out, summary)
    emit("done", blocks_path=blocks_path, summary=summary,
         failed_parts=[dict(part) for part in state.get("failed_parts", [])])
    return blocks_path


def _stage_assets(lesson, out):
    lesson_dir = out / "assets"
    lesson_dir.mkdir()
    for name, data in lesson.assets.items():
        dst = lesson_dir / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    return lesson_dir


def _write_validated_blocks(out, log, blocks, *, document=None):
    blocks_path = out / "blocks.json"
    blocks_path.write_text(json.dumps(document if document is not None else {"schema_version": 2, "blocks": blocks}, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"BLOCKS: {blocks_path}")
    return blocks_path


def _log_usage(log, cfg, state, model, rounds):
    usage = _aggregate_usage(state.get("results", []), model)
    tokens = usage["tokens"]
    token_text = ("unknown" if not usage["tokens_reported"] else
                  f"in {tokens.get('input')} out {tokens.get('output')} reasoning {tokens.get('reasoning')}")
    cost_text = "unknown" if not usage["cost_reported"] else str(usage["reported_cost"])
    log(f"Usage: requested model {model}; actual model {usage['actual_model'] or 'unreported'}; "
        f"pipeline AI generation requests {state.get('pipeline_requests', 0)}; auxiliary requests unknown; "
        f"tokens {token_text}; reported cost {cost_text}; fix rounds {rounds}")


def _is_timeout_error(exc):
    if isinstance(exc, (GenerationTimeout, TimeoutError)):
        return True
    return isinstance(exc, RuntimeError) and re.search(r"\btimed? out\b|\btimeout\b", str(exc), re.I) is not None


def _remap_warning(warning, id_map):
    if not isinstance(warning, str) or not id_map:
        return warning
    text = warning
    for old, new in sorted(id_map.items(), key=lambda item: len(item[0]), reverse=True):
        if not old or old == new:
            continue
        text = text.replace(f"'{old}'", f"'{new}'")
        text = text.replace(f"id='{old}'", f"id='{new}'")
        text = text.replace(f"code block {old} ", f"code block {new} ")
    return text


def _placeholder_text(md_text, heading, cause):
    if schema._VI.search(md_text):
        return f"Phần này chưa được tạo: {heading}. Nguyên nhân đầu tiên: {cause}"
    return f"Section not generated: {heading}. First cause: {cause}"


def _dedupe_warnings(warnings):
    seen, out = set(), []
    for warning in warnings:
        if isinstance(warning, str) and warning not in seen:
            seen.add(warning)
            out.append(warning)
    return out


def _verify_retry_source(lesson, old_meta):
    if not isinstance(old_meta, dict) or not old_meta.get("source_path"):
        raise RuntimeError("previous run has no source metadata to verify")
    current = _source_meta_fields(lesson.path, lesson)
    if old_meta.get("source_path") != current.get("source_path") \
            or old_meta.get("source_sha256") != current.get("source_sha256"):
        raise RuntimeError(_SOURCE_HASH_MISMATCH)
    if "source_files_sha256" in current or "source_files_sha256" in old_meta:
        if old_meta.get("source_files_sha256") != current.get("source_files_sha256"):
            raise RuntimeError(_SOURCE_HASH_MISMATCH)
    if "source_root" in old_meta or "source_root" in current:
        if old_meta.get("source_root") != current.get("source_root"):
            raise RuntimeError(_SOURCE_HASH_MISMATCH)


def _load_retry_records(old_dir, plan, lesson, log, out=None):
    old_dir = Path(old_dir)
    summary_path = old_dir / "summary.json"
    meta_path = old_dir / "meta.json"
    if not old_dir.is_dir() or not summary_path.is_file() or not meta_path.is_file():
        raise RuntimeError("previous run directory is missing summary.json or meta.json")
    try:
        old_summary = json.loads(summary_path.read_text(encoding="utf-8"))
        old_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"could not read previous run metadata: {exc}") from None
    if not isinstance(old_summary, dict) or not isinstance(old_meta, dict):
        raise RuntimeError("previous run metadata is malformed")
    _verify_retry_source(lesson, old_meta)
    old_parts = old_summary.get("parts")
    if not isinstance(old_parts, list) or not old_summary.get("failed_parts"):
        raise RuntimeError("previous run has no failed parts to retry")
    old_by_part = {}
    for item in old_parts:
        if isinstance(item, dict) and isinstance(item.get("part"), int):
            old_by_part[item["part"]] = item
    if len(old_by_part) != len(plan.parts):
        raise RuntimeError("lesson split changed since the previous run; re-run the whole lesson")
    reused = {}
    for part in plan.parts:
        old_item = old_by_part.get(part.index)
        if old_item is None or old_item.get("heading") != part.heading \
                or old_item.get("chars") != part.chars:
            raise RuntimeError("lesson split changed since the previous run; re-run the whole lesson")
        if old_item.get("status") != "done":
            continue
        record_path = old_dir / "parts" / f"part-{part.index:02d}.json"
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise RuntimeError(f"previous run is missing successful part {part.index}") from None
        document = record.get("document") if isinstance(record, dict) else None
        if not isinstance(document, dict) or not isinstance(document.get("blocks"), list):
            raise RuntimeError(f"previous run part {part.index} has no validated document")
        kept_attempts = []
        for item in record.get("attempts") or []:
            attempt = dict(item) if isinstance(item, dict) else item
            if isinstance(attempt, dict) and attempt.get("raw_file") and out is not None:
                if not _copy_split_raw(old_dir, out, attempt["raw_file"]):
                    attempt["raw_file"] = None
            kept_attempts.append(attempt)
        reused[part.index] = {
            "part": part.index, "heading": part.heading, "level": part.level,
            "chars": part.chars, "status": "done", "document": document,
            "warnings": list(record.get("warnings") or []),
            "facts": dict(record.get("facts") or {}),
            "cause": None, "errors": [],
            "attempts": kept_attempts,
            "elapsed_s": record.get("elapsed_s"),
            "prompt_chars": int(record.get("prompt_chars") or 0),
            "requests": 0,
            "reused_from": old_dir.name,
        }
    pending = [p.index for p in plan.parts if p.index not in reused]
    if not pending:
        raise RuntimeError("previous run has no failed parts to retry")
    log(f"Retrying failed parts from {old_dir.name}: {', '.join(str(i) for i in pending)}; "
        f"reusing {len(reused)} successful part(s)")
    return reused


class _PartTracker:
    def __init__(self, plan, steps, state, prompt_chars_by_part):
        self.steps = steps
        self.state = state
        self._lock = threading.RLock()
        self.states = []
        for part in plan.parts:
            self.states.append({
                "part": part.index, "heading": part.heading, "level": part.level,
                "status": "pending", "started_at": None, "elapsed_s": None,
                "attempt": 0, "prompt_chars": int(prompt_chars_by_part.get(part.index, 0)),
                "chars": part.chars, "message": None,
            })
        self._publish()

    def _publish(self):
        with self._lock:
            self.state["parts"] = [dict(item) for item in self.states]

    def _find(self, index):
        for item in self.states:
            if item["part"] == index:
                return item
        raise KeyError(index)

    def snapshot(self):
        with self._lock:
            now = time.time()
            out = []
            for item in self.states:
                entry = {key: item[key] for key in
                         ("part", "heading", "level", "status", "started_at", "elapsed_s",
                          "attempt", "prompt_chars")}
                if item["status"] == "running" and isinstance(item.get("started_at"), (int, float)):
                    entry["elapsed_s"] = round(max(0.0, now - item["started_at"]), 3)
                if item.get("message"):
                    entry["message"] = item["message"]
                out.append(entry)
            return out

    def counts(self, snap=None):
        snap = snap if snap is not None else self.snapshot()
        return {
            "parts_total": len(snap),
            "parts_done": sum(1 for p in snap if p["status"] == "done"),
            "parts_running": sum(1 for p in snap if p["status"] == "running"),
            "parts_failed": sum(1 for p in snap if p["status"] == "failed"),
        }

    def emit_progress(self, extra=None):
        if not (self.steps.current and self.steps.current["step"] == "generate"):
            return
        snap = self.snapshot()
        payload = {"parts": snap, **self.counts(snap)}
        if extra:
            payload.update(extra)
        self.steps.progress("generate", **payload)

    def mark_reused(self, index, outcome):
        with self._lock:
            self._find(index).update(
                status="done", started_at=None, elapsed_s=outcome.get("elapsed_s"),
                attempt=len(outcome.get("attempts") or []) or 0, message=None)
        self._publish()

    def set_running(self, index, started_at, attempt, elapsed_s, message=None):
        with self._lock:
            item = self._find(index)
            if item["started_at"] is None:
                item["started_at"] = started_at
            item.update(status="running", attempt=attempt, elapsed_s=round(elapsed_s, 3),
                        message=message)
        self._publish()
        self.emit_progress()

    def set_final(self, index, status, elapsed_s, attempt, message=None):
        with self._lock:
            self._find(index).update(status=status, elapsed_s=round(elapsed_s, 3),
                                     attempt=attempt, message=message)
        self._publish()
        self.emit_progress()

    def mark_aborted(self, status):
        changed = False
        with self._lock:
            now = time.time()
            for item in self.states:
                if item["status"] in ("pending", "running"):
                    if item["status"] == "running" and isinstance(item.get("started_at"), (int, float)):
                        item["elapsed_s"] = round(max(0.0, now - item["started_at"]), 3)
                    elif item.get("elapsed_s") is None:
                        item["elapsed_s"] = 0.0
                    item["status"] = status
                    changed = True
        if changed:
            self._publish()
            self.emit_progress()


def _write_attempt_raw(out, part_index, attempt, text):
    directory = Path(out) / "parts" / f"part-{part_index:02d}"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"attempt{attempt}.raw.txt"
    path.write_text(redact(str(text or "")), encoding="utf-8")
    return path.relative_to(out).as_posix()


def _redact_record_value(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_redact_record_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _redact_record_value(item) for key, item in value.items()}
    return value


def _write_part_record(out, outcome):
    directory = Path(out) / "parts"
    directory.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": 1,
        "part": outcome["part"],
        "heading": outcome["heading"],
        "level": outcome.get("level"),
        "chars": outcome.get("chars"),
        "prompt_chars": outcome.get("prompt_chars"),
        "status": outcome["status"],
        "document": outcome.get("document"),
        "warnings": list(outcome.get("warnings") or []),
        "facts": dict(outcome.get("facts") or {}),
        "cause": outcome.get("cause"),
        "errors": list(outcome.get("errors") or []),
        "attempts": list(outcome.get("attempts") or []),
        "elapsed_s": outcome.get("elapsed_s"),
        "requests": outcome.get("requests", 0),
        "reused_from": outcome.get("reused_from"),
        "block_id": outcome.get("block_id"),
    }
    for key in ("heading", "warnings", "facts", "cause", "errors", "attempts", "reused_from"):
        record[key] = _redact_record_value(record[key])
    path = directory / f"part-{outcome['part']:02d}.json"
    path.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")


def _renumber_document(document, failed_parts):
    """Assign deterministic sequential block/scene IDs after the whole-lesson gate
    and remap scene block references, failed-part placeholders and warnings."""
    blocks = document.get("blocks")
    id_map = {}
    if isinstance(blocks, list):
        for index, block in enumerate(blocks, start=1):
            if not isinstance(block, dict):
                continue
            old_id = block.get("id")
            new_id = f"b{index}"
            if isinstance(old_id, str):
                id_map[old_id] = new_id
            block["id"] = new_id
    scenes = document.get("scenes")
    if isinstance(scenes, list):
        for index, scene in enumerate(scenes, start=1):
            if not isinstance(scene, dict):
                continue
            scene["id"] = f"s{index}"
            refs = scene.get("block_ids")
            if isinstance(refs, list):
                scene["block_ids"] = [id_map.get(ref, ref) for ref in refs]
    for failed in failed_parts or []:
        if isinstance(failed, dict):
            failed["block_id"] = id_map.get(failed.get("block_id"), failed.get("block_id"))
    return document, id_map


def _represented_heading_indices(blocks, outline):
    bindings, errors = headings.match(blocks, outline)
    if errors:
        return set()
    return set(bindings.values())


def _heading_chain_for_part(outline, part):
    target = next((i for i, node in enumerate(outline)
                   if node["line"] == part.heading_line
                   and node["title"] == part.heading and node["level"] == part.level), None)
    if target is None:
        target = next((i for i, node in enumerate(outline)
                       if node["line"] == part.heading_line), None)
    if target is None:
        return []
    stack = []
    for index, node in enumerate(outline):
        while stack and outline[stack[-1]]["level"] >= node["level"]:
            stack.pop()
        if index == target:
            return [outline[item] for item in stack] + [node]
        stack.append(index)
    return []


def _merge_part_outcomes(plan, outcomes_by_index, md_text, *, anchor_headings=True):
    """Concatenate validated part documents in source order, renumber block/scene
    IDs deterministically, insert failed-part placeholders (after any missing
    source headings required by source order) and remap part warnings."""
    merged_blocks, merged_scenes = [], []
    failed_parts = []
    part_warnings = []
    block_count = 0
    scene_count = 0
    outline = [{"index": index, "line": heading["line"], "title": heading["title"],
                "level": heading["level"]}
               for index, heading in enumerate(splitting.outline_with_lines(md_text))]
    for part in plan.parts:
        outcome = outcomes_by_index[part.index]
        if outcome["status"] == "done":
            document = outcome.get("document") or {}
            blocks = [dict(block) if isinstance(block, dict) else block
                      for block in (document.get("blocks") or [])]
            if part.ancestors:
                while blocks and isinstance(blocks[0], dict) \
                        and blocks[0].get("type") == "heading" \
                        and blocks[0].get("provenance") == "source" \
                        and any(blocks[0].get("title") == ancestor["title"]
                                and blocks[0].get("level") == ancestor["level"]
                                for ancestor in part.ancestors):
                    blocks.pop(0)
            id_map = {}
            for block in blocks:
                if not isinstance(block, dict):
                    merged_blocks.append(block)
                    continue
                old_id = block.get("id")
                block_count += 1
                new_id = f"b{block_count}"
                if isinstance(old_id, str):
                    id_map[old_id] = new_id
                block["id"] = new_id
                merged_blocks.append(block)
            for scene in (document.get("scenes") or []):
                if not isinstance(scene, dict):
                    merged_scenes.append(scene)
                    continue
                scene = dict(scene)
                scene_count += 1
                scene["id"] = f"s{scene_count}"
                refs = scene.get("block_ids")
                if isinstance(refs, list):
                    scene["block_ids"] = [id_map.get(ref, ref) for ref in refs]
                merged_scenes.append(scene)
            for warning in outcome.get("warnings") or []:
                part_warnings.append(_remap_warning(warning, id_map))
        else:
            if anchor_headings:
                # Anchor the placeholder under any missing source headings that
                # belong at this source position, before whole-lesson restoration.
                represented = _represented_heading_indices(merged_blocks, outline)
                max_index = max(represented) if represented else -1
                for node in _heading_chain_for_part(outline, part):
                    if node["index"] in represented:
                        continue
                    if represented and node["index"] < max_index:
                        continue
                    block_count += 1
                    merged_blocks.append({
                        "id": f"b{block_count}", "type": "heading", "provenance": "source",
                        "title": node["title"], "level": node["level"],
                    })
                    represented.add(node["index"])
                    max_index = max(max_index, node["index"])
            cause = outcome.get("cause") or "generation failed"
            block_count += 1
            new_id = f"b{block_count}"
            merged_blocks.append({
                "id": new_id, "type": "note", "provenance": "ai-generated",
                "title": part.heading,
                "text": _placeholder_text(md_text, part.heading, cause),
            })
            attempts_count = max(1, len(outcome.get("attempts") or []))
            failed_parts.append({
                "part": part.index, "heading": part.heading, "cause": cause,
                "block_id": new_id, "attempts": attempts_count,
            })
            part_warnings.append(
                f"part {part.index} ({part.heading}) failed: {cause}; placeholder inserted")
    merged_document = {"schema_version": 2, "blocks": merged_blocks}
    if merged_scenes:
        merged_document["scenes"] = merged_scenes
    return merged_document, failed_parts, part_warnings


def _generate(lesson, cfg, out, log, emit, change_stage, state, steps, retry_from=None, mode="full"):
    md = lesson.path
    sources = lesson.sources
    md_text = sources[md.name]
    manifest = lesson.manifest
    warnings = lesson.warnings
    lesson_dir = _stage_assets(lesson, out)
    for warning in warnings:
        log("WARNING: " + warning)
    profile_name = stages.select_profile(lesson)
    profile_reason = stages.profile_reason(lesson, profile_name)
    profile_reason_code = stages.profile_reason_code(lesson, profile_name)
    state["profile"] = profile_name
    state["profile_reason"] = profile_reason
    state["profile_reason_code"] = profile_reason_code
    state["mode"] = mode
    scene_profile = stages.load_scene_profile(profile_name)
    profile_rules = stages.load_profile_rules(profile_name)
    if mode == "summary":
        docs = {"summary_rules": summary_rules(),
                "summary_profile": stages.load_summary_profile(profile_name),
                "scene_vocabulary": scene_profile}
    else:
        docs = {"universal": universal_rules(),
                "profile": stages.load_profile(profile_name),
                "scene_vocabulary": scene_profile}
    change_stage("stage1")
    steps.start("prompt")
    master, s1 = stages.stage1(md_text, lesson_dir, sources, cfg, docs, log, mode=mode)
    (out / "master_prompt.txt").write_text(master, encoding="utf-8")
    emit("master_prompt", text=master)
    window = s1["context_window"]
    budget = int(window * cfg["input"]["context_use_fraction"])
    state["context_window"] = window
    flow = cfg["flow"]
    if mode == "summary":
        plan = _summary_plan(md_text, md)
    else:
        plan = splitting.split_lesson(
            md_text, min_chars=flow["split_min_chars"], max_chars=flow["split_max_chars"],
            fallback_title=_lesson_title(md_text, md))
    state["split"] = len(plan.parts) > 1
    prompts = {}
    for part in plan.parts:
        part_sources = splitting.part_source_texts(part, lesson, include_all=len(plan.parts) == 1)
        part_manifest = "\n".join(splitting.part_manifest(part, lesson, include_all=len(plan.parts) == 1))
        context = {
            "title": plan.title,
            "outline": plan.outline,
            "part": {"index": part.index, "total": len(plan.parts),
                     "heading": part.heading, "level": part.level},
        }
        if mode == "summary":
            summary_cfg = stages.effective_config(cfg)["summary"]
            source_words = schema.source_word_count(md_text)
            context.update({
                "mode": "summary",
                "source_words": source_words,
                "target_words": {
                    "min": round(source_words * float(summary_cfg["min_word_fraction"])),
                    "max": round(source_words * float(summary_cfg["max_word_fraction"])),
                },
                "max_images": summary_cfg["max_images"],
            })
        base = stages.stage2_message(master, json.dumps(part_sources, ensure_ascii=False),
                                     part_manifest, context=context)
        est = int(sum(len(source) for source in part_sources.values()) / 2.5)
        prompts[part.index] = {"base": base, "sources": part_sources,
                               "chars": len(base), "est": est}
    steps.finish("prompt",
                 prompt_version=s1.get("prompt_version", stages.PROMPT_VERSION),
                 chars=len(master),
                 layers=list(s1.get("layers", stages.prompt_layers(profile_name, scene_profile, mode))),
                 profile=profile_name, profile_reason=profile_reason,
                 profile_reason_code=profile_reason_code, mode=mode)
    log(f"Context window {window}; budget {budget}; "
        + (f"summary mode: whole lesson in 1 part" if mode == "summary"
           else f"lesson split into {len(plan.parts)} part(s)"))
    for part in plan.parts:
        info = prompts[part.index]
        log(f"Part {part.index}/{len(plan.parts)} ({part.heading}): {part.chars} source chars; "
            f"prompt {info['chars']} chars; estimated tokens {info['est']}")
        if info["est"] > budget:
            raise RuntimeError(
                f"lesson part {part.index}/{len(plan.parts)} ({part.heading}) exceeds context budget: "
                f"estimated {info['est']} tokens > {budget} (window {window} x "
                f"{cfg['input']['context_use_fraction']})")
    change_stage("stage2")
    adapter_module = stages._resolve_adapter(cfg)
    model = cfg.get("backend", {}).get("model")
    timeout = flow["stage2_part_timeout_s"]
    state_lock = threading.RLock()
    log_lock = threading.RLock()
    tracker = _PartTracker(plan, steps, state, {i: p["chars"] for i, p in prompts.items()})

    def safe_log(message):
        with log_lock:
            log(message)

    reused = {}
    if retry_from is not None:
        reused = _load_retry_records(Path(retry_from), plan, lesson, safe_log, out)
        state["retried_from"] = Path(retry_from).resolve().name
    for part in plan.parts:
        if part.index in reused:
            _write_part_record(out, reused[part.index])
            tracker.mark_reused(part.index, reused[part.index])
    steps.start("generate", parts_total=len(plan.parts))
    tracker.emit_progress()

    parent_cancel = cancellation.current()

    def parent_cancelled():
        if parent_cancel is None:
            return False
        try:
            return bool(parent_cancel.is_set()) if hasattr(parent_cancel, "is_set") else bool(parent_cancel())
        except Exception:
            return False

    abort_event = threading.Event()

    class _CombinedCancel:
        def is_set(self):
            return abort_event.is_set() or parent_cancelled()

        def __call__(self):
            return self.is_set()

    combined = _CombinedCancel()
    fatal = []
    fatal_lock = threading.Lock()
    receiving_lock = threading.Lock()
    receiving_announced = [False]
    live_lock = threading.Lock()
    live = {"chars": {}, "tokens": {}, "tokens_reported": False}

    def announce_receiving():
        with receiving_lock:
            if receiving_announced[0]:
                return
            receiving_announced[0] = True
        steps.update("generate", phase="receiving", request_sent=True)

    def live_progress(index, info):
        if not isinstance(info, dict):
            return
        with live_lock:
            chars = info.get("output_chars")
            if isinstance(chars, int) and not isinstance(chars, bool) and chars >= 0:
                live["chars"][index] = chars
            tokens = info.get("tokens")
            if isinstance(tokens, dict):
                numeric = {k: v for k, v in tokens.items()
                           if isinstance(v, (int, float)) and not isinstance(v, bool)}
                if numeric:
                    live["tokens"][index] = numeric
            if info.get("tokens_reported"):
                live["tokens_reported"] = True
            total_chars = sum(live["chars"].values())
            tokens_sum = {}
            for item in live["tokens"].values():
                for key, value in item.items():
                    tokens_sum[key] = tokens_sum.get(key, 0) + value
            extras = {"output_chars": total_chars,
                      "tokens": tokens_sum or None,
                      "tokens_reported": bool(live["tokens_reported"])}
        tracker.emit_progress(extra=extras)

    def run_part(part):
        info = prompts[part.index]
        started_epoch = round(time.time(), 6)
        started_mono = time.monotonic()
        attempts = []
        errors = []
        status = "failed"
        cause = None
        document = None
        part_warnings = []
        part_facts = {}

        def elapsed():
            return round(max(0.0, time.monotonic() - started_mono), 3)

        def build_outcome(rec_status, rec_cause, rec_errors):
            return {
                "part": part.index, "heading": part.heading, "level": part.level,
                "chars": part.chars, "status": rec_status, "document": document,
                "warnings": part_warnings, "facts": part_facts, "cause": rec_cause,
                "errors": list(rec_errors), "attempts": list(attempts),
                "elapsed_s": elapsed(), "prompt_chars": info["chars"],
                "requests": len(attempts),
                "reused_from": None,
            }

        cancellation.install(combined)
        try:
            tracker.set_running(part.index, started_epoch, 1, elapsed())
            previous_text = None
            for attempt in range(2):
                if combined.is_set():
                    raise RuntimeError("Run cancelled")
                if attempt == 1:
                    tracker.set_running(part.index, started_epoch, 2, elapsed(),
                                        message="retrying after failure")
                with state_lock:
                    state["pipeline_requests"] = state.get("pipeline_requests", 0) + 1
                emit("review_round", attempt=attempt)
                prompt_text = info["base"]
                if attempt == 1 and previous_text is not None:
                    prompt_text = stages.fix_message(info["base"], previous_text, errors)

                def on_progress(payload, part_index=part.index):
                    live_progress(part_index, payload)

                try:
                    result = adapter_module.run(
                        prompt_text, lesson_files=info["sources"], cancel=combined, model=model,
                        tools="", timeout=timeout, log=safe_log, on_start=announce_receiving,
                        on_progress=on_progress)
                except Exception as exc:
                    if parent_cancelled() or abort_event.is_set() or str(exc) == "Run cancelled":
                        raise
                    if _is_timeout_error(exc):
                        message = redact(str(exc)).strip().splitlines()
                        timeout_cause = (message[0] if message else "generation timed out")[:200]
                        errors = [timeout_cause]
                        previous_text = None
                        attempts.append({
                            "attempt": attempt, "status": "timeout", "error": timeout_cause,
                            "errors": list(errors), "elapsed_s": elapsed(),
                            "session_id": None, "raw_file": None,
                        })
                        safe_log(f"Part {part.index} attempt {attempt} timed out: {timeout_cause}")
                        if attempt == 0:
                            continue
                        cause = timeout_cause
                        continue
                    raise
                with state_lock:
                    state.setdefault("results", []).append(result)
                raw_text = result.get("text", "") if isinstance(result, dict) else ""
                raw_file = _write_attempt_raw(out, part.index, attempt, raw_text)
                part_document = {}
                if mode == "summary":
                    blocks, errs, ws, facts = stages.validate_response(
                        raw_text, md_text, lesson_dir, sources, cfg,
                        document_out=part_document, scene_profile=scene_profile,
                        profile_rules=profile_rules, mode="summary")
                else:
                    blocks, errs, ws, facts = stages.validate_response(
                        raw_text, part.validation_md, lesson_dir, sources, cfg,
                        document_out=part_document, scene_profile=scene_profile,
                        profile_rules=profile_rules, part_mode=True,
                        summary_md_text=md_text)
                stored_errors = [redact(str(error)) for error in errs]
                attempts.append({
                    "attempt": attempt,
                    "status": "validation_failed" if errs else "done",
                    "errors": stored_errors, "error": None, "elapsed_s": elapsed(),
                    "session_id": result.get("session_id") if isinstance(result, dict) else None,
                    "raw_file": raw_file,
                })
                if not errs:
                    status = "done"
                    document = part_document
                    part_warnings = list(ws)
                    part_facts = dict(facts)
                    cause = None
                    errors = []
                    break
                errors = stored_errors
                previous_text = raw_text
                safe_log(f"Review gate errors for part {part.index} attempt {attempt}: {errs}")
                if attempt == 0:
                    continue
                first = redact(str(errs[0])).splitlines()[0][:200] if errs else "validation failed"
                cause = first
            outcome = build_outcome(status, cause, errors if status != "done" else [])
            _write_part_record(out, outcome)
            if status == "done":
                tracker.set_final(part.index, "done", outcome["elapsed_s"], len(attempts), None)
                safe_log(f"Part {part.index}/{len(plan.parts)} done in {outcome['elapsed_s']:g}s "
                         f"after {len(attempts)} request(s)")
            else:
                tracker.set_final(part.index, "failed", outcome["elapsed_s"], len(attempts), cause)
                safe_log(f"Part {part.index}/{len(plan.parts)} failed after {len(attempts)} request(s): {cause}")
            return outcome
        except Exception as exc:
            if abort_event.is_set() and fatal:
                rec_status, rec_cause = "failed", "aborted after another part failed"
                result_marker = {"__aborted__": True, "__error__": exc}
            elif parent_cancelled() or str(exc) == "Run cancelled":
                rec_status, rec_cause = "cancelled", "Run cancelled"
                result_marker = {"__cancelled__": True, "__error__": exc}
            else:
                rec_status = "failed"
                message = redact(str(exc)).strip().splitlines()
                rec_cause = (message[0] if message else "provider failure")[:200]
                with fatal_lock:
                    if not fatal:
                        fatal.append(exc)
                abort_event.set()
                result_marker = {"__aborted__": True, "__error__": exc}
            if not attempts:
                attempts.append({
                    "attempt": 0, "status": rec_status, "error": rec_cause,
                    "errors": [rec_cause], "elapsed_s": elapsed(),
                    "session_id": None, "raw_file": None,
                })
            outcome = build_outcome(rec_status, rec_cause, [rec_cause])
            _write_part_record(out, outcome)
            tracker.set_final(part.index, rec_status, outcome["elapsed_s"], len(attempts), rec_cause)
            return result_marker
        finally:
            cancellation.install(None)

    parts_to_run = [part for part in plan.parts if part.index not in reused]
    max_parallel = int(flow.get("max_parallel_generate", 2))
    if max_parallel < 1:
        raise ValueError("max_parallel_generate must be a positive integer")
    outcomes_by_index = {index: outcome for index, outcome in reused.items()}
    cancelled_during = False
    if parts_to_run:
        workers = max(1, min(max_parallel, len(parts_to_run)))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers,
                                                   thread_name_prefix="studyforge-part") as pool:
            futures = {pool.submit(run_part, part): part for part in parts_to_run}
            for future, part in futures.items():
                result = future.result()
                if result.get("__cancelled__"):
                    cancelled_during = True
                elif result.get("__aborted__") or "__error__" in result:
                    if parent_cancelled() or str(result.get("__error__")) == "Run cancelled":
                        cancelled_during = cancelled_during or parent_cancelled()
                    continue
                else:
                    outcomes_by_index[part.index] = result
    if parent_cancelled() or cancelled_during:
        tracker.mark_aborted("cancelled")
        raise RuntimeError("Run cancelled")
    if fatal:
        tracker.mark_aborted("failed")
        raise fatal[0]
    for part in plan.parts:
        if part.index not in outcomes_by_index:
            raise RuntimeError(f"part {part.index} did not produce an outcome")

    with state_lock:
        requests_total = int(state.get("pipeline_requests", 0))
    usage = _aggregate_usage(state.get("results", []), model)
    steps.finish("generate", attempt=0, request_sent=requests_total > 0,
                 tokens=usage["tokens"] if usage["tokens_reported"] else None,
                 tokens_reported=usage["tokens_reported"],
                 parts_total=len(plan.parts),
                 parts_failed=sum(1 for item in outcomes_by_index.values()
                                  if item.get("status") == "failed"))
    state["fix_rounds"] = max([0] + [max(0, len(item.get("attempts") or []) - 1)
                                     for index, item in outcomes_by_index.items()
                                     if index not in reused])
    steps.start("validate")
    merged_document, failed_parts, part_warnings = _merge_part_outcomes(
        plan, outcomes_by_index, md_text, anchor_headings=(mode == "full"))
    raw_merged = "<<<BLOCKS\n" + json.dumps(merged_document, ensure_ascii=False) + "\nBLOCKS>>>"
    final_document = {}
    placeholder_ids = {item["block_id"] for item in failed_parts if isinstance(item.get("block_id"), str)}
    final_blocks, merge_errors, merge_warnings, merge_facts = stages.validate_response(
        raw_merged, md_text, lesson_dir, sources, cfg, document_out=final_document,
        scene_profile=scene_profile, profile_rules=profile_rules, mode=mode,
        require_scene=False, placeholder_block_ids=placeholder_ids)
    if merge_errors:
        state["validation_errors"] = list(merge_errors)
        first = redact(str(merge_errors[0])).splitlines()[0][:200]
        log(f"Whole-lesson validation errors after merging: {merge_errors}")
        (out / "last_errors.txt").write_text(redact("\n".join(merge_errors)), encoding="utf-8")
        raise RuntimeError(f"Whole-lesson validation failed after merging parts: {first}")
    final_document, final_id_map = _renumber_document(final_document, failed_parts)
    final_blocks = final_document.get("blocks", final_blocks)
    final_warnings = _dedupe_warnings(
        [_remap_warning(warning, final_id_map)
         for warning in part_warnings + list(merge_warnings)])
    for warning in final_warnings:
        log("WARNING: " + warning)
    state["document"] = final_document
    state["failed_parts"] = failed_parts
    final_parts = []
    for part in plan.parts:
        outcome = outcomes_by_index[part.index]
        entry = {
            "part": part.index, "heading": part.heading, "level": part.level,
            "chars": part.chars, "status": outcome["status"],
            "prompt_chars": int(outcome.get("prompt_chars") or prompts[part.index]["chars"]),
            "elapsed_s": outcome.get("elapsed_s"),
            "attempts": len(outcome.get("attempts") or []),
            "requests": int(outcome.get("requests", 0)),
            "retries": max(0, int(outcome.get("requests", 0)) - 1),
            "cause": outcome.get("cause"),
            "reused": part.index in reused,
            "reused_from": outcome.get("reused_from"),
        }
        if part.index in reused:
            entry["attempts"] = len(outcome.get("attempts") or []) or 1
            entry["requests"] = 0
            entry["retries"] = 0
        for failed in failed_parts:
            if failed["part"] == part.index:
                entry["block_id"] = failed["block_id"]
                outcome["block_id"] = failed["block_id"]
        final_parts.append(entry)
        _write_part_record(out, outcome)
    state["parts"] = final_parts
    validate_facts = {key: value for key, value in merge_facts.items() if key != "warnings"}
    validate_facts["summaries_dropped"] = int(merge_facts.get("summaries_dropped", 0)) + sum(
        int((outcome.get("facts") or {}).get("summaries_dropped", 0))
        for index, outcome in outcomes_by_index.items() if index not in reused)
    steps.finish("validate", warnings=final_warnings,
                 warning_entries=notices.warning_entries(final_warnings),
                 **validate_facts)
    log(f"Review gate passed for {len(plan.parts)} part(s), "
        f"{len(failed_parts)} failed part(s) replaced by placeholder(s)")
    blocks_path = _write_validated_blocks(out, log, final_blocks, document=final_document)
    _log_usage(log, cfg, state, model, state.get("fix_rounds") or 0)
    return blocks_path


_UNVERIFIED_SOURCE_WARNING = "source could not be verified as unchanged (old run has no source hash)"
_SCENE_PROFILE_FALLBACK = "old run has no recorded scene profile; using coding"
_SOURCE_HASH_MISMATCH = ("Bài học nguồn đã thay đổi so với lần rèn trước (mã băm khác); "
                         "không thể kiểm tra lại phản hồi cũ. Hãy viết lại bằng AI.")
_SOURCE_MISSING = ("Không tìm thấy tệp bài học nguồn còn tồn tại để kiểm tra lại. "
                   "Hãy chọn lại bài học nguồn hoặc viết lại bằng AI.")
_RAW_MISSING = "Không tìm thấy phản hồi AI đã lưu (attempt*.raw.txt) trong thư mục lần chạy để kiểm tra lại."


def _copy_split_raw(old_run, out, relative):
    if not isinstance(relative, str) or not relative:
        return False
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts or rel.parts[0] != "parts":
        return False
    old_root = Path(old_run).resolve()
    current = old_root
    for component in rel.parts:
        current = current / component
        if current.is_symlink():
            return False
    source = (old_root / rel).resolve()
    if not source.is_relative_to(old_root) or not source.is_file():
        return False
    destination = Path(out).resolve() / rel
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    except OSError:
        return False
    return True


def _revalidate_split_run(old_run, old_meta, old_summary, source_md, lesson, cfg, output_root,
                          on_event, source_verified, mode="full"):
    md = lesson.path
    sources = lesson.sources
    md_text = sources[md.name]
    original_prompt_version = old_summary.get("prompt_version") if isinstance(
        old_summary.get("prompt_version"), str) else stages.PROMPT_VERSION
    old_model = old_summary.get("requested_model") or old_summary.get("model") \
        or cfg["backend"]["model"]
    parent = output_root / md.parent.name
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=parent))
    (out / "logs").mkdir()
    path = out / "logs" / "run.log"
    log_path = path
    stage = "stage2"
    state = {"started": time.monotonic(), "results": [], "warnings": [], "warning_entries": [],
             "validation_errors": [], "pipeline_requests": 0, "fix_rounds": 0,
             "context_window": old_summary.get("context_window", 0) or 0, "mode": mode,
             "split": False,
             "parts": [], "failed_parts": [], "adapter": old_summary.get("adapter"),
             "requested_model": old_model, "error": None, "events": [],
             "profile": None, "profile_reason": None, "profile_reason_code": None,
             "revalidated_from": old_run.resolve().name,
             "prompt_version": original_prompt_version, "source_verified": source_verified}

    def emit(kind, **payload):
        if on_event is not None:
            on_event(dict(kind=kind, stage=stage, output_dir=out, log_path=log_path, **payload))

    steps = _StepTracker(emit, state)
    failed_parts = []
    try:
        with path.open("w", encoding="utf-8") as stream:
            def log(message):
                message = redact(message)
                print(message, flush=True)
                print(message, file=stream, flush=True)
                if message.startswith("WARNING: "):
                    msg = message.removeprefix("WARNING: ")
                    state["warnings"].append(msg)
                    entry = notices.warning_entry(msg)
                    state["warning_entries"].append(entry)
                    emit("warning", message=msg, warning_entries=[entry])

            try:
                meta = dict(old_meta)
                meta.setdefault("mode", "file")
                meta.setdefault("lessons", [md.name])
                meta.setdefault("lesson", md.name)
                meta["run_mode"] = mode
                meta.update(_source_meta_fields(
                    md, lesson, folder_input=meta.get("mode") == "folder",
                    source_root=old_meta.get("source_root")))
                (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
                lesson_dir = _stage_assets(lesson, out)
                if not source_verified:
                    log("WARNING: " + _UNVERIFIED_SOURCE_WARNING)
                steps.start("read")
                steps.finish("read", **_read_facts(lesson))
                for warning in lesson.warnings:
                    log("WARNING: " + warning)
                master_file = old_run / "master_prompt.txt"
                master_chars = len(master_file.read_text(encoding="utf-8")) if master_file.is_file() else 0
                layers = next((event.get("layers") for event in old_summary.get("events", [])
                               if isinstance(event, dict) and event.get("step") == "prompt"
                               and isinstance(event.get("layers"), list)), [])
                recorded_profile = old_summary.get("profile")
                if isinstance(recorded_profile, str) and recorded_profile.strip():
                    profile_name = recorded_profile
                    profile_reason = old_summary.get("profile_reason") or "recorded in original prompt"
                    profile_reason_code = old_summary.get("profile_reason_code") or "recorded_profile"
                else:
                    scene_name = next((layer.split(":", 1)[1] for layer in layers
                                       if isinstance(layer, str)
                                       and layer.startswith("scene_vocabulary:")
                                       and layer.split(":", 1)[1]), None)
                    if scene_name is None:
                        log("WARNING: " + _SCENE_PROFILE_FALLBACK)
                        scene_name = "coding"
                        profile_reason = "old run has no recorded scene profile; using coding"
                        profile_reason_code = "old_run_fallback"
                    else:
                        profile_reason = "recorded in original prompt"
                        profile_reason_code = "recorded_profile"
                    profile_name = scene_name
                state["profile"] = profile_name
                state["profile_reason"] = profile_reason
                state["profile_reason_code"] = profile_reason_code
                scene_profile = stages.load_scene_profile(profile_name)
                profile_rules = stages.load_profile_rules(profile_name)
                steps.start("prompt")
                steps.finish("prompt", prompt_version=original_prompt_version,
                             chars=master_chars, layers=list(layers),
                             profile=profile_name, profile_reason=profile_reason,
                             profile_reason_code=profile_reason_code)
                steps.start("generate", reused=True, skipped=True)
                steps.finish("generate", reused=True, skipped=True, request_sent=False,
                             tokens=None, tokens_reported=False)
                steps.start("validate")
                flow = cfg["flow"]
                if mode == "summary":
                    plan = _summary_plan(md_text, md)
                else:
                    plan = splitting.split_lesson(
                        md_text, min_chars=flow["split_min_chars"], max_chars=flow["split_max_chars"],
                        fallback_title=_lesson_title(md_text, md))
                state["split"] = len(plan.parts) > 1
                old_parts = {item.get("part"): item for item in (old_summary.get("parts") or [])
                             if isinstance(item, dict) and isinstance(item.get("part"), int)}
                if len(old_parts) != len(plan.parts):
                    raise RuntimeError("lesson split changed since the previous run")
                outcomes = {}
                for part in plan.parts:
                    old_item = old_parts.get(part.index)
                    if old_item is None or old_item.get("heading") != part.heading \
                            or old_item.get("chars") != part.chars:
                        raise RuntimeError("lesson split changed since the previous run")
                    record_path = old_run / "parts" / f"part-{part.index:02d}.json"
                    try:
                        record = json.loads(record_path.read_text(encoding="utf-8"))
                    except (OSError, ValueError) as exc:
                        raise RuntimeError(f"missing saved part record {part.index}: {exc}") from None
                    attempts = [dict(item) if isinstance(item, dict) else item
                                for item in (record.get("attempts") or [])]
                    for attempt_record in attempts:
                        if isinstance(attempt_record, dict) and attempt_record.get("raw_file"):
                            if not _copy_split_raw(old_run, out, attempt_record["raw_file"]):
                                attempt_record["raw_file"] = None
                    raw_entry = next((a for a in reversed(attempts)
                                      if isinstance(a, dict) and isinstance(a.get("raw_file"), str)), None)
                    if raw_entry is not None:
                        raw_path = out / raw_entry["raw_file"]
                        if not raw_path.is_file():
                            raise RuntimeError(_RAW_MISSING)
                        raw_text = raw_path.read_text(encoding="utf-8")
                        part_document = {}
                        if mode == "summary":
                            blocks, errors, part_ws, facts = stages.validate_response(
                                raw_text, md_text, lesson_dir, sources, cfg,
                                document_out=part_document, scene_profile=scene_profile,
                                profile_rules=profile_rules, mode="summary")
                        else:
                            blocks, errors, part_ws, facts = stages.validate_response(
                                raw_text, part.validation_md, lesson_dir, sources, cfg,
                                document_out=part_document, scene_profile=scene_profile,
                                profile_rules=profile_rules, part_mode=True,
                                summary_md_text=md_text)
                        if not errors:
                            status = "done"
                            cause = None
                        else:
                            status = "failed"
                            cause = redact(str(errors[0])).splitlines()[0][:200]
                            part_document = None
                            facts = {}
                    else:
                        status = "failed"
                        cause = record.get("cause") or "generation timed out"
                        part_document = None
                        part_ws = []
                        errors = [cause]
                        facts = {}
                    outcome = {
                        "part": part.index, "heading": part.heading, "level": part.level,
                        "chars": part.chars, "status": status, "document": part_document,
                        "warnings": list(part_ws) if status == "done" else [],
                        "facts": dict(facts), "cause": cause, "errors": list(errors),
                        "attempts": attempts, "elapsed_s": record.get("elapsed_s"),
                        "prompt_chars": int(record.get("prompt_chars") or 0),
                        "requests": 0, "reused_from": old_run.name,
                    }
                    outcomes[part.index] = outcome
                merged_document, failed_parts, part_warnings = _merge_part_outcomes(
                    plan, outcomes, md_text, anchor_headings=(mode == "full"))
                raw_merged = "<<<BLOCKS\n" + json.dumps(merged_document, ensure_ascii=False) + "\nBLOCKS>>>"
                final_document = {}
                placeholder_ids = {item["block_id"] for item in failed_parts
                                   if isinstance(item.get("block_id"), str)}
                final_blocks, merge_errors, merge_warnings, merge_facts = stages.validate_response(
                    raw_merged, md_text, lesson_dir, sources, cfg, document_out=final_document,
                    scene_profile=scene_profile, profile_rules=profile_rules, mode=mode,
                    require_scene=False, placeholder_block_ids=placeholder_ids)
                if merge_errors:
                    state["validation_errors"] = list(merge_errors)
                    first = redact(str(merge_errors[0])).splitlines()[0][:200]
                    log(f"Whole-lesson validation errors after merging: {merge_errors}")
                    (out / "last_errors.txt").write_text(redact("\n".join(merge_errors)), encoding="utf-8")
                    raise RuntimeError(f"Whole-lesson validation failed after merging parts: {first}")
                final_document, final_id_map = _renumber_document(final_document, failed_parts)
                final_blocks = final_document.get("blocks", final_blocks)
                final_warnings = _dedupe_warnings(
                    [_remap_warning(warning, final_id_map)
                     for warning in part_warnings + list(merge_warnings)])
                for warning in final_warnings:
                    log("WARNING: " + warning)
                state["document"] = final_document
                state["failed_parts"] = failed_parts
                final_parts = []
                for part in plan.parts:
                    outcome = outcomes[part.index]
                    entry = {
                        "part": part.index, "heading": part.heading, "level": part.level,
                        "chars": part.chars, "status": outcome["status"],
                        "prompt_chars": outcome.get("prompt_chars"),
                        "elapsed_s": outcome.get("elapsed_s"),
                        "attempts": len(outcome.get("attempts") or []) or 1,
                        "requests": 0, "retries": 0, "cause": outcome.get("cause"),
                        "reused": True, "reused_from": old_run.name,
                    }
                    for failed in failed_parts:
                        if failed["part"] == part.index:
                            entry["block_id"] = failed["block_id"]
                            outcome["block_id"] = failed["block_id"]
                    _write_part_record(out, outcome)
                    final_parts.append(entry)
                state["parts"] = final_parts
                validate_facts = {key: value for key, value in merge_facts.items()
                                  if key != "warnings"}
                validate_facts["summaries_dropped"] = int(merge_facts.get("summaries_dropped", 0)) + sum(
                    int((outcome.get("facts") or {}).get("summaries_dropped", 0))
                    for outcome in outcomes.values())
                steps.finish("validate", warnings=final_warnings,
                             warning_entries=notices.warning_entries(final_warnings),
                             **validate_facts)
                log("Review gate passed after 0 fix round(s)")
                blocks_path = _write_validated_blocks(out, log, final_blocks, document=final_document)
                _log_usage(log, cfg, state, cfg["backend"]["model"], 0)
            except Exception as exc:
                print(redact(f"ERROR [{stage}]: {exc}"), file=stream, flush=True)
                raise
    except Exception as exc:
        status = "cancelled" if str(exc) == "Run cancelled" else "failed"
        state["error"] = redact(str(exc))
        state["failed_parts"] = failed_parts
        steps.fail(exc, status)
        summary = _build_summary(state, status, stage)
        _write_summary(out, summary)
        emit("error", message=state["error"],
             validation_errors=state.get("validation_errors", []), summary=summary)
        raise
    done_status = "done_with_errors" if failed_parts else "done"
    summary = _build_summary(state, done_status, "done")
    _write_summary(out, summary)
    emit("done", blocks_path=blocks_path, summary=summary,
         failed_parts=[dict(part) for part in failed_parts])
    return blocks_path


def revalidate(run_dir, output_root, on_event=None, source_path=None):
    """Re-run deterministic validation from the latest saved raw response
    in run_dir into a NEW run directory (zero AI requests, old evidence untouched)."""
    old_run = Path(run_dir)
    old_meta = _read_json_mapping(old_run / "meta.json")
    old_summary = _read_json_mapping(old_run / "summary.json")
    is_split = isinstance(old_summary.get("parts"), list) and bool(old_summary.get("parts"))
    raw_file = None if is_split else (_latest_attempt_file(old_run) if old_run.is_dir() else None)
    source_verified = False
    try:
        if not old_run.is_dir():
            raise RuntimeError("Không tìm thấy thư mục lần chạy để kiểm tra lại.")
        if not is_split and raw_file is None:
            raise RuntimeError(_RAW_MISSING)
        meta_source = old_meta.get("source_path")
        meta_hash = old_meta.get("source_sha256")
        meta_files_hash = old_meta.get("source_files_sha256")
        if isinstance(meta_source, str) and meta_source.strip() \
                and isinstance(meta_hash, (str, dict)):
            source_md = _resolve_override_source(meta_source, old_meta)
            if source_md is None:
                raise RuntimeError(_SOURCE_MISSING)
            source_root_meta = old_meta.get("source_root")
            hash_base = Path(source_root_meta).expanduser() if isinstance(source_root_meta, str) \
                and source_root_meta.strip() and isinstance(meta_hash, dict) else source_md.parent
            if isinstance(meta_hash, str):
                ok = _sha256_file(source_md) == meta_hash
            else:
                ok = _verify_hash_map(hash_base, meta_hash)
            if ok and isinstance(meta_files_hash, dict):
                ok = _verify_hash_map(source_md.parent, meta_files_hash)
            if not ok:
                raise RuntimeError(_SOURCE_HASH_MISMATCH)
            source_verified = True
        else:
            source_md = _resolve_override_source(source_path, old_meta)
            if source_md is None:
                raise RuntimeError(_SOURCE_MISSING)
            source_verified = False
    except Exception as exc:
        message = redact(str(exc))
        if on_event is not None:
            on_event(dict(kind="error", stage="input", output_dir=None, log_path=None,
                          message=message, validation_errors=[], summary=None))
        raise

    cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    output_root = Path(output_root or default_output_root()).absolute()
    lesson, = inputs.load(source_md, cfg["input"], exclude=output_root)
    recorded_mode = old_summary.get("mode") or old_meta.get("run_mode")
    revalidate_mode = recorded_mode if recorded_mode in ("summary", "full") else "full"
    mode = revalidate_mode
    if is_split:
        return _revalidate_split_run(old_run, old_meta, old_summary, source_md, lesson,
                                     cfg, output_root, on_event, source_verified,
                                     mode=revalidate_mode)
    md = lesson.path
    sources = lesson.sources
    md_text = sources[md.name]
    raw_text = raw_file.read_text(encoding="utf-8")
    original_prompt_version = old_summary.get("prompt_version") if isinstance(
        old_summary.get("prompt_version"), str) else stages.PROMPT_VERSION
    old_model = old_summary.get("requested_model") or old_summary.get("model") \
        or cfg["backend"]["model"]
    parent = output_root / md.parent.name
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=parent))
    (out / "logs").mkdir()
    path = out / "logs" / "run.log"
    log_path = path
    stage = "stage2"
    state = {"started": time.monotonic(), "results": [], "warnings": [],
             "warning_entries": [],
             "validation_errors": [], "pipeline_requests": 0, "fix_rounds": 0,
             "context_window": old_summary.get("context_window", 0) or 0,
             "mode": revalidate_mode,
             "split": False, "adapter": old_summary.get("adapter"),
            "requested_model": old_model,
             "error": None, "events": [],
             "profile": None, "profile_reason": None, "profile_reason_code": None,
             "revalidated_from": old_run.resolve().name,
             "prompt_version": original_prompt_version,
             "source_verified": source_verified}

    def emit(kind, **payload):
        if on_event is not None:
            on_event(dict(kind=kind, stage=stage, output_dir=out, log_path=log_path, **payload))

    steps = _StepTracker(emit, state)
    try:
        with path.open("w", encoding="utf-8") as stream:
            def log(message):
                message = redact(message)
                print(message, flush=True)
                print(message, file=stream, flush=True)
                if message.startswith("WARNING: "):
                    msg = message.removeprefix("WARNING: ")
                    state["warnings"].append(msg)
                    entry = notices.warning_entry(msg)
                    state["warning_entries"].append(entry)
                    emit("warning", message=msg, warning_entries=[entry])

            try:
                shutil.copyfile(raw_file, out / "attempt0.raw.txt")
                meta = dict(old_meta)
                meta.setdefault("mode", "file")
                meta.setdefault("lessons", [md.name])
                meta.setdefault("lesson", md.name)
                meta["run_mode"] = mode
                meta.update(_source_meta_fields(
                    md, lesson, folder_input=meta.get("mode") == "folder",
                    source_root=old_meta.get("source_root")))
                (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
                lesson_dir = _stage_assets(lesson, out)
                if not source_verified:
                    log("WARNING: " + _UNVERIFIED_SOURCE_WARNING)
                steps.start("read")
                steps.finish("read", **_read_facts(lesson))
                for warning in lesson.warnings:
                    log("WARNING: " + warning)
                master_file = old_run / "master_prompt.txt"
                master_chars = len(master_file.read_text(encoding="utf-8")) if master_file.is_file() else 0
                layers = next((event.get("layers") for event in old_summary.get("events", [])
                               if isinstance(event, dict) and event.get("step") == "prompt"
                               and isinstance(event.get("layers"), list)), [])
                scene_name = next((layer.split(":", 1)[1] for layer in layers
                                   if isinstance(layer, str)
                                   and layer.startswith("scene_vocabulary:")
                                   and layer.split(":", 1)[1]), None)
                if scene_name is None:
                    log("WARNING: " + _SCENE_PROFILE_FALLBACK)
                    scene_name = "coding"
                    profile_reason = "old run has no recorded scene profile; using coding"
                    profile_reason_code = "old_run_fallback"
                else:
                    profile_reason = "recorded in original prompt"
                    profile_reason_code = "recorded_profile"
                state["profile"] = scene_name
                state["profile_reason"] = profile_reason
                state["profile_reason_code"] = profile_reason_code
                scene_profile = stages.load_scene_profile(scene_name)
                profile_rules = stages.load_profile_rules(scene_name)
                steps.start("prompt")
                steps.finish("prompt", prompt_version=original_prompt_version,
                             chars=master_chars, layers=list(layers),
                             profile=scene_name, profile_reason=profile_reason,
                             profile_reason_code=profile_reason_code)
                steps.start("generate", reused=True, skipped=True)
                steps.finish("generate", reused=True, skipped=True, request_sent=False,
                             tokens=None, tokens_reported=False)
                steps.start("validate")
                document = {}
                blocks, errs, warnings, validate_facts = stages.validate_response(
                    raw_text, md_text, lesson_dir, sources, cfg, document_out=document,
                    scene_profile=scene_profile, profile_rules=profile_rules, mode=revalidate_mode)
                for warning in warnings:
                    log("WARNING: " + warning)
                state["validation_errors"] = list(errs)
                if errs:
                    first = redact(str(errs[0])).splitlines()[0][:200] if errs else "validation failed"
                    steps.finish("validate", status="failed", message=first,
                                 warning_entries=notices.warning_entries(warnings), **validate_facts)
                    log(f"Review gate errors (attempt 0): {errs}")
                    (out / "last_errors.txt").write_text(redact("\n".join(errs)), encoding="utf-8")
                    raise RuntimeError("Review gate failed after 0 fix rounds. Last attempt and errors kept in %s:\n%s"
                                       % (out, redact("\n".join(errs))))
                steps.finish("validate", warnings=list(warnings),
                             warning_entries=notices.warning_entries(warnings), **{
                    key: value for key, value in validate_facts.items() if key != "warnings"})
                log("Review gate passed after 0 fix round(s)")
                blocks_path = _write_validated_blocks(out, log, blocks, document=document)
                _log_usage(log, cfg, state, cfg["backend"]["model"], 0)
            except Exception as exc:
                print(redact(f"ERROR [{stage}]: {exc}"), file=stream, flush=True)
                raise
    except Exception as exc:
        status = "cancelled" if str(exc) == "Run cancelled" else "failed"
        state["error"] = redact(str(exc))
        steps.fail(exc, status)
        summary = _build_summary(state, status, stage)
        _write_summary(out, summary)
        emit("error", message=state["error"],
             validation_errors=state.get("validation_errors", []), summary=summary)
        raise
    done_status = "done_with_errors" if state.get("failed_parts") else "done"
    summary = _build_summary(state, done_status, "done")
    _write_summary(out, summary)
    emit("done", blocks_path=blocks_path, summary=summary,
         failed_parts=[dict(part) for part in state.get("failed_parts", [])])
    return blocks_path

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate blocks.json for a lesson file or folder.")
    parser.add_argument("md_path")
    parser.add_argument("--adapter", help="CLI adapter name (default from config.toml [backend].adapter)")
    parser.add_argument("--model", help="model id for the selected adapter (default from config.toml [backend].model)")
    parser.add_argument("--mode", choices=("summary", "full"), default="summary",
                        help="generation mode (default: summary)")
    parser.add_argument("--max-parallel", type=int, default=None,
                        help="override [flow].max_parallel_generate for this run")
    args = parser.parse_args()
    main(args.md_path, adapter=args.adapter, model=args.model,
         mode=args.mode, max_parallel=args.max_parallel)
