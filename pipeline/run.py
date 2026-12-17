"""Vertical slice: lesson.md -> master prompt -> blocks.json -> PDF. Usage: python3 -m pipeline.run samples/vi-gpio/lesson.md"""
import json, re, sys, tempfile, tomllib
from datetime import datetime
from pathlib import Path
from pipeline import stages
from render.latex import Renderer

ROOT = Path(__file__).resolve().parent.parent

def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip()

def main(md_path, on_event=None, *, output_root=None):
    """Run one lesson. Deliver synchronous event dictionaries and return its PDF path."""
    stage = "input"
    out = log_path = None

    def emit(kind, **payload):
        if on_event is not None:
            on_event(dict(kind=kind, stage=stage, output_dir=out, log_path=log_path, **payload))

    def change_stage(name):
        nonlocal stage
        stage = name
        emit("stage")

    try:
        md = Path(md_path).resolve()
        parent = Path(output_root or ROOT / "out") / md.parent.name
        parent.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=parent))
        (out / "logs").mkdir()
        path = out / "logs" / "run.log"
        with path.open("w", encoding="utf-8") as stream:
            log_path = path

            def log(message):
                print(message, flush=True)
                print(message, file=stream, flush=True)
                if message.startswith("WARNING: "):
                    emit("warning", message=message.removeprefix("WARNING: "))

            try:
                change_stage("input")
                pdf = _generate(md, out, log, emit, change_stage)
            except Exception as exc:
                print(f"ERROR [{stage}]: {exc}", file=stream, flush=True)
                raise
    except Exception as exc:
        emit("error", message=str(exc))
        raise
    emit("done", pdf_path=pdf)
    return pdf


def _generate(md, out, log, emit, change_stage):
    cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    lesson_dir = md.parent
    md_text = md.read_text(encoding="utf-8")
    sources = {md.name: md_text}
    warnings = []
    # assets: relative to the .md; missing/broken is a warning
    manifest = []
    for ref in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", md_text):
        if re.match(r"^\w+://", ref): continue
        p = lesson_dir / ref
        ok = p.is_file() and p.stat().st_size > 0
        manifest.append(f"{ref}: {'exists' if ok else 'MISSING'}")
        if not ok: warnings.append(f"missing asset: {ref}")
    for w in warnings: log("WARNING: " + w)
    docs = {"universal": section((ROOT / "CLAUDE.md").read_text(), "Universal content rules (all subjects)"),
            "profile": (ROOT / "profiles" / "coding.md").read_text()}
    change_stage("stage1")
    master, s1 = stages.stage1(md_text, lesson_dir, sources, cfg, docs, log)
    (out / "master_prompt.txt").write_text(master, encoding="utf-8")
    emit("master_prompt", text=master)
    window = s1["context_window"]; budget = int(window * cfg["input"]["context_use_fraction"])
    est = int(len(md_text) / 2.5)  # conservative chars->tokens
    split = est > budget
    log(f"Context window {window}; budget {budget}; estimated lesson tokens {est}; splitting triggered: {split}")
    if split: raise RuntimeError("lesson exceeds budget; splitting is not implemented in this slice")
    change_stage("stage2")
    blocks, rounds, _ = stages.stage2_and_gate(master, md_text, "\n".join(manifest), lesson_dir, sources, cfg, s1["session_id"], out, log, on_round=lambda n: emit("review_round", attempt=n))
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
    summary = {"context_window": window, "split": split, "fix_rounds": rounds, "warnings": warnings + rd.warnings, "manifest": rd.manifest}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    return pdf

if __name__ == "__main__":
    main(sys.argv[1])
