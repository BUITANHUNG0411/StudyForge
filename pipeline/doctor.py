"""Preflight check: report what is present/missing. Exit 1 if anything required is missing."""
import shutil, subprocess, sys, tempfile, tomllib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import fonts as F

ROOT = Path(__file__).resolve().parent.parent

def font_ok(name):
    out = subprocess.run(["fc-list", f":family={name}"], capture_output=True, text=True).stdout
    return bool(out.strip())

TRIAL = r"""\documentclass{article}
\usepackage{fontspec}\usepackage{polyglossia}\usepackage{tikz}\usepackage{fvextra}\usepackage{tabularx}\usepackage{graphicx}\usepackage{xcolor}\usepackage[active,tightpage]{preview}
\setmainlanguage{vietnamese}
\begin{document}Trial \begin{tikzpicture}\draw (0,0)--(1,1);\end{tikzpicture}
\begin{Verbatim}
x=1
\end{Verbatim}
\end{document}
"""

def trial_compile():
    """Compile a minimal doc loading fontspec, tikz, fvextra, polyglossia."""
    if not shutil.which("xelatex"):
        return False, "xelatex missing"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "t.tex").write_text(TRIAL)
        r = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "t.tex"],
                           cwd=d, capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            return True, ""
        err = [l for l in r.stdout.splitlines() if l.startswith("!") or "not found" in l]
        return False, "; ".join(err[:3]) or "compile failed"

def main():
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    f = cfg["fonts"]
    rows = []  # (label, ok, required, detail)
    rows.append(("python>=3.11", sys.version_info >= (3, 11), True, sys.version.split()[0]))
    for b in ("xelatex", "latexmk", "claude"):
        p = shutil.which(b); rows.append((b, bool(p), True, p or ""))
    svg = shutil.which("rsvg-convert") or shutil.which("inkscape")
    rows.append(("rsvg-convert|inkscape", bool(svg), True, svg or ""))
    r = subprocess.run([sys.executable, "-c", "import PySide6, PySide6.QtPdf, PySide6.QtQml; print(PySide6.__version__)"],
                       capture_output=True, text=True)
    rows.append(("PySide6 (incl. QtPdf, QtQml)", r.returncode == 0,
                 True, r.stdout.strip() or (r.stderr.strip().splitlines() or ["not installed"])[-1]))
    for key in ("text", "sans", "mono"):
        rows.append((f"font {f[key]}", font_ok(f[key]), False, "preferred"))
    for key in ("fallback_text", "fallback_mono"):
        rows.append((f"font {f[key]}", font_ok(f[key]), False, "fallback"))
    # xdvipdfmx cannot embed variable fonts: require a STATIC (embeddable) file per role
    text_ok = mono_ok = False
    for role, prefs in (("text", [f["text"], f["fallback_text"]]), ("mono", [f["mono"], f["fallback_mono"]])):
        found = None
        for fam in prefs:
            if F.static(fam): found = fam; break
        if found and found != prefs[0]:
            print(f"[warn   ] {role} font {prefs[0]!r} has no static (embeddable) files; using fallback {found!r}")
        if role == "text": text_ok = bool(found)
        else: mono_ok = bool(found)
    rows.append(("embeddable static text font (preferred or fallback)", text_ok, True, ""))
    rows.append(("embeddable static mono font (preferred or fallback)", mono_ok, True, ""))
    ok, why = trial_compile()
    rows.append(("xelatex trial (fontspec, polyglossia, tikz, fvextra, tabularx, graphicx, xcolor, preview)", ok, True, why))
    skill = Path.home() / ".claude/skills/prompt-master/SKILL.md"
    rows.append(("prompt-master skill", skill.exists(), True, str(skill)))
    samples = list((ROOT / "samples").glob("**/*.md")) if (ROOT / "samples").exists() else []
    rows.append(("sample lesson under samples/", bool(samples), True, str(samples[0]) if samples else ""))
    bad = False
    for label, ok, req, detail in rows:
        mark = "OK " if ok else ("MISSING" if req else "absent")
        print(f"[{mark:7}] {label} {detail}")
        bad |= (not ok and req)
    sys.exit(1 if bad else 0)

main()
