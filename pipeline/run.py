"""Vertical slice: lesson.md -> master prompt -> blocks.json -> PDF. Usage: python3 -m pipeline.run samples/vi-gpio/lesson.md"""
import json, re, sys, tempfile, time, tomllib
from datetime import datetime
from pathlib import Path
from pipeline import inputs, stages, cancellation, quality
from pipeline.stages import redact
from backends import opencode as backend
from render.latex import Renderer

ROOT = Path(__file__).resolve().parent.parent

def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip()

def main(md_path, on_event=None, *, output_root=None):
    """Return a PDF path for a file, or ordered PDF paths for a folder."""
    path = Path(md_path).absolute()
    output_root = Path(output_root or ROOT / "out").absolute()
    if not path.is_dir():
        return _one(path, output_root, on_event)
    try:
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        lessons = inputs.load(path, cfg["input"], exclude=output_root)
    except Exception as exc:
        if on_event is not None:
            on_event(dict(kind="error", stage="input", output_dir=None, log_path=None, message=redact(str(exc))))
        raise
    names = [lesson.path.relative_to(path).as_posix() for lesson in lessons]
    return [_one(lesson.path, output_root, on_event, lesson, names, name) for lesson, name in zip(lessons, names, strict=True)]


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

    def _send(self, step, status, started_at, ended_at, duration_s, **facts):
        payload = {"step": step, "status": status, "started_at": started_at,
                   "ended_at": ended_at, "duration_s": duration_s}
        payload.update(facts)
        self.emit("step", **payload)
        if status in ("done", "failed", "cancelled"):
            record = {"kind": "step", **payload}
            self.state.setdefault("events", []).append(record)

    def start(self, step, **facts):
        now = round(time.time(), 6)
        self.current = {"step": step, "started_at": now}
        self._send(step, "running", now, None, None, **facts)

    def update(self, step, **facts):
        if not self.current or self.current["step"] != step:
            return
        now = time.time()
        started = self.current["started_at"]
        self._send(step, "running", started, None, round(max(0.0, now - started), 3), **facts)

    def finish(self, step, status="done", **facts):
        now = time.time()
        if self.current and self.current["step"] == step:
            started = self.current["started_at"]
            self.current = None
        else:
            started = now
        self._send(step, status, round(started, 6), round(now, 6),
                   round(max(0.0, now - started), 3), **facts)

    def fail(self, exc, status="failed"):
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
    }


def _build_summary(state, status, stage):
    requested = state.get("requested_model")
    usage = _aggregate_usage(state.get("results", []), requested)
    return {
        "status": status,
        "stage": stage,
        "requested_model": requested,
        "actual_model": usage["actual_model"],
        "models_seen": usage["models_seen"],
        "model": requested or "",
        "pipeline_requests": int(state.get("pipeline_requests", 0)),
        "ai_requests": int(state.get("pipeline_requests", 0)),
        "auxiliary_requests": usage["auxiliary_requests"],
        "auxiliary_requests_reported": usage["auxiliary_requests"] is not None,
        "context_window": int(state.get("context_window", 0) or 0),
        "split": bool(state.get("split", False)),
        "fix_rounds": state.get("fix_rounds"),
        "tokens": usage["tokens"],
        "tokens_reported": usage["tokens_reported"],
        "reported_cost": usage["reported_cost"],
        "cost_reported": usage["cost_reported"],
        "elapsed_s": round(time.monotonic() - state["started"], 3),
        "prompt_version": stages.PROMPT_VERSION,
        "warnings": list(state.get("warnings", [])),
        "validation_errors": list(state.get("validation_errors", [])),
        "error": state.get("error"),
        "manifest": list(state.get("manifest", [])),
        "page_count": state.get("page_count"),
        "latex_errors": state.get("latex_errors", 0),
        "events": [dict(event) for event in state.get("events", [])],
    }


def _write_summary(out, summary):
    if out is not None:
        try:
            (Path(out) / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        except OSError:
            pass


def _one(md, output_root, on_event, lesson=None, batch=None, name=None):
    stage = "input"
    out = log_path = None
    state = {"started": time.monotonic(), "results": [], "warnings": [],
             "validation_errors": [], "pipeline_requests": 0, "fix_rounds": None,
             "context_window": 0, "split": False, "manifest": [],
             "requested_model": None, "error": None, "events": [],
             "page_count": None, "latex_errors": 0}

    def emit(kind, **payload):
        if on_event is not None:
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
                    emit("warning", message=msg)

            try:
                change_stage("input")
                steps.start("read")
                cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
                state["requested_model"] = cfg.get("backend", {}).get("model")
                if lesson is None:
                    lesson, = inputs.load(md, cfg["input"], exclude=output_root)
                meta = {"mode": "folder" if batch else "file", "lessons": batch or [md.name],
                        "lesson": name or md.name}
                (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
                steps.finish("read", **_read_facts(lesson))
                pdf = _generate(lesson, cfg, out, log, emit, change_stage, state, steps)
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
    summary = _build_summary(state, "done", "done")
    _write_summary(out, summary)
    emit("done", pdf_path=pdf, summary=summary)
    return pdf


def _generate(lesson, cfg, out, log, emit, change_stage, state, steps):
    md = lesson.path
    sources = lesson.sources
    md_text = sources[md.name]
    manifest = lesson.manifest
    warnings = lesson.warnings
    lesson_dir = out / "assets"
    lesson_dir.mkdir()
    for name, data in lesson.assets.items():
        dst = lesson_dir / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    for warning in warnings:
        log("WARNING: " + warning)
    docs = {"universal": section((ROOT / "CLAUDE.md").read_text(), "Universal content rules (all subjects)"),
            "profile": (ROOT / "profiles" / "coding.md").read_text()}
    change_stage("stage1")
    steps.start("prompt")
    master, s1 = stages.stage1(md_text, lesson_dir, sources, cfg, docs, log)
    (out / "master_prompt.txt").write_text(master, encoding="utf-8")
    emit("master_prompt", text=master)
    window = s1["context_window"]; budget = int(window * cfg["input"]["context_use_fraction"])
    state["context_window"] = window
    est = int(sum(len(source) for source in sources.values()) / 2.5)  # conservative chars->tokens
    split = est > budget
    state["split"] = split
    log(f"Context window {window}; budget {budget}; estimated lesson tokens {est}; splitting triggered: {split}")
    if split: raise RuntimeError("lesson exceeds budget; splitting is not implemented in this slice")
    steps.finish("prompt",
                 prompt_version=s1.get("prompt_version", stages.PROMPT_VERSION),
                 chars=len(master),
                 layers=list(s1.get("layers", stages.PROMPT_LAYERS)))
    change_stage("stage2")
    model = cfg.get("backend", {}).get("model")
    blocks, rounds, _last = stages.stage2_and_gate(
        master, md_text, "\n".join(manifest), lesson_dir, sources, cfg, s1["session_id"], out, log,
        rounds=cfg["flow"].get("review_rounds", 0), on_round=lambda n: emit("review_round", attempt=n),
        state=state, on_step=steps)
    if state.get("fix_rounds") is None:
        state["fix_rounds"] = rounds
    (out / "blocks.json").write_text(json.dumps({"blocks": blocks}, ensure_ascii=False, indent=1))
    title = _lesson_title(md_text, md)
    lang = "vi" if re.search(r"[ăâđêôơưĂÂĐÊÔƠƯ]", md_text) else "en"
    change_stage("render")
    outline = stages.source_outline(md_text)
    rd = Renderer(blocks, lesson_dir, out, cfg, lang, log, source_outline=outline)
    steps.start("diagrams")
    diagram_counts = rd.prepare_diagrams()
    steps.finish("diagrams", **diagram_counts)
    steps.start("render")
    pdf = rd.build(title)
    bad = [m for m in rd.manifest if m["provenance"] != "source" and not m["badged"]]
    assert [m["id"] for m in rd.manifest] == [b["id"] for b in blocks], "manifest differs from blocks.json"
    assert not bad, f"non-source blocks without marker: {bad}"
    state["manifest"] = rd.manifest
    state["page_count"] = rd.page_count
    state["latex_errors"] = rd.latex_errors
    steps.finish("render", page_count=rd.page_count, latex_errors=rd.latex_errors, pdf_path=str(pdf))
    try:
        quality.write_quality_report(
            pdf, source_text=md_text, blocks=blocks,
            warnings=list(state.get("warnings", [])),
            latex_errors=rd.latex_errors, lang=lang)
    except Exception as exc:
        try:
            quality.write_quality_report(
                pdf, report={"available": False, "error": str(exc)[:200]})
        except Exception:
            pass
    log(f"PDF: {pdf}")
    usage = _aggregate_usage(state.get("results", []), model)
    tokens = usage["tokens"]
    token_text = ("unknown" if not usage["tokens_reported"] else
                  f"in {tokens.get('input')} out {tokens.get('output')} reasoning {tokens.get('reasoning')}")
    cost_text = "unknown" if not usage["cost_reported"] else str(usage["reported_cost"])
    log(f"Usage: requested model {model}; actual model {usage['actual_model'] or 'unreported'}; "
        f"pipeline AI generation requests {state.get('pipeline_requests', 0)}; auxiliary requests unknown; "
        f"tokens {token_text}; reported cost {cost_text}; fix rounds {rounds}")
    return pdf

if __name__ == "__main__":
    main(sys.argv[1])
