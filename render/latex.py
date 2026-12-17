"""blocks.json -> LaTeX -> PDF. Reads blocks only. Emits a manifest of rendered block ids + badge flags."""
import json, re, shutil, subprocess
from pathlib import Path
from pipeline import fonts, inputs
from render.process import run

MARK = "AI-generated, unverified"

def esc(s):
    m = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
         "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(m.get(c, c) for c in s)

def inline(s):
    out = []
    for part in re.split(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*)", s):
        if part.startswith("`") and part.endswith("`") and len(part) > 2: out.append(r"\texttt{" + esc(part[1:-1]) + "}")
        elif part.startswith("**") and part.endswith("**") and len(part) > 4: out.append(r"\textbf{" + esc(part[2:-2]) + "}")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2: out.append(r"\emph{" + esc(part[1:-1]) + "}")
        else: out.append(esc(part))
    return "".join(out)


class Renderer:
    def __init__(self, blocks, lesson_dir, out_dir, cfg, lang, log=print):
        self.blocks, self.lesson_dir, self.out, self.cfg, self.lang, self.log = blocks, Path(lesson_dir), Path(out_dir), cfg, lang, log
        self.tex_dir = self.out / "tex"; self.tex_dir.mkdir(parents=True, exist_ok=True)
        self.manifest, self.warnings = [], []

    def badge(self, b):
        return r"\aibadge{" + MARK + "}\n" if b["provenance"] != "source" else ""

    def listing(self, name, text, lang=None):
        """Verbatim, UTF-8 safe (fvextra). No syntax highlighting; `lang` is informational only."""
        (self.tex_dir / name).write_text(text.replace("\r\n", "\n"), encoding="utf-8")
        return rf"\VerbatimInput{{{name}}}" + "\n"

    def placeholder(self, b, why):
        warning = f"{b['id']}: diagram degraded to placeholder ({why})"
        self.warnings.append(warning)
        self.log("WARNING: " + warning)
        return r"\placeholder{" + inline(b.get("caption", "")) + "}{" + esc(why) + "}\n"

    def diagram(self, b):
        k = b["kind"]
        if k == "reference":
            return self.placeholder(b, "image not available; reference only")
        if k == "embedded":
            src = (self.lesson_dir / b["asset_path"]).resolve()
            if not src.is_relative_to(self.lesson_dir.resolve()):
                raise ValueError("asset escapes staged directory")
            if not src.is_file(): return self.placeholder(b, f"asset missing: {b['asset_path']}")
            if not inputs._usable_image(src, src.read_bytes(), self.cfg["input"]):
                return self.placeholder(b, "image cannot be decoded")
            staged = self.tex_dir / (b["id"] + src.suffix.lower())
            shutil.copy(src, staged)
            src = staged
            if src.suffix.lower() == ".svg":
                dst = self.tex_dir / (b["id"] + ".pdf")
                cmd = (["rsvg-convert", "-f", "pdf", "-o", str(dst), str(src)] if shutil.which("rsvg-convert") else
                       ["inkscape", str(src), "--export-type=pdf", "--export-filename=" + str(dst)])
                try:
                    r = run(cmd, self.tex_dir, self.cfg["render"]["latex_build_timeout_s"])
                except (OSError, subprocess.TimeoutExpired):
                    return self.placeholder(b, "SVG conversion unavailable or timed out")
                if r.returncode != 0 or not dst.exists(): return self.placeholder(b, "SVG conversion failed")
            else:
                dst = src
            return r"\figimg{" + dst.name + "}{" + inline(b["caption"]) + "}\n"
        # tikz: compile in isolation so one bad diagram cannot fail the build
        d = self.tex_dir / ("tikz_" + b["id"]); d.mkdir(exist_ok=True)
        (d / "d.tex").write_text("\\documentclass{article}\n" + self.fontpre + "\n\\usepackage{tikz}\n\\usetikzlibrary{positioning,arrows.meta,shapes.geometric,calc}\n\\usepackage[active,tightpage]{preview}\n\\PreviewEnvironment{tikzpicture}\n\\setlength\\PreviewBorder{4pt}\n\\pagestyle{empty}\n\\begin{document}\n" + b["tikz"] + "\n\\end{document}\n", encoding="utf-8")
        for attempt in range(2):
            try:
                r = run(["xelatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "d.tex"], d,
                        self.cfg["render"]["latex_build_timeout_s"])
                (d / f"attempt{attempt}.log").write_text(r.stdout + r.stderr, encoding="utf-8")
                if r.returncode == 0 and (d / "d.pdf").exists():
                    break
            except (OSError, subprocess.TimeoutExpired) as exc:
                (d / f"attempt{attempt}.log").write_text(str(exc), encoding="utf-8")
        else:
            return self.placeholder(b, "TikZ failed after two compile attempts")
        return r"\figimg{" + f"tikz_{b['id']}/d.pdf" + "}{" + inline(b["caption"]) + "}\n"

    def block(self, b):
        t, s = b["type"], ""
        if b.get("title"): s += r"\section*{" + inline(b["title"]) + "}\n"
        if t in ("theory", "note"):
            body = inline(b["text"])
            s += (r"\begin{notebox}" + "\n" + self.badge(b) + body + "\n" + r"\end{notebox}" + "\n") if t == "note" else self.badge(b) + body + "\n\n"
        elif t == "code":
            s += self.badge(b) + self.listing(f"{b['id']}.txt", b["text"], b["lang"])
        elif t == "terminal":
            if b["shell"].lower() in {"powershell", "pwsh", "cmd", "bat", "batch"}:
                s += r"\termlabel{Needs verification}" + "\n"
            s += r"\termlabel{Input (" + esc(b["shell"]) + ")}" + "\n" + self.listing(f"{b['id']}_in.txt", b["input"])
            s += r"\termlabel{Output}" + "\n"
            s += (self.badge(b) + self.listing(f"{b['id']}_out.txt", b["output"])) if b["output"].strip() else r"{\small\emph{(no output)}}" + "\n\n"
        elif t == "table":
            n = len(b["header"])
            s += self.badge(b) + r"\begin{tabularx}{\linewidth}{|" + "|".join(["X"] * n) + "|}\\hline\n"
            s += " & ".join(r"\textbf{" + inline(h) + "}" for h in b["header"]) + r" \\ \hline" + "\n"
            for row in b["rows"]: s += " & ".join(inline(c) for c in row) + r" \\ \hline" + "\n"
            s += "\\end{tabularx}\n\n"
        elif t == "diagram":
            s += self.badge(b) + self.diagram(b)
        self.manifest.append({"id": b["id"], "type": t, "provenance": b["provenance"], "badged": MARK in s})
        return s + "\n"

    def build(self, title):
        f = self.cfg["fonts"]
        def font(prefs):
            for fam in prefs:
                r = fonts.static(fam)
                if r: self.log(f"font: {fam} (static)"); return r
            raise RuntimeError(f"no static font among {prefs}")
        tname, topt = font([f["text"], f["fallback_text"]]); mname, mopt = font([f["mono"], f["fallback_mono"]])
        self.fontpre = rf"\usepackage{{fontspec}}\setmainfont{{{tname}}}{topt}\setmonofont{{{mname}}}{mopt}"
        body_parts = []
        for index, original in enumerate(self.blocks):
            b = dict(original, id=f"block{index:04d}")
            body_parts.append(self.block(b))
            self.manifest[-1]["id"] = original["id"]
        body = "".join(body_parts)
        if any(m["provenance"] != "source" and not m["badged"] for m in self.manifest):
            raise ValueError("missing provenance marker")
        lang = "vietnamese" if self.lang == "vi" else "english"
        pre = rf"""\documentclass[11pt,a4paper]{{article}}
\usepackage[margin=2.2cm]{{geometry}}
\usepackage{{fontspec}}\usepackage{{polyglossia}}\setmainlanguage{{{lang}}}
\setmainfont{{{tname}}}{topt}\setmonofont{{{mname}}}{mopt}
\usepackage{{xcolor}}\usepackage{{graphicx}}\usepackage{{tabularx}}\usepackage{{tikz}}\usepackage{{fvextra}}
\fvset{{fontsize=\small,breaklines=true,breakanywhere=true,frame=single,framesep=2mm,numbers=none}}
\newcommand{{\aibadge}}[1]{{\par\noindent{{\small\sffamily\color{{red!70!black}}\fbox{{\strut #1}}}}\par\smallskip}}
\newcommand{{\termlabel}}[1]{{\par\noindent{{\small\sffamily\bfseries #1}}\par}}
\newcommand{{\figimg}}[2]{{\begin{{center}}\includegraphics[width=.8\linewidth,height=7cm,keepaspectratio]{{#1}}\\[2pt]{{\small\emph{{#2}}}}\end{{center}}}}
\newcommand{{\placeholder}}[2]{{\begin{{center}}\fbox{{\parbox{{.85\linewidth}}{{\small\textbf{{[Diagram placeholder]}} #1\\\emph{{#2}}}}}}\end{{center}}}}
\newenvironment{{notebox}}{{\par\noindent\begin{{minipage}}{{\linewidth}}\hrule\smallskip}}{{\smallskip\hrule\end{{minipage}}\par\medskip}}
\setlength{{\parindent}}{{0pt}}\setlength{{\parskip}}{{.6em}}
\begin{{document}}
\title{{{inline(title)}}}\date{{}}\maketitle
"""
        (self.tex_dir / "lesson.tex").write_text(pre + body + "\\end{document}\n", encoding="utf-8")
        (self.out / "logs").mkdir(exist_ok=True)
        try:
            r = run(["latexmk", "-xelatex", "-latexoption=-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "lesson.tex"], self.tex_dir, self.cfg["render"]["latex_build_timeout_s"])
        except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
            (self.out / "logs" / "latexmk.log").write_text(str(exc), encoding="utf-8")
            raise RuntimeError(f"LaTeX build failed: {exc}; see logs/latexmk.log") from exc
        (self.out / "logs" / "latexmk.log").write_text(r.stdout + r.stderr)
        pdf = self.tex_dir / "lesson.pdf"
        if r.returncode != 0 or not pdf.exists():
            first = next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith("!")), "see logs/latexmk.log")
            raise RuntimeError(f"LaTeX build failed: {first}")
        final = self.out / "lesson.pdf"; shutil.copy(pdf, final)
        (self.out / "manifest.latex.json").write_text(json.dumps(self.manifest, indent=1))
        return final
