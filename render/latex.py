"""blocks.json -> LaTeX -> PDF. Reads blocks only. Emits a manifest of rendered block ids + badge flags."""
import json, re, shutil, subprocess
from pathlib import Path
from pipeline import fonts, inputs
from render.process import run

MARK = "AI-generated, unverified"

DEFAULT_COLORS = {
    "navy": "#17365D", "blue": "#2563EB", "teal": "#0F766E",
    "amber": "#D97706", "red": "#DC2626", "slate": "#475569", "light": "#F1F5F9",
}

LABELS = {
    "vi": {
        "doc_type": "Tài liệu học tập kỹ thuật",
        "contents": "Mục lục",
        "source_file": "Tệp nguồn",
        "input": "Lệnh",
        "output": "Đầu ra",
        "no_output": "(không có đầu ra)",
        "continued": "tiếp theo",
        "needs_verification": "Cần kiểm chứng",
        "note": "Ghi chú",
        "supplement": "Giải thích bổ sung",
        "placeholder": "Sơ đồ thay thế",
        "language": "Ngôn ngữ",
    },
    "en": {
        "doc_type": "Technical Study Document",
        "contents": "Contents",
        "source_file": "Source file",
        "input": "Input",
        "output": "Output",
        "no_output": "(no output)",
        "continued": "continued",
        "needs_verification": "Needs verification",
        "note": "Note",
        "supplement": "Supplementary explanation",
        "placeholder": "Diagram placeholder",
        "language": "Language",
    },
}


def esc(s):
    m = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
         "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(m.get(c, c) for c in s)


_TEXT_SYMBOLS = {"→": r"{\symfont →}", "←": r"{\symfont ←}"}
_SAFE_URL = re.compile(r"^https?://[A-Za-z0-9._~:/?=&%+-]+$")


def esc_text(s):
    return "".join(_TEXT_SYMBOLS.get(c, esc(c)) for c in s)


def esc_breakable(s):
    """Escape text and add zero-width break opportunities after technical separators,
    before CamelCase boundaries and inside long identifiers/hex literals."""
    out = []
    for idx, c in enumerate(s):
        out.append(_TEXT_SYMBOLS.get(c, esc(c)))
        if c in "_./:-,;()=":
            out.append(r"\allowbreak{}")
        elif idx > 0 and c.isupper() and s[idx - 1].islower():
            out.append(r"\allowbreak{}")
        elif idx > 0 and idx % 6 == 0 and c.isalnum() and s[idx - 1].isalnum():
            # Only add an interior break for long uninterrupted alphanumeric runs.
            start = idx
            while start > 0 and (s[start - 1].isalnum() or s[start - 1] in "_-."):
                start -= 1
            end = idx
            while end < len(s) and (s[end].isalnum() or s[end] in "_-."):
                end += 1
            if end - start >= 12:
                out.append(r"\allowbreak{}")
    return "".join(out)


def _strip_markdown(s):
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*\s][^*]*)\*", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return s


def plain_title(s):
    return _strip_markdown(s).strip()


def _url_latex(url):
    url = url.rstrip(".,;:)")
    if _SAFE_URL.fullmatch(url):
        return r"\url{" + url.replace("%", r"\%") + "}", ""
    return esc_text(url), ""


def inline(s, breakable=False):
    out = []
    pattern = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*|\[[^\]]+\]\([^)]+\)|https?://[^\s<>()]+)")
    pos = 0
    for m in pattern.finditer(s):
        if m.start() > pos:
            out.append(esc_breakable(s[pos:m.start()]) if breakable else esc_text(s[pos:m.start()]))
        part = m.group(0)
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append(r"\texttt{" + esc_breakable(part[1:-1]) + "}")
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append(r"\textbf{" + inline(part[2:-2], breakable=breakable) + "}")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(r"\emph{" + inline(part[1:-1], breakable=breakable) + "}")
        elif part.startswith("[") and "](" in part and part.endswith(")"):
            label, url = part[1:-1].split("](", 1)
            url = url.rstrip(".,;:)")
            if _SAFE_URL.fullmatch(url):
                out.append(r"\href{" + url.replace("%", r"\%") + "}{" + inline(label, breakable=breakable) + "}")
                tail = part[part.rfind(")") + 1:]
            else:
                out.append(esc_text(part))
        else:
            url = part.rstrip(".,;:)")
            tail = part[len(url):]
            good, _ = _url_latex(url)
            out.append(good + esc_text(tail))
        pos = m.end()
    if pos < len(s):
        out.append(esc_breakable(s[pos:]) if breakable else esc_text(s[pos:]))
    return "".join(out)


def render_text(text, breakable=False):
    """Render model Markdown text as paragraphs; numbered/bulleted lines keep their markers."""
    paragraphs = re.split(r"\n\s*\n", text.strip())
    rendered = []
    for para in paragraphs:
        lines = [ln.rstrip() for ln in para.splitlines() if ln.strip()]
        if not lines:
            continue
        if len(lines) > 1 and all(re.match(r"^\s*(?:[-*]|\d+\.)\s+", ln) for ln in lines):
            items = []
            for ln in lines:
                item = re.sub(r"^\s*", "", ln)
                items.append(r"\par\noindent\hangindent=1.4em\hangafter=1 " + inline(item, breakable=breakable))
            rendered.append("\n".join(items))
        else:
            rendered.append(inline(" ".join(ln.strip() for ln in lines), breakable=breakable))
    return (r"\par\medskip " .join(rendered)) if rendered else ""


# ---- deterministic local syntax highlighting (no shell escape, no external renderer) ----
_C_KEYWORDS = {
    "if", "else", "for", "while", "do", "switch", "case", "default", "break", "continue",
    "return", "goto", "sizeof", "typedef", "struct", "union", "enum", "static", "extern",
    "const", "volatile", "register", "inline", "auto", "restrict", "defined",
}
_C_TYPES = {
    "void", "char", "short", "int", "long", "float", "double", "signed", "unsigned",
    "bool", "size_t", "uint8_t", "uint16_t", "uint32_t", "uint64_t", "int8_t", "int16_t",
    "int32_t", "int64_t", "FILE",
}
_ASM_MNEMONICS = {
    "mov", "movs", "movw", "ldr", "ldrb", "ldrh", "str", "strb", "strh", "b", "bl", "bx",
    "bne", "beq", "bgt", "blt", "bge", "ble", "cmp", "cmn", "tst", "teq", "add", "adds",
    "sub", "subs", "mul", "and", "orr", "eor", "bic", "lsl", "lsr", "asr", "push", "pop",
    "nop", "svc", "cpsid", "cpsie", "wfi", "wfe", "msr", "mrs", "ldmia", "stmia", "adr",
    "ldr", "str", "cbz", "cbnz", "it", "ite", "itt",
}
_LD_KEYWORDS = {
    "ENTRY", "MEMORY", "SECTIONS", "REGION_ALIAS", "OUTPUT", "OUTPUT_ARCH", "OUTPUT_FORMAT",
    "PROVIDE", "PROVIDE_HIDDEN", "ALIGN", "AT", "KEEP", "SORT", "ORIGIN", "LENGTH",
    "ENTRY", "ASSERT", "INCLUDE", "GROUP", "INPUT", "STARTUP", "NOLOAD", "LOAD", "SUBALIGN",
}


def _hl_segment(kind, token):
    if kind == "plain" or not token:
        return token
    if kind == "ws":
        return token
    # Preserve exact whitespace by keeping whitespace runs outside colour macros.
    out = []
    for m in re.finditer(r"(\s+|\S+)", token):
        part = m.group(0)
        if part.isspace():
            out.append(part)
        else:
            out.append(r"\SFtok{sf" + kind + "}{" + esc(part) + "}")
    return "".join(out)


def highlight_text(text, lang):
    """Return fvextra source with coloured literal tokens, preserving every source character
    and whitespace run. Returns None when no highlighting applies (e.g. plain text)."""
    lang = (lang or "").lower()
    if lang in ("text", "txt", "plain", ""):
        return None
    c_family = lang in ("c", "h", "cpp", "hpp", "cc", "cxx", "java", "js", "ts", "javascript")
    hash_comment = lang in ("python", "py", "sh", "bash")
    c_like = c_family or hash_comment
    asm = lang in ("asm", "s", "arm", "armasm")
    ld = lang in ("ld", "lds", "linker")
    if not (c_like or asm or ld):
        return None
    result = []
    in_block_comment = False
    for line in text.replace("\r\n", "\n").split("\n"):
        out = []
        i, n = 0, len(line)
        first_word = True
        while i < n:
            ch = line[i]
            if in_block_comment:
                j = line.find("*/", i)
                if j < 0:
                    out.append(_hl_segment("slate", line[i:]))
                    i = n
                else:
                    out.append(_hl_segment("slate", line[i:j + 2]))
                    i = j + 2
                    in_block_comment = False
                continue
            if ch.isspace():
                j = i + 1
                while j < n and line[j].isspace():
                    j += 1
                out.append(line[i:j])
                i = j
                continue
            if ch == "/" and i + 1 < n and line[i + 1] == "*" and (c_like or ld):
                in_block_comment = True
                i += 2
                out.append(_hl_segment("slate", "/*"))
                continue
            if ((ch == "/" and i + 1 < n and line[i + 1] == "/") or (asm and ch == "@")) and (c_like or asm or ld):
                j = n if not (asm and ch == "@") else n
                out.append(_hl_segment("slate", line[i:j]))
                i = j
                continue
            if ch in ("\"", "'") and (c_like or asm or ld):
                j = i + 1
                while j < n:
                    if line[j] == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if line[j] == ch:
                        j += 1
                        break
                    j += 1
                out.append(_hl_segment("teal", line[i:j]))
                i = j
                first_word = False
                continue
            if ch == "#" and hash_comment and not asm:
                out.append(_hl_segment("slate", line[i:]))
                i = n
                continue
            if ch == "#" and c_family and not asm:
                j = i + 1
                while j < n and not line[j].isspace():
                    j += 1
                out.append(_hl_segment("navy", line[i:j]))
                i = j
                first_word = False
                continue
            m = re.match(r"0[xX][0-9A-Fa-f]+[uUlL]*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?[uUlLfF]*", line[i:])
            if m:
                out.append(_hl_segment("amber", m.group(0)))
                i += len(m.group(0))
                first_word = False
                continue
            if ch.isalnum() or ch == "_" or ord(ch) > 127:
                j = i + 1
                while j < n and (line[j].isalnum() or line[j] == "_" or ord(line[j]) > 127):
                    j += 1
                word = line[i:j]
                if c_like:
                    if word in _C_KEYWORDS: kind = "blue"
                    elif word in _C_TYPES: kind = "teal"
                    else: kind = "plain"
                elif asm:
                    low = word.lower()
                    if word.startswith("."): kind = "navy"
                    elif first_word and low in _ASM_MNEMONICS: kind = "blue"
                    elif re.fullmatch(r"(?:r\d+|sp|lr|pc|ip|fp|psr|cpsr|s\d+)", low): kind = "teal"
                    else: kind = "plain"
                else:
                    kind = "blue" if word in _LD_KEYWORDS else "plain"
                if kind == "plain":
                    out.append(word)
                else:
                    out.append(_hl_segment(kind, word))
                i = j
                first_word = False
                continue
            if ld and ch == ".":
                j = i + 1
                while j < n and (line[j].isalnum() or line[j] in "_."):
                    j += 1
                out.append(_hl_segment("navy", line[i:j]))
                i = j
                continue
            out.append(esc(ch))
            i += 1
        if in_block_comment:
            pass
        result.append("".join(out))
    return "\n".join(result) + "\n"


class Renderer:
    def __init__(self, blocks, lesson_dir, out_dir, cfg, lang, log=print):
        self.blocks, self.lesson_dir, self.out, self.cfg, self.lang, self.log = blocks, Path(lesson_dir), Path(out_dir), cfg, lang, log
        self.tex_dir = self.out / "tex"; self.tex_dir.mkdir(parents=True, exist_ok=True)
        self.manifest, self.warnings = [], []
        self.labels = LABELS.get(lang, LABELS["en"])
        self._heading_counter = 0
        self._last_heading = None
        meta = {}
        meta_path = self.out / "meta.json"
        try:
            if meta_path.is_file():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        self.source_file = meta.get("lesson") if isinstance(meta.get("lesson"), str) else ""
        self.doc_title = ""
        self.short_title = ""
        self.fontpre = ""
        self._colors = self._palette()

    def _palette(self):
        given = self.cfg.get("render", {}).get("colors", {}) if isinstance(self.cfg, dict) else {}
        out = {}
        for key, fallback in DEFAULT_COLORS.items():
            value = given.get(key, fallback)
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                value = fallback
            out[key] = value[1:].upper()
        return out

    def badge(self, b):
        if b["provenance"] == "source":
            return ""
        return r"\textcolor{sfamber}{\sffamily\footnotesize " + MARK + "}"

    def marker(self, dark=False):
        return (r"\textcolor{white}{\sffamily\footnotesize " + MARK + "}" if dark
                else r"\textcolor{sfamber}{\sffamily\footnotesize " + MARK + "}")

    def _needspace(self, lines=4, cap=14):
        return rf"\needspace{{{max(3, min(cap, lines + 1))}\baselineskip}}"

    def _verbatim_command(self, name, text, lang=None):
        text = text.replace("\r\n", "\n")
        fname = name
        (self.tex_dir / fname).write_text(text, encoding="utf-8")
        hl = highlight_text(text, lang) if lang else None
        if hl is None:
            return rf"\VerbatimInput[breaklines=true,breakanywhere=true,fontsize=\small]{{{fname}}}" + "\n"
        hl_name = fname + ".hl"
        (self.tex_dir / hl_name).write_text(hl, encoding="utf-8")
        return (rf"\VerbatimInput[commandchars=\\\{{\}},breaklines=true,breakanywhere=true,fontsize=\small]{{{hl_name}}}"
                + "\n")

    def listing(self, name, text, lang=None):
        """Preserve source in a .txt artifact and emit safe literal Verbatim (highlighted when supported)."""
        return self._verbatim_command(name, text, lang)

    def placeholder(self, b, why):
        warning = f"{b['id']}: diagram degraded to placeholder ({why})"
        self.warnings.append(warning)
        self.log("WARNING: " + warning)
        title = self.labels["placeholder"]
        if b.get("provenance", "source") != "source":
            title += r" \textperiodcentered\ " + self.marker()
        caption = inline(b.get("caption", ""), breakable=True)
        reason = esc_text(why)
        return (r"\begin{sfplaceholderbox}{" + title + "}\n"
                + r"\textbf{" + caption + r"}\par\smallskip" + "\n"
                + r"{\sffamily\footnotesize\color{sfslate}" + reason + "}\n"
                + r"\end{sfplaceholderbox}" + "\n")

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
            marker = (r"{\sffamily\footnotesize " + self.marker() + "}") if b.get("provenance", "source") != "source" else ""
            return (r"\begin{figure}[H]\centering" + "\n"
                    + r"\includegraphics[width=0.92\linewidth,height=0.40\textheight,keepaspectratio]{" + dst.name + "}" + "\n"
                    + r"\caption*{" + inline(b["caption"], breakable=True) + "}" + "\n"
                    + (marker + "\n" if marker else "")
                    + r"\end{figure}" + "\n")
        # tikz: compile in isolation so one bad diagram cannot fail the build
        d = self.tex_dir / ("tikz_" + b["id"]); d.mkdir(exist_ok=True)
        color_defs = "".join(rf"\definecolor{{sf{k}}}{{HTML}}{{{v}}}" for k, v in self._colors.items())
        preamble = (r"\documentclass{article}" + "\n" + self.fontpre + "\n"
                    + r"\usepackage{xcolor}" + color_defs + "\n"
                    + r"\usepackage{tikz}\usetikzlibrary{positioning,arrows.meta,shapes.geometric,calc}" + "\n"
                    + r"\usepackage[active,tightpage]{preview}\PreviewEnvironment{tikzpicture}" + "\n"
                    + r"\setlength\PreviewBorder{4pt}\pagestyle{empty}\begin{document}" + "\n")
        (d / "d.tex").write_text(preamble + b["tikz"] + "\n\\end{document}\n", encoding="utf-8")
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
        marker = (r"{\sffamily\footnotesize " + self.marker() + "}") if b.get("provenance", "source") != "source" else ""
        return (r"\begin{figure}[H]\centering" + "\n"
                + r"\includegraphics[width=0.92\linewidth,height=0.40\textheight,keepaspectratio]{tikz_" + b["id"] + r"/d.pdf}" + "\n"
                + r"\caption*{" + inline(b["caption"], breakable=True) + "}" + "\n"
                + (marker + "\n" if marker else "") + r"\end{figure}" + "\n")

    def _heading_level(self, title):
        plain = plain_title(title)
        if plain and self.doc_title and " ".join(plain.split()) == " ".join(plain_title(self.doc_title).split()):
            return 0
        if re.match(r"^(?:\d+\.\d+\.\d+|[A-Z]\.\d+\.\d+)\.?\s", plain):
            return 3
        if re.match(r"^(?:\d+\.\d+|[A-Z]\.\d+)\.?\s", plain):
            return 2
        return 1

    def _heading(self, title):
        level = self._heading_level(title)
        if level == 0:
            return ""
        self._heading_counter += 1
        label = f"sf-h-{self._heading_counter}"
        formatted = inline(title, breakable=True)
        plain = esc(plain_title(title))
        need = r"\needspace{6\baselineskip}" if level == 1 else r"\needspace{4\baselineskip}"
        if level == 1:
            return (need + "\n" + r"\phantomsection" + "\n"
                    + r"\addcontentsline{toc}{section}{" + formatted + "}" + "\n"
                    + r"\markright{" + plain + "}" + "\n"
                    + r"{\color{sfnavy}\sffamily\bfseries\fontsize{15}{19}\selectfont " + formatted + r"\par}" + "\n"
                    + r"\nopagebreak{\color{sfteal}\noindent\rule{1.25cm}{1.2pt}}\par\nopagebreak\vspace{0.35em}\nopagebreak" + "\n")
        if level == 2:
            return (need + "\n" + r"\phantomsection" + "\n"
                    + r"\addcontentsline{toc}{subsection}{" + formatted + "}" + "\n"
                    + r"\markright{" + plain + "}" + "\n"
                    + r"{\color{sfnavy}\sffamily\bfseries\fontsize{12.5}{16}\selectfont " + formatted + r"\par}" + "\n"
                    + r"\nopagebreak\vspace{0.25em}\nopagebreak" + "\n")
        return (need + "\n" + r"\phantomsection" + "\n"
                + r"\addcontentsline{toc}{subsubsection}{" + formatted + "}" + "\n"
                + r"\markright{" + plain + "}" + "\n"
                + r"{\color{sfteal}\sffamily\bfseries\fontsize{11}{14}\selectfont " + formatted + r"\par}" + "\n"
                + r"\nopagebreak\vspace{0.2em}\nopagebreak" + "\n")

    def _table(self, b):
        header = [str(h) for h in b["header"]]
        rows = [[str(c) for c in r] for r in b["rows"]]
        n = len(header)
        if n == 0:
            return ""
        maxlens = []
        for i in range(n):
            values = [plain_title(header[i])] + [plain_title(r[i]) for r in rows if i < len(r)]
            maxlens.append(max([len(v) for v in values] + [4]))
        weights = [max(8, min(76, l)) for l in maxlens]
        fracs = [w / sum(weights) for w in weights]
        min_frac = 0.12 if n >= 6 else (0.13 if n == 5 else (0.11 if n == 4 else (0.18 if n == 2 else 0.15)))
        fracs = [max(min_frac, min(0.82 if n == 2 else 0.55, f)) for f in fracs]
        scale = sum(fracs)
        fracs = [f / scale for f in fracs]
        # xcolor[table] is used; each p column subtracts its own padding and rule share.
        specs = "|" + "|".join(
            r">{\RaggedRight\arraybackslash}p{\dimexpr " + f"{f:.4f}" + r"\linewidth-8.6pt\relax}"
            for f in fracs) + "|"
        def cell(s, head=False):
            body = inline(s, breakable=True)
            if head:
                return r"\textcolor{white}{\sffamily\bfseries " + body + "}"
            return body
        def header_row():
            return (r"\rowcolor{sfnavy} " + " & ".join(cell(h, True) for h in header) + r" \\ \hline")
        table_font = r"\footnotesize" if n >= 5 else r"\small"
        lines = [self._needspace(5, 10), r"{" + table_font + r"\renewcommand{\arraystretch}{1.25}\setlength{\tabcolsep}{4pt}\arrayrulecolor{sfslate!35}",
                 r"\begin{longtable}{" + specs + "}",
                 r"\hline", header_row(), r"\endfirsthead",
                 r"\hline", header_row(), r"\endhead",
                 r"\hline", r"\endfoot",
                 r"\hline", r"\endlastfoot"]
        for idx, row in enumerate(rows):
            bg = r"\rowcolor{sflight}" if idx % 2 == 1 else r"\rowcolor{white}"
            cells = [inline(row[i], breakable=True) if i < len(row) else "" for i in range(n)]
            lines.append(bg + "{} " + " & ".join(cells) + r" \\ \hline")
        lines.append(r"\end{longtable}}")
        s = "\n".join(lines) + "\n"
        if b["provenance"] != "source":
            s += r"\noindent{\sffamily\footnotesize " + self.marker() + r"}\par\smallskip" + "\n"
        return s

    def block(self, b):
        t, s = b["type"], ""
        title = b.get("title")
        if title:
            level = self._heading_level(title)
            if level != 0 and title != self._last_heading:
                s += self._heading(title)
                self._last_heading = title
        if t in ("theory", "note"):
            body = render_text(b["text"])
            if b["provenance"] != "source":
                label = self.labels["supplement"] if t == "theory" else self.labels["note"]
                title_text = self.labels["supplement"] if t == "theory" else self.labels["note"]
                s += r"\begin{sfconceptbox}{" + esc_text(title_text) + r" \textperiodcentered\ " + self.marker() + "}\n" + body + "\n" + r"\end{sfconceptbox}" + "\n"
            elif t == "note":
                s += r"\begin{sfnotebox}{" + esc_text(self.labels["note"]) + "}\n" + body + "\n" + r"\end{sfnotebox}" + "\n"
            else:
                s += body + "\n\n"
        elif t == "code":
            lang = b.get("lang", "text")
            lang_labels = {"c": "C", "h": "C", "asm": "Assembly", "s": "Assembly", "ld": "Linker script",
                           "text": "Văn bản" if self.lang == "vi" else "Text"}
            lang_label = lang_labels.get(str(lang).lower(), str(lang))
            title_parts = [esc_text(lang_label)]
            if b.get("source_file"):
                title_parts.append(esc_text(str(b["source_file"])))
            if b["provenance"] != "source":
                title_parts.append(self.marker())
            header = (r" \textperiodcentered\ ").join(title_parts)
            lines = len(str(b.get("text", "")).splitlines())
            s += self._needspace(lines, 14) + "\n"
            s += r"\begin{sfcodebox}{" + header + "}\n"
            s += self.listing(f"{b['id']}.txt", b["text"], lang)
            s += r"\end{sfcodebox}" + "\n"
        elif t == "terminal":
            shell = str(b.get("shell", ""))
            need = self._needspace(len(b.get("input", "").splitlines()) + len(b.get("output", "").splitlines()), 14)
            s += need + "\n"
            input_title = self.labels["input"] + " (" + esc_text(shell) + ")"
            if shell.lower() in {"powershell", "pwsh", "cmd", "bat", "batch"}:
                input_title += r" \textperiodcentered\ " + esc_text(self.labels["needs_verification"])
            s += r"\begin{sfinputbox}{" + input_title + "}\n"
            s += self.listing(f"{b['id']}_in.txt", b["input"])
            s += r"\end{sfinputbox}" + "\n"
            generated = b["provenance"] != "source"
            out_title = esc_text(self.labels["output"])
            if generated:
                out_title += r" \textperiodcentered\ " + MARK
            env = "sfgenoutputbox" if generated else "sfoutputbox"
            s += r"\begin{" + env + "}{" + out_title + "}\n"
            if b["output"].strip():
                s += self.listing(f"{b['id']}_out.txt", b["output"])
            else:
                s += r"{\sffamily\small\color{sfslate}" + esc_text(self.labels["no_output"]) + "}\n"
            s += r"\end{" + env + "}" + "\n"
        elif t == "table":
            s += self._table(b)
        elif t == "diagram":
            s += self.diagram(b)
        self.manifest.append({"id": b["id"], "type": t, "provenance": b["provenance"], "badged": MARK in s})
        return s + "\n"

    def build(self, title):
        self.doc_title = title
        self.short_title = title
        f = self.cfg["fonts"]
        def font(prefs):
            for fam in prefs:
                r = fonts.static(fam)
                if r: self.log(f"font: {fam} (static)"); return r
            raise RuntimeError(f"no static font among {prefs}")
        tname, topt = font([f["text"], f["fallback_text"]])
        mname, mopt = font([f["mono"], f["fallback_mono"]])
        sname, sopt = font([f.get("sans", f["text"]), f["text"], f["fallback_text"]])
        symname, symopt = font(["DejaVu Sans", f["fallback_text"]])
        self.fontpre = (rf"\usepackage{{fontspec}}\setmainfont{{{tname}}}{topt}\setmonofont{{{mname}}}{mopt}").replace("\n", "")
        sanspre = rf"\setsansfont{{{sname}}}{sopt}" + "\n" + rf"\newfontfamily\symfont{{{symname}}}{symopt}"
        body_parts = [self._doc_entry(title)]
        for index, original in enumerate(self.blocks):
            b = dict(original, id=f"block{index:04d}")
            body_parts.append(self.block(b))
            self.manifest[-1]["id"] = original["id"]
        body = "".join(body_parts)
        if any(m["provenance"] != "source" and not m["badged"] for m in self.manifest):
            raise ValueError("missing provenance marker")
        lang = "vietnamese" if self.lang == "vi" else "english"
        plain = esc(plain_title(title))
        labels = self.labels
        colors = "".join(rf"\definecolor{{sf{k}}}{{HTML}}{{{v}}}" for k, v in self._colors.items())
        source_line = ""
        if self.source_file:
            source_line = (r"{\sffamily\small\color{sfslate}" + esc_text(labels["source_file"]) + r":\quad"
                           + r"{\ttfamily\color{sfnavy}" + esc_breakable(self.source_file) + r"}}\par")
        pre = r"""\documentclass[11pt,a4paper,oneside]{report}
\usepackage[margin=2.1cm,top=2.4cm,bottom=2.2cm,headheight=24pt,headsep=0.45cm,footskip=0.95cm]{geometry}
\usepackage{fontspec}\usepackage{polyglossia}\setmainlanguage{@@LANG@@}
\setmainfont{@@TNAME@@}@@TOPT@@
\setmonofont{@@MNAME@@}@@MOPT@@
@@SANS@@
\usepackage[table]{xcolor}\usepackage{graphicx}\usepackage{longtable}\usepackage{array}\usepackage{ragged2e}
\usepackage{fvextra}\usepackage{tcolorbox}\tcbuselibrary{breakable}
\usepackage{tikz}\usepackage{float}\usepackage{caption}\usepackage{needspace}\usepackage{titletoc}\usepackage{titlesec}
\usepackage{hyperref}\usepackage{xurl}
@@COLORS@@
\definecolor{sftext}{HTML}{1F2937}
\newcommand{\SFtok}[2]{\textcolor{#1}{#2}}
\hypersetup{colorlinks=true,linkcolor=sfnavy,urlcolor=sfblue,citecolor=sfblue,
  bookmarksdepth=3,bookmarksopen=true,pdftitle={@@PDFTITLE@@},pdfcreator={StudyForge}}
\renewcommand{\contentsname}{@@CONTENTS@@}
\renewcommand{\baselinestretch}{1.06}
\setlength{\parindent}{0pt}\setlength{\parskip}{0.52em}\tolerance=2000\setlength{\emergencystretch}{3em}
\clubpenalty=1000\widowpenalty=1000\displaywidowpenalty=1000\raggedbottom
\captionsetup{font={small},textfont={color=sfslate},justification=centering,skip=5pt,labelformat=empty}
\fvset{fontsize=\small,breaklines=true,breakanywhere=true,numbers=none}
\newtcolorbox{sfcodebox}[1]{breakable,colback=sflight!35,colframe=sfslate!30,coltitle=sfnavy,
  colbacktitle=sflight,fonttitle=\sffamily\small\bfseries,title={#1},
  title after break={#1\ \textcolor{sfslate}{\normalfont\small (@@CONTINUED@@)}},
  boxrule=0.55pt,arc=2pt,left=5pt,right=5pt,top=3pt,bottom=3pt,fontupper=\small}
\newtcolorbox{sfinputbox}[1]{breakable,colback=sflight!25,colframe=sfblue!38,coltitle=white,
  colbacktitle=sfnavy,fonttitle=\sffamily\small\bfseries,title={#1},
  title after break={#1\ \textcolor{sflight}{\normalfont\small (@@CONTINUED@@)}},
  boxrule=0.55pt,arc=2pt,left=5pt,right=5pt,top=3pt,bottom=3pt,fontupper=\small}
\newtcolorbox{sfoutputbox}[1]{breakable,colback=white,colframe=sfteal!42,coltitle=white,
  colbacktitle=sfteal,fonttitle=\sffamily\small\bfseries,title={#1},
  title after break={#1\ \textcolor{white}{\normalfont\small (@@CONTINUED@@)}},
  boxrule=0.55pt,arc=2pt,left=5pt,right=5pt,top=3pt,bottom=3pt,fontupper=\small}
\newtcolorbox{sfgenoutputbox}[1]{breakable,colback=sfamber!5,colframe=sfamber!65,coltitle=white,
  colbacktitle=sfamber!82!black,fonttitle=\sffamily\small\bfseries,title={#1},
  title after break={#1\ \textcolor{white}{\normalfont\small (@@CONTINUED@@)}},
  boxrule=0.7pt,arc=2pt,left=5pt,right=5pt,top=3pt,bottom=3pt,fontupper=\small}
\newtcolorbox{sfnotebox}[1]{breakable,colback=sfteal!4,colframe=sfteal!38,coltitle=white,
  colbacktitle=sfteal,fonttitle=\sffamily\small\bfseries,title={#1},
  title after break={#1\ \textcolor{white}{\normalfont\small (@@CONTINUED@@)}},
  boxrule=0.55pt,arc=2pt,left=7pt,right=7pt,top=4pt,bottom=4pt,fontupper=\small}
\newtcolorbox{sfconceptbox}[1]{breakable,colback=sfamber!5,colframe=sfamber!55,coltitle=white,
  colbacktitle=sfamber!82!black,fonttitle=\sffamily\small\bfseries,title={#1},
  title after break={#1\ \textcolor{white}{\normalfont\small (@@CONTINUED@@)}},
  boxrule=0.65pt,arc=2pt,left=7pt,right=7pt,top=4pt,bottom=4pt,fontupper=\small}
\newtcolorbox{sfplaceholderbox}[1]{breakable,colback=sflight!55,colframe=sfslate!38,coltitle=sfnavy,
  colbacktitle=sflight,fonttitle=\sffamily\small\bfseries,title={#1},
  boxrule=0.55pt,arc=2pt,left=7pt,right=7pt,top=5pt,bottom=5pt,fontupper=\small}
\usepackage{fancyhdr}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.35pt}
\renewcommand{\headrule}{\hbox to\headwidth{\color{sfslate!45}\leaders\hrule height \headrulewidth\hfill}}
\fancyhead[L]{\sffamily\footnotesize\color{sfslate}\sfdocshort}
\fancyhead[R]{\sffamily\footnotesize\color{sfslate}\rightmark}
\fancyfoot[C]{\sffamily\small\bfseries\color{sfnavy}\thepage}
\fancypagestyle{plain}{\fancyhf{}\fancyfoot[C]{\sffamily\small\bfseries\color{sfnavy}\thepage}\renewcommand{\headrulewidth}{0pt}}
\setcounter{tocdepth}{3}
\titleformat{\chapter}[display]{\sffamily\bfseries\color{sfnavy}}{}{0pt}{\fontsize{22}{28}\selectfont}
\titlespacing*{\chapter}{0pt}{0pt}{18pt}
\titlecontents{chapter}[0pt]{\vspace{3pt}\sffamily\bfseries\color{sfnavy}}{}{}{\hfill\color{sfslate}\thecontentspage}[\vspace{1pt}]
\titlecontents{section}[1.2em]{\sffamily\color{sfnavy}}{}{}{\titlerule*[0.55pc]{.}\color{sfslate}\thecontentspage}
\titlecontents{subsection}[2.6em]{\small\sffamily\color{sfslate}}{}{}{\titlerule*[0.5pc]{.}\thecontentspage}
\titlecontents{subsubsection}[4.0em]{\small\sffamily\color{sfslate!85}}{}{}{\titlerule*[0.45pc]{.}\thecontentspage}
\newcommand{\sfdocshort}{@@SHORT@@}
\renewcommand{\chaptermark}[1]{}
\begin{document}
\pagenumbering{gobble}
\begin{titlepage}
\thispagestyle{empty}
\begin{tikzpicture}[remember picture,overlay]
\fill[sfnavy] (current page.north west) rectangle ([yshift=-3.0cm]current page.north east);
\fill[sfblue] ([yshift=-3.0cm]current page.north west) rectangle ([yshift=-3.14cm]current page.north east);
\fill[sfteal] ([xshift=2.1cm,yshift=-4.0cm]current page.north west) circle (0.42cm);
\draw[sfslate!35,line width=0.7pt] ([xshift=1.7cm,yshift=-4.0cm]current page.north west) -- ([xshift=15.5cm,yshift=-4.0cm]current page.north west);
\end{tikzpicture}
\vspace*{1.2cm}
\begin{minipage}[t][0.78\textheight][t]{0.84\textwidth}
\vspace{3.8cm}
{\sffamily\bfseries\fontsize{9}{12}\selectfont\color{sfslate}\MakeUppercase{@@DOCTYPE@@}}\par
\vspace{0.55cm}
{\sffamily\bfseries\fontsize{25}{32}\selectfont\color{sfnavy}@@TITLE@@\par}
\vspace{0.7cm}
{\color{sfteal}\rule{1.5cm}{1.4pt}}\par
\vspace{1.2cm}
@@SOURCE@@
\vfill
{\sffamily\small\color{sfslate}StudyForge}\par
\end{minipage}
\end{titlepage}
\pagenumbering{roman}
\tableofcontents
\clearpage
\pagenumbering{arabic}
\pagestyle{fancy}
\thispagestyle{fancy}
\color{sftext}
"""
        replacements = {
            "@@LANG@@": lang, "@@TNAME@@": tname, "@@TOPT@@": topt, "@@MNAME@@": mname, "@@MOPT@@": mopt,
            "@@SANS@@": sanspre, "@@COLORS@@": colors, "@@PDFTITLE@@": plain, "@@CONTENTS@@": esc_text(labels["contents"]),
            "@@CONTINUED@@": esc_text(labels["continued"]), "@@SHORT@@": esc(plain_title(title)),
            "@@DOCTYPE@@": esc_text(labels["doc_type"]), "@@TITLE@@": inline(title, breakable=True),
            "@@SOURCE@@": source_line,
        }
        for key, value in replacements.items():
            pre = pre.replace(key, value)
        # avoid accidental double backslash in figure marker: replaced deliberately below
        pre = pre.replace(r"\normalfont\smallshape", r"\normalfont\small")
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

    def _doc_entry(self, title):
        plain = esc(plain_title(title))
        formatted = inline(title, breakable=True)
        return ("\\phantomsection\n"
                + "\\addcontentsline{toc}{chapter}{" + formatted + "}\n"
                + "\\markright{}\n")
