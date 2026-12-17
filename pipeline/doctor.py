"""Preflight check: report what is present/missing. Exit 1 if anything required is missing."""
import shutil, subprocess, sys, tempfile, tomllib
from typing import NamedTuple
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backends import opencode
from pipeline import fonts as F

ROOT = Path(__file__).resolve().parent.parent

def font_ok(name):
    out = subprocess.run(["fc-list", f":family={name}"], capture_output=True, text=True, timeout=10, check=True).stdout
    return bool(out.strip())

TRIAL = r"""\documentclass{article}
\usepackage{fontspec}\usepackage{polyglossia}\usepackage{tikz}\usepackage{fvextra}\usepackage{tabularx}\usepackage{graphicx}\usepackage[table]{xcolor}\usepackage{longtable}\usepackage{array}\usepackage{ragged2e}\usepackage{tcolorbox}\tcbuselibrary{breakable}\usepackage{float}\usepackage{caption}\usepackage{titletoc}\usepackage{titlesec}\usepackage{hyperref}\usepackage{xurl}\usepackage{needspace}\usepackage[active,tightpage]{preview}
\setmainlanguage{vietnamese}
\begin{document}Trial \begin{tikzpicture}\draw (0,0)--(1,1);\end{tikzpicture}
\begin{Verbatim}
x=1
\end{Verbatim}
\end{document}
"""

RENDER_PACKAGES = (
    "fontspec.sty", "polyglossia.sty", "geometry.sty", "xcolor.sty", "graphicx.sty",
    "longtable.sty", "array.sty", "ragged2e.sty", "fvextra.sty", "tcolorbox.sty",
    "tikz.sty", "float.sty", "caption.sty", "titletoc.sty",
    "titlesec.sty", "hyperref.sty", "xurl.sty", "preview.sty", "tabularx.sty",
    "colortbl.sty", "needspace.sty",
)


def missing_packages():
    if not shutil.which("kpsewhich"):
        return ["kpsewhich"]
    missing = []
    for package in RENDER_PACKAGES:
        result = subprocess.run(["kpsewhich", package], capture_output=True, text=True, timeout=10)
        if result.returncode != 0 or not result.stdout.strip():
            missing.append(package)
    return missing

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

class Check(NamedTuple):
    label: str
    ok: bool
    required: bool
    detail: str


def probe(action):
    try:
        return action(), ""
    except subprocess.TimeoutExpired:
        return None, "check timed out"
    except (OSError, subprocess.CalledProcessError) as error:
        return None, f"check unavailable ({type(error).__name__})"


def checks():
    """Yield preflight results in display order without printing or exiting."""
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    f = cfg["fonts"]
    yield Check("python>=3.11", sys.version_info >= (3, 11), True, sys.version.split()[0])
    for name in ("xelatex", "latexmk", "opencode", "bwrap", "prlimit"):
        path = shutil.which(name)
        yield Check(name, bool(path), True, path or "")
    logged_in, detail = probe(opencode.logged_in)
    yield Check("OpenCode login", bool(logged_in), True, detail or ("" if logged_in else "run `opencode auth login`"))
    svg = shutil.which("rsvg-convert") or shutil.which("inkscape")
    yield Check("rsvg-convert|inkscape", bool(svg), True, svg or "")
    qt, detail = probe(lambda: subprocess.run(
        [sys.executable, "-c", "import PySide6, PySide6.QtPdf, PySide6.QtQml; print(PySide6.__version__)"],
        capture_output=True, text=True, timeout=20, check=True))
    yield Check("PySide6 (incl. QtPdf, QtQml)", qt is not None, True, qt.stdout.strip() if qt else detail)
    for key in ("text", "sans", "mono", "fallback_text", "fallback_mono"):
        ok, detail = probe(lambda: font_ok(f[key]))
        yield Check(f"font {f[key]}", bool(ok), False, detail or "configured family")
    for role in ("text", "mono"):
        detail = "no static font found"
        for name in (f[role], f["fallback_" + role]):
            found, why = probe(lambda: F.static(name))
            if found:
                detail = name
                break
            if why:
                detail = why
        if found and name != f[role]:
            yield Check(f"{role} preferred static font", False, False,
                        f"{f[role]!r} has no static (embeddable) files; using fallback {name!r}")
        yield Check(f"embeddable static {role} font (preferred or fallback)", bool(found), True, detail)
    missing, why = probe(missing_packages)
    yield Check("LaTeX renderer packages", missing == [], True,
                "all present" if missing == [] else (why or "missing: " + ", ".join(missing or ["check failed"])))
    trial, why = probe(trial_compile)
    ok, detail = trial or (False, why)
    yield Check("xelatex trial", ok, True, detail)
    model = cfg.get("backend", {}).get("model", "")
    yield Check("backend model configured", bool(model), True, model or "set [backend].model in config.toml")
    sample = next((ROOT / "samples").glob("**/*.md"), None)
    yield Check("sample lesson under samples/", bool(sample), True, str(sample or ""))


def main():
    bad = False
    for row in checks():
        mark = "OK" if row.ok else ("MISSING" if row.required else "warn")
        print(f"[{mark:7}] {row.label} {row.detail}")
        bad |= row.required and not row.ok
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
