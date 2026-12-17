"""Vertical slice: lesson.md -> master prompt -> blocks.json -> PDF. Usage: python3 -m pipeline.run samples/vi-gpio/lesson.md"""
import json, re, sys, time, tomllib
from datetime import datetime
from pathlib import Path
from pipeline import stages, schema
from render.latex import Renderer

ROOT = Path(__file__).resolve().parent.parent

def section(text, heading):
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return m.group(1).strip()

def main(md_path):
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    md = Path(md_path).resolve(); lesson_dir = md.parent
    out = ROOT / "out" / lesson_dir.name / datetime.now().strftime("%Y%m%d-%H%M%S"); (out / "logs").mkdir(parents=True)
    logf = open(out / "logs" / "run.log", "w")
    def log(m): print(m, flush=True); logf.write(m + "\n"); logf.flush()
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
    master, s1 = stages.stage1(md_text, lesson_dir, sources, cfg, docs, log)
    (out / "master_prompt.txt").write_text(master)
    window = s1["context_window"]; budget = int(window * cfg["input"]["context_use_fraction"])
    est = int(len(md_text) / 2.5)  # conservative chars->tokens
    split = est > budget
    log(f"Context window {window}; budget {budget}; estimated lesson tokens {est}; splitting triggered: {split}")
    if split: raise RuntimeError("lesson exceeds budget; splitting is not implemented in this slice")
    blocks, rounds, _ = stages.stage2_and_gate(master, md_text, "\n".join(manifest), lesson_dir, sources, cfg, s1["session_id"], out, log)
    (out / "blocks.json").write_text(json.dumps({"blocks": blocks}, ensure_ascii=False, indent=1))
    title = next((l[2:].strip() for l in md_text.splitlines() if l.startswith("# ")), md.stem)
    lang = "vi" if re.search(r"[ăâđêôơưĂÂĐÊÔƠƯ]", md_text) else "en"
    rd = Renderer(blocks, lesson_dir, out, cfg, lang, log)
    pdf = rd.build(title)
    bad = [m for m in rd.manifest if m["provenance"] != "source" and not m["badged"]]
    assert [m["id"] for m in rd.manifest] == [b["id"] for b in blocks], "manifest differs from blocks.json"
    assert not bad, f"non-source blocks without marker: {bad}"
    for w in rd.warnings: log("WARNING: " + w)
    log(f"PDF: {pdf}")
    summary = {"context_window": window, "split": split, "fix_rounds": rounds, "warnings": warnings + rd.warnings, "manifest": rd.manifest}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))

if __name__ == "__main__":
    main(sys.argv[1])
