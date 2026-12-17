"""Vertical slice: lesson.md -> master prompt -> blocks.json -> PDF. Usage: python3 -m pipeline.run samples/vi-gpio/lesson.md"""
import json, re, sys, tempfile, tomllib
from datetime import datetime
from pathlib import Path
from pipeline import inputs, stages, cancellation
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


def _one(md, output_root, on_event, lesson=None, batch=None, name=None):
    stage = "input"
    out = log_path = None

    def emit(kind, **payload):
        if on_event is not None:
            on_event(dict(kind=kind, stage=stage, output_dir=out, log_path=log_path, **payload))

    def change_stage(name):
        nonlocal stage
        cancellation.check()
        stage = name
        emit("stage")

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
                    emit("warning", message=message.removeprefix("WARNING: "))

            try:
                change_stage("input")
                cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
                if lesson is None:
                    lesson, = inputs.load(md, cfg["input"], exclude=output_root)
                meta = {"mode": "folder" if batch else "file", "lessons": batch or [md.name],
                        "lesson": name or md.name}
                (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
                pdf = _generate(lesson, cfg, out, log, emit, change_stage)
            except Exception as exc:
                print(redact(f"ERROR [{stage}]: {exc}"), file=stream, flush=True)
                raise
    except Exception as exc:
        emit("error", message=redact(str(exc)))
        raise
    emit("done", pdf_path=pdf)
    return pdf


def _generate(lesson, cfg, out, log, emit, change_stage):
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
    master, s1 = stages.stage1(md_text, lesson_dir, sources, cfg, docs, log)
    (out / "master_prompt.txt").write_text(master, encoding="utf-8")
    emit("master_prompt", text=master)
    window = s1["context_window"]; budget = int(window * cfg["input"]["context_use_fraction"])
    est = int(sum(len(source) for source in sources.values()) / 2.5)  # conservative chars->tokens
    split = est > budget
    log(f"Context window {window}; budget {budget}; estimated lesson tokens {est}; splitting triggered: {split}")
    if split: raise RuntimeError("lesson exceeds budget; splitting is not implemented in this slice")
    change_stage("stage2")
    model = cfg.get("backend", {}).get("model")
    before = backend.request_count()
    blocks, rounds, _ = stages.stage2_and_gate(master, md_text, "\n".join(manifest), lesson_dir, sources, cfg, s1["session_id"], out, log, rounds=cfg["flow"].get("review_rounds", 0), on_round=lambda n: emit("review_round", attempt=n))
    ai_requests = backend.request_count() - before
    (out / "blocks.json").write_text(json.dumps({"blocks": blocks}, ensure_ascii=False, indent=1))
    title = next((l[2:].strip() for l in md_text.splitlines() if l.startswith("# ")), md.stem)
    lang = "vi" if re.search(r"[ăâđêôơưĂÂĐÊÔƠƯ]", md_text) else "en"
    change_stage("render")
    rd = Renderer(blocks, lesson_dir, out, cfg, lang, log)
    pdf = rd.build(title)
    bad = [m for m in rd.manifest if m["provenance"] != "source" and not m["badged"]]
    assert [m["id"] for m in rd.manifest] == [b["id"] for b in blocks], "manifest differs from blocks.json"
    assert not bad, f"non-source blocks without marker: {bad}"
    log(f"PDF: {pdf}")
    log(f"Usage: model {model}; AI generation requests {ai_requests}; fix rounds {rounds}")
    summary = {"model": model, "ai_requests": ai_requests, "context_window": window, "split": split, "fix_rounds": rounds, "prompt_version": stages.PROMPT_VERSION, "warnings": warnings + rd.warnings, "manifest": rd.manifest}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    return pdf

if __name__ == "__main__":
    main(sys.argv[1])
