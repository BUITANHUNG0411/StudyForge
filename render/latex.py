"""blocks.json -> LaTeX -> PDF. Reads blocks only. Emits a manifest of rendered block ids + badge flags."""
import json, re, shutil, subprocess
from pathlib import Path
from pipeline import fonts, inputs, schema
from render.process import run

DEFAULT_COLORS = {
    "paper": "#FFFFFF", "heading": "#1E293B", "text": "#1E293B", "muted": "#64748B",
    "blue": "#2563EB", "teal": "#0F766E", "amber": "#92400E", "amber_light": "#FBBF24",
    "red": "#DC2626", "border": "#CBD5E1", "code_bg": "#E8EEF6", "code_header": "#D5DFEC",
    "terminal_bg": "#17212E", "terminal_header": "#253244", "terminal_cmd": "#F1F5F9",
    "terminal_out": "#CBD5E1", "concept_bg": "#E7F2F0", "table_border": "#94A3B8",
    "light": "#F1F5F9",
}

LABELS = {
    "vi": {
        "doc_type": "Tài liệu học tập kỹ thuật",
        "contents": "Mục lục",
        "source_file": "Tệp nguồn",
        "input": "Lệnh",
        "output": "Đầu ra",
        "no_output": "(không có đầu ra)",
        "unknown_output": "Chạy lệnh để xem đầu ra",
        "continued": "tiếp theo",
        "needs_verification": "Cần kiểm chứng",
        "note": "Ghi chú",
        "supplement": "Giải thích bổ sung",
        "summary": "Tóm tắt nhanh",
        "references": "Tài liệu tra cứu",
        "placeholder": "Sơ đồ thay thế",
        "image_unavailable": "hình ảnh không khả dụng; chỉ để tham khảo",
        "language": "Ngôn ngữ",
        "terminal": "Terminal",
        "marker": "Do AI tạo, chưa kiểm chứng",
        "illustrative": "Ví dụ minh họa, chưa chạy",
    },
    "en": {
        "doc_type": "Technical Study Document",
        "contents": "Contents",
        "source_file": "Source file",
        "input": "Input",
        "output": "Output",
        "no_output": "(no output)",
        "unknown_output": "Run the command to see its output",
        "continued": "continued",
        "needs_verification": "Needs verification",
        "note": "Note",
        "supplement": "Supplementary explanation",
        "summary": "Quick summary",
        "references": "References",
        "placeholder": "Diagram placeholder",
        "image_unavailable": "image not available; reference only",
        "language": "Language",
        "terminal": "Terminal",
        "marker": "AI-generated, unverified",
        "illustrative": "Illustrative, not executed",
    },
}


def _latex_error_count(text):
    return sum(1 for line in str(text).splitlines() if line.lstrip().startswith("!"))


def _pdf_page_count(text):
    matches = re.findall(r"Output written on .*? \((\d+) pages?", str(text))
    return int(matches[-1]) if matches else 0


def esc(s):
    m = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
         "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c == "-":
            j = i
            while j < n and s[j] == "-":
                j += 1
            # Break TeX's -- / --- ligature so identifiers such as --gc-sections survive.
            out.append("{-}" * (j - i) if j - i >= 2 else "-")
            i = j
            continue
        if c in "'`":
            j = i
            while j < n and s[j] == c:
                j += 1
            out.append("{}".join(c for _ in range(j - i)) if j - i >= 2 else m.get(c, c))
            i = j
            continue
        if c in "!?" and i + 1 < n and s[i + 1] == "`":
            out.append(c + "{}")
            i += 1
            continue
        out.append(m.get(c, c))
        i += 1
    return "".join(out)


_TEXT_SYMBOLS = {"→": r"{\symfont →}", "←": r"{\symfont ←}"}
_SAFE_URL = re.compile(r"^https?://[A-Za-z0-9._~:/?=&%+-]+$")


def esc_text(s):
    out, buf = [], []
    for c in s:
        if c in _TEXT_SYMBOLS:
            if buf:
                out.append(esc("".join(buf))); buf = []
            out.append(_TEXT_SYMBOLS[c])
        else:
            buf.append(c)
    if buf:
        out.append(esc("".join(buf)))
    return "".join(out)


def _break_positions(s):
    """Allowed narrow-table break positions (after _ / .), never between
    underscores and never before a file extension."""
    positions = []
    for idx, c in enumerate(s):
        if idx + 1 >= len(s) or s[idx + 1].isspace():
            continue
        if c == "/":
            positions.append(idx)
        elif c == "_":
            if s[idx + 1] != "_":
                positions.append(idx)
        elif c == ".":
            end = idx + 1
            while end < len(s) and not s[end].isspace():
                end += 1
            rest = s[idx + 1:end]
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,4}[.,;:)\]}\"']*", rest):
                positions.append(idx)
    return positions


def esc_breakable(s):
    """Escape text for narrow table cells and allow breaks only at _ . / boundaries
    (never mid-token, between underscores, or before a file extension)."""
    out, start = [], 0
    for idx in _break_positions(s):
        out.append(esc_text(s[start:idx + 1]))
        out.append(r"\allowbreak{}")
        start = idx + 1
    if start < len(s):
        out.append(esc_text(s[start:]))
    return "".join(out)


def _strip_markdown(s):
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*\s][^*]*)\*", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return s


def plain_title(s):
    return _strip_markdown(s).strip()


def _heading_key(s):
    return " ".join(plain_title(str(s)).split())


def _url_latex(url):
    url = url.rstrip(".,;:)")
    if _SAFE_URL.fullmatch(url):
        return r"\url{" + url.replace("%", r"\%") + "}", ""
    return esc_text(url), ""


def inline(s, breakable=False, show_urls=False):
    out = []
    pattern = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*|\[[^\]]+\]\([^)]+\)|https?://[^\s<>()]+)")
    pos = 0
    for m in pattern.finditer(s):
        if m.start() > pos:
            out.append(esc_breakable(s[pos:m.start()]) if breakable else esc_text(s[pos:m.start()]))
        part = m.group(0)
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append(r"\texttt{" + (esc_breakable(part[1:-1]) if breakable else esc_text(part[1:-1])) + "}")
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append(r"\textbf{" + inline(part[2:-2], breakable=breakable, show_urls=show_urls) + "}")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(r"\emph{" + inline(part[1:-1], breakable=breakable, show_urls=show_urls) + "}")
        elif part.startswith("[") and "](" in part and part.endswith(")"):
            label, url = part[1:-1].split("](", 1)
            url = url.strip().rstrip(".,;:)")
            if _SAFE_URL.fullmatch(url):
                link = r"\href{" + url.replace("%", r"\%") + "}{" + inline(label, breakable=breakable) + "}"
                if show_urls:
                    link += r"\par{\ttfamily\footnotesize\url{" + url.replace("%", r"\%") + "}}"
                out.append(link)
            else:
                out.append(inline(label, breakable=breakable, show_urls=show_urls))
        else:
            url = part.rstrip(".,;:)")
            tail = part[len(url):]
            good, _ = _url_latex(url)
            out.append(good + esc_text(tail))
        pos = m.end()
    if pos < len(s):
        out.append(esc_breakable(s[pos:]) if breakable else esc_text(s[pos:]))
    return "".join(out)


_BULLET_ITEM = re.compile(r"^\s*[-*•]\s+(.+)$")
_NUMBER_ITEM = re.compile(r"^\s*(\d+)[.)]\s+(.+)$")
_INLINE_LIST_MARKER = re.compile(r"(?<!\S)(\d+[.)]|•)\s+")


def _parse_list_line(line):
    bullet = _BULLET_ITEM.match(line)
    if bullet:
        return "itemize", None, bullet.group(1).strip()
    numbered = _NUMBER_ITEM.match(line)
    if numbered:
        return "enumerate", int(numbered.group(1)), numbered.group(2).strip()
    return None


def _inline_list_sequence(text):
    matches = list(_INLINE_LIST_MARKER.finditer(text))
    if len(matches) < 2:
        return None
    kinds, numbers = set(), []
    for match in matches:
        token = match.group(1)
        if token == "•":
            kinds.add("itemize")
        else:
            kinds.add("enumerate")
            numbers.append(int(token[:-1]))
    if len(kinds) != 1:
        return None
    if numbers and numbers != list(range(numbers[0], numbers[0] + len(numbers))):
        return None
    items = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        item = text[match.end():end].strip()
        if not item:
            return None
        items.append(item)
    prefix = text[:matches[0].start()].strip()
    kind = next(iter(kinds))
    start = numbers[0] if numbers else None
    tail = ""
    if kind == "itemize":
        m = re.search(r"(?<=[.!?])\s+(?=[^\W\d_])", items[-1])
        if m:
            tail = items[-1][m.end():].strip()
            items[-1] = items[-1][:m.start()].strip()
            if not items[-1]:
                return None
    return kind, start, items, prefix, tail


def _render_list(kind, start, items, breakable=False):
    lines = [r"\begin{" + kind + "}",
             r"\setlength{\itemsep}{0.15em}\setlength{\parskip}{0pt}\setlength{\topsep}{0.25em}"]
    if kind == "enumerate" and start and start != 1:
        lines.append(r"\setcounter{enumi}{" + str(start - 1) + "}")
    for item in items:
        content = inline(item, breakable=breakable, show_urls=True)
        if re.search(r"`[^`]+`", item):
            content = r"{\RaggedRight " + content + r"\par}"
        lines.append(r"\item " + content)
    lines.append(r"\end{" + kind + "}")
    return "\n".join(lines)


def render_text(text, breakable=False):
    """Render model Markdown text as paragraphs and real itemize/enumerate lists,
    recovering line lists and collapsed '• ...' / '1) ...' sequences."""
    lines = str(text).replace("\r\n", "\n").splitlines()
    blocks = []
    i, n = 0, len(lines)
    while i < n:
        if not lines[i].strip():
            i += 1
            continue
        inline_seq = _inline_list_sequence(lines[i].strip())
        if inline_seq:
            kind, start, items, prefix, tail = inline_seq
            if prefix:
                blocks.append(("paragraph", prefix))
            blocks.append(("list", kind, start, items))
            if tail:
                blocks.append(("paragraph", tail))
            i += 1
            continue
        parsed = _parse_list_line(lines[i])
        if parsed:
            kind, start, item = parsed
            items = [item]
            i += 1
            while i < n:
                if not lines[i].strip():
                    j = i
                    while j < n and not lines[j].strip():
                        j += 1
                    nxt = _parse_list_line(lines[j]) if j < n else None
                    if nxt and nxt[0] == kind:
                        i = j
                        continue
                    break
                nxt = _parse_list_line(lines[i])
                if nxt and nxt[0] == kind:
                    if start is None and nxt[1] is not None:
                        start = nxt[1]
                    items.append(nxt[2])
                    i += 1
                elif lines[i].startswith((" ", "\t")) and not nxt:
                    items[-1] += " " + lines[i].strip()
                    i += 1
                else:
                    break
            blocks.append(("list", kind, start, items))
            continue
        para = []
        while i < n and lines[i].strip():
            if _parse_list_line(lines[i]) and para:
                break
            para.append(lines[i].strip())
            i += 1
        joined = " ".join(para).strip()
        if not joined:
            continue
        inline_seq = _inline_list_sequence(joined)
        if inline_seq:
            kind, start, items, prefix, tail = inline_seq
            if prefix:
                blocks.append(("paragraph", prefix))
            blocks.append(("list", kind, start, items))
            if tail:
                blocks.append(("paragraph", tail))
        else:
            blocks.append(("paragraph", joined))
    rendered = []
    for block in blocks:
        if block[0] == "paragraph":
            rendered.append(inline(block[1], breakable=breakable, show_urls=True))
        else:
            _, kind, start, items = block
            rendered.append(_render_list(kind, start, items, breakable=breakable))
    return "\n\n".join(rendered)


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
                    out.append(_hl_segment("muted", line[i:]))
                    i = n
                else:
                    out.append(_hl_segment("muted", line[i:j + 2]))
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
                out.append(_hl_segment("muted", "/*"))
                continue
            if ((ch == "/" and i + 1 < n and line[i + 1] == "/") or (asm and ch == "@")) and (c_like or asm or ld):
                j = n if not (asm and ch == "@") else n
                out.append(_hl_segment("muted", line[i:j]))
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
                out.append(_hl_segment("muted", line[i:]))
                i = n
                continue
            if ch == "#" and c_family and not asm:
                j = i + 1
                while j < n and not line[j].isspace():
                    j += 1
                out.append(_hl_segment("blue", line[i:j]))
                i = j
                first_word = False
                continue
            if ch == "." and (asm or ld) and i + 1 < n and (line[i + 1].isalnum() or line[i + 1] == "_"):
                j = i + 1
                while j < n and (line[j].isalnum() or line[j] in "_."):
                    j += 1
                out.append(_hl_segment("blue", line[i:j]))
                i = j
                first_word = False
                continue
            m = re.match(r"0[xX][0-9A-Fa-f]+[uUlL]*|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?[uUlLfF]*", line[i:])
            if m:
                out.append(_hl_segment("teal", m.group(0)))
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
                    if word.startswith("."): kind = "blue"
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
                out.append(_hl_segment("blue", line[i:j]))
                i = j
                continue
            out.append(esc(ch))
            i += 1
        if in_block_comment:
            pass
        result.append("".join(out))
    return "\n".join(result) + "\n"


class Renderer:
    def __init__(self, blocks, lesson_dir, out_dir, cfg, lang, log=print, source_outline=None):
        self.blocks, self.lesson_dir, self.out, self.cfg, self.lang, self.log = blocks, Path(lesson_dir), Path(out_dir), cfg, lang, log
        self.tex_dir = self.out / "tex"; self.tex_dir.mkdir(parents=True, exist_ok=True)
        self.manifest, self.warnings = [], []
        self._diagram_cache = {}
        self.page_count = 0
        self.latex_errors = 0
        self.labels = LABELS.get(lang, LABELS["en"])
        self.mark = self.labels["marker"]
        self._heading_counter = 0
        self._last_heading = None
        self._current_level = 0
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
        self._source_levels = {}
        self._source_outline, self._plan_before, self._matched_blocks, self._source_keys = self._build_outline_plan(
            blocks, source_outline)

    def _palette(self):
        given = self.cfg.get("render", {}).get("colors", {}) if isinstance(self.cfg, dict) else {}
        out = {}
        for key, fallback in DEFAULT_COLORS.items():
            value = given.get(key, fallback)
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                value = fallback
            out[key] = value[1:].upper()
        return out

    def _build_outline_plan(self, blocks, source_outline):
        """Reconcile blocks with the canonical Markdown outline. Existing blocks may
        lack level/heading metadata; duplicate titles are matched by occurrence in
        source order. Missing parent headings are inserted before the next matched
        section, and all headings emit body/TOC/bookmark from the same plan."""
        headings, stack = [], []
        for pos, item in enumerate(source_outline or []):
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            level = item.get("level")
            if not title or not isinstance(level, int) or isinstance(level, bool) or not 1 <= level <= 6:
                continue
            parent = item.get("parent")
            if not isinstance(parent, int) or isinstance(parent, bool) or parent >= pos:
                parent = stack[-1] if stack else None
            while stack and headings[stack[-1]]["level"] >= level:
                stack.pop()
            node = {"index": pos, "key": f"h{pos}", "title": title, "level": level, "parent": parent}
            headings.append(node)
            stack.append(len(headings) - 1)
        keys = [_heading_key(h["title"]) for h in headings]
        for h, key in zip(headings, keys):
            self._source_levels.setdefault(key, h["level"])
        matched, block_heading, cursor = {}, {}, 0
        for bi, block in enumerate(blocks):
            if not isinstance(block, dict):
                continue
            title = block.get("title")
            if not isinstance(title, str) or not title.strip():
                continue
            key = _heading_key(title)
            j = cursor
            while j < len(headings) and keys[j] != key:
                j += 1
            if j < len(headings):
                matched[j] = bi
                block_heading[bi] = headings[j]
                cursor = j + 1
        plan = {}
        if matched:
            for j, h in enumerate(headings):
                if j in matched:
                    plan.setdefault(matched[j], []).append((j, h))
            for j, h in enumerate(headings):
                if j in matched:
                    continue
                target = next((matched[k] for k in sorted(matched) if k > j), len(blocks))
                plan.setdefault(target, []).append((j, h))
            for target in plan:
                plan[target].sort(key=lambda pair: pair[0])
        return headings, {k: [h for _, h in v] for k, v in plan.items()}, block_heading, set(keys)

    def badge(self, b):
        if b["provenance"] == "source":
            return ""
        return self.marker()

    def marker(self, dark=False):
        color = "sfamberlight" if dark else "sfamber"
        return r"\textcolor{" + color + r"}{\sffamily\footnotesize " + esc_text(self.mark) + "}"

    def _colored_verbatim(self, text, color):
        """Prefix every line with the foreground colour so a page break inside a
        breakable box cannot reset continuation text to the dark body colour."""
        if not text:
            return ""
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        def escape_line(line):
            return "".join({"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}"}.get(c, c) for c in line)
        out = [r"\color{" + color + "}" + escape_line(line) for line in lines]
        return "\n".join(out) + ("\n" if text.endswith("\n") else "")

    def _verbatim_command(self, name, text, lang=None, color=None):
        text = text.replace("\r\n", "\n")
        fname = name
        (self.tex_dir / fname).write_text(text, encoding="utf-8")
        hl = highlight_text(text, lang) if lang else None
        formatcom = (rf"formatcom=\color{{{color}}}," if color else "")
        if hl is None:
            if color and text:
                col_name = fname + ".col"
                (self.tex_dir / col_name).write_text(self._colored_verbatim(text, color), encoding="utf-8")
                return (rf"\VerbatimInput[commandchars=\\\{{\}},breaklines=true,breakanywhere=true,fontsize=\small]{{{col_name}}}"
                        + "\n")
            return rf"\VerbatimInput[{formatcom}breaklines=true,breakanywhere=true,fontsize=\small]{{{fname}}}" + "\n"
        hl_name = fname + ".hl"
        (self.tex_dir / hl_name).write_text(hl, encoding="utf-8")
        return (rf"\VerbatimInput[{formatcom}commandchars=\\\{{\}},breaklines=true,breakanywhere=true,fontsize=\small]{{{hl_name}}}"
                + "\n")

    def listing(self, name, text, lang=None, color=None):
        """Preserve source in a .txt artifact and emit safe literal Verbatim (highlighted when supported)."""
        return self._verbatim_command(name, text, lang, color)

    def placeholder(self, b, why):
        warning = f"{b['id']}: diagram degraded to placeholder ({why})"
        self.warnings.append(warning)
        self.log("WARNING: " + warning)
        title = esc_text(self.labels["placeholder"])
        if b.get("provenance", "source") != "source":
            title += r" \textperiodcentered\ " + self.marker()
        caption = inline(b.get("caption", ""))
        reason = esc_text(why)
        return (r"\begin{sfplaceholderbox}{" + title + "}\n"
                + r"\textbf{" + caption + r"}\par\smallskip" + "\n"
                + r"{\sffamily\footnotesize\color{sfmuted}" + reason + "}\n"
                + r"\end{sfplaceholderbox}" + "\n")

    _DIAGRAM_COLORS = {"#F6F9FC": "code_bg", "#7F93A8": "muted", "#426B94": "blue", "#1F2933": "heading"}

    def prepare_diagrams(self):
        """Convert/compile every diagram once before the LaTeX pass and report
        how many embedded/TikZ/degraded diagrams resulted."""
        counts = {"embedded": 0, "tikz": 0, "degraded": 0}
        for block in self.blocks:
            if not isinstance(block, dict) or block.get("type") != "diagram":
                continue
            before = len(self.warnings)
            snippet = self.diagram(block)
            self._diagram_cache[block["id"]] = snippet
            if len(self.warnings) > before:
                counts["degraded"] += 1
            elif block.get("kind") == "embedded":
                counts["embedded"] += 1
            elif block.get("kind") == "tikz":
                counts["tikz"] += 1
            else:
                counts["degraded"] += 1
        return counts

    def _recolor_svg(self, text):
        """Normalize generic SVG palette roles to the semantic V4 tokens in the
        render-time copy only; the lesson asset itself is never edited."""
        mapping = {src.lstrip("#").upper(): self._colors[token] for src, token in self._DIAGRAM_COLORS.items()}
        def repl(match):
            value = mapping.get(match.group(2).upper())
            return f'{match.group(1)}="#{value}"' if value else match.group(0)
        return re.sub(r'\b(fill|stroke)="#([0-9A-Fa-f]{6})"', repl, text)

    def diagram(self, b):
        k = b["kind"]
        if k == "reference":
            return self.placeholder(b, self.labels["image_unavailable"])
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
                src.write_text(self._recolor_svg(src.read_text(encoding="utf-8")), encoding="utf-8")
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
            marker = (self.marker()) if b.get("provenance", "source") != "source" else ""
            return (r"\begin{figure}[H]\centering" + "\n"
                    + r"\fcolorbox{sfborder}{sfpaper}{\includegraphics[width=0.95\linewidth,height=0.46\textheight,keepaspectratio]{" + dst.name + "}}" + "\n"
                    + r"\caption*{\textcolor{sfheading}{" + inline(b["caption"]) + "}}" + "\n"
                    + (marker + r"\par" + "\n" if marker else "")
                    + r"\end{figure}" + "\n")
        # tikz: compile in isolation so one bad diagram cannot fail the build
        d = self.tex_dir / ("tikz_" + b["id"]); d.mkdir(exist_ok=True)
        color_defs = "".join(rf"\definecolor{{sf{k.replace('_', '')}}}{{HTML}}{{{v}}}" for k, v in self._colors.items())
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
        marker = (self.marker()) if b.get("provenance", "source") != "source" else ""
        return (r"\begin{figure}[H]\centering" + "\n"
                + r"\includegraphics[width=0.95\linewidth,height=0.46\textheight,keepaspectratio]{tikz_" + b["id"] + r"/d.pdf}" + "\n"
                + r"\caption*{\textcolor{sfheading}{" + inline(b["caption"]) + "}}" + "\n"
                + (marker + r"\par" + "\n" if marker else "") + r"\end{figure}" + "\n")

    _TOC_BY_LEVEL = {1: "chapter", 2: "section", 3: "subsection", 4: "subsubsection", 5: "paragraph", 6: "subparagraph"}

    def _heading_level(self, title, block=None):
        plain = plain_title(title)
        if plain and self.doc_title and " ".join(plain.split()) == " ".join(plain_title(self.doc_title).split()):
            return 0
        level = None
        if isinstance(block, dict):
            candidate = block.get("level")
            if isinstance(candidate, int) and not isinstance(candidate, bool) and 1 <= candidate <= 6:
                level = candidate
        if level is None:
            level = self._source_levels.get(_heading_key(plain))
        if level is not None:
            return level
        if re.match(r"^(?:\d+\.\d+\.\d+|[A-Z]\.\d+\.\d+)\.?\s", plain):
            return 4
        if re.match(r"^(?:\d+\.\d+|[A-Z]\.\d+)\.?\s", plain):
            return 3
        return 2

    def _emit_heading(self, title, source_level, need_lines=4):
        plain = plain_title(title)
        if plain and self.doc_title and _heading_key(plain) == _heading_key(self.doc_title):
            return ""
        source_level = max(1, min(6, int(source_level)))
        self._heading_counter += 1
        self._current_level = source_level
        formatted = inline(title)
        plain_esc = esc(plain)
        toc = self._TOC_BY_LEVEL[source_level]
        need = max(2, min(18, int(need_lines)))
        if source_level <= 2:
            need = max(need, 12)
        header_plain = plain if len(plain) <= 56 else plain[:53].rstrip() + "..."
        mark = (r"\markright{" + esc(header_plain) + "}" + "\n") if source_level <= 2 else ""
        pre = (r"\par\Needspace{" + str(need) + r"\baselineskip}\vspace{"
               + {1: "1.1", 2: "1.0", 3: "0.9", 4: "0.8"}.get(source_level, "0.7") + "em}\n"
               + r"\phantomsection" + "\n"
               + r"\addcontentsline{toc}{" + toc + "}{" + formatted + "}\n" + mark)
        if source_level == 1:
            body = (r"{\color{sfheading}\sffamily\bfseries\fontsize{16}{20}\selectfont " + formatted + r"\par}" + "\n"
                    + r"\nopagebreak\noindent{\color{sfblue}\rule{1.15cm}{1.2pt}}\par\nopagebreak\vspace{0.48em}\nopagebreak" + "\n")
        elif source_level == 2:
            body = (r"{\color{sfheading}\sffamily\bfseries\fontsize{14}{18}\selectfont " + formatted + r"\par}" + "\n"
                    + r"\nopagebreak\vspace{0.4em}\nopagebreak" + "\n")
        elif source_level == 3:
            body = (r"{\color{sfheading}\sffamily\bfseries\fontsize{12.5}{16}\selectfont " + formatted + r"\par}" + "\n"
                    + r"\nopagebreak\vspace{0.34em}\nopagebreak" + "\n")
        elif source_level == 4:
            body = (r"{\color{sfheading}\sffamily\bfseries\fontsize{11.4}{14}\selectfont " + formatted + r"\par}" + "\n"
                    + r"\nopagebreak\vspace{0.28em}\nopagebreak" + "\n")
        else:
            body = (r"{\color{sfheading}\sffamily\bfseries\fontsize{10.8}{14}\selectfont " + formatted + r"\par}" + "\n"
                    + r"\nopagebreak\vspace{0.22em}\nopagebreak" + "\n")
        return pre + body

    def _heading(self, title, block=None):
        level = self._heading_level(title, block)
        if level == 0:
            return ""
        return self._emit_heading(title, level, 4)

    def _canonical_heading(self, h, need_lines=4):
        return self._emit_heading(h["title"], h["level"], need_lines)

    def _table(self, b):
        header = [str(h) for h in b["header"]]
        rows = [[str(c) for c in r] for r in b["rows"]]
        n = len(header)
        if n == 0:
            return ""
        maxlens, maxsegs = [], []
        for i in range(n):
            values = [plain_title(header[i])] + [plain_title(r[i]) for r in rows if i < len(r)]
            maxlens.append(max([len(v) for v in values] + [4]))
            longest = 1
            for value in values:
                for token in re.findall(r"\S+", value):
                    cuts = [-1] + _break_positions(token) + [len(token) - 1]
                    longest = max(longest, max(cuts[i + 1] - cuts[i] for i in range(len(cuts) - 1)))
            maxsegs.append(longest)
        weights = [max(9, min(64, ml)) for ml in maxlens]
        fracs = [w / sum(weights) for w in weights]
        min_frac = 0.12 if n >= 6 else (0.14 if n == 5 else (0.12 if n == 4 else (0.27 if n == 2 else 0.15)))
        fracs = [max(min_frac, min(0.78 if n == 2 else 0.55, f)) for f in fracs]
        cap = 0.78 if n == 2 else 0.55
        floors = [min(cap, max(min_frac, m * 0.013 + 0.025)) for m in maxsegs]
        if sum(floors) >= 1:
            fracs = [f / sum(floors) for f in floors]
        else:
            remain = 1 - sum(floors)
            base_sum = sum(fracs)
            fracs = [f + remain * (base / base_sum) for f, base in zip(floors, fracs)]
        scale = sum(fracs)
        fracs = [f / scale for f in fracs]
        specs = "|" + "|".join(
            r">{\RaggedRight\arraybackslash}p{\dimexpr " + f"{f:.4f}" + r"\linewidth-8.8pt\relax}"
            for f in fracs) + "|"
        def cell(s, head=False):
            body = inline(s, breakable=True, show_urls=True)
            if head:
                return r"\textcolor{sfheading}{\bfseries " + body + "}"
            return body
        def header_row():
            return (r"\rowcolor{sfcodeheader} " + " & ".join(cell(h, True) for h in header) + r" \\ \hline")
        table_font = r"\footnotesize" if n >= 5 else r"\small"
        common = (r"{\sffamily" + table_font + r"\renewcommand{\arraystretch}{1.3}\setlength{\tabcolsep}{4pt}"
                  + r"\arrayrulecolor{sftableborder}\setlength{\arrayrulewidth}{0.5pt}")
        body_lines = []
        for idx, row in enumerate(rows):
            bg = r"\rowcolor{sflight}" if idx % 2 == 1 else r"\rowcolor{white}"
            cells = [inline(row[i], breakable=True, show_urls=True) if i < len(row) else "" for i in range(n)]
            body_lines.append(bg + "{} " + " & ".join(cells) + r" \\ \hline")
        short = len(rows) <= 10
        if short:
            lines = [common, r"\noindent\begin{minipage}{\linewidth}", r"\begin{tabular}{" + specs + "}",
                     r"\hline", header_row()] + body_lines + [r"\end{tabular}", r"\end{minipage}\par}"]
        else:
            lines = [common, r"\begin{longtable}{" + specs + "}",
                     r"\hline", header_row(), r"\endfirsthead",
                     r"\hline", header_row(), r"\endhead",
                     r"\hline", r"\endfoot",
                     r"\hline", r"\endlastfoot"] + body_lines + [r"\end{longtable}}"]
        s = "\n".join(lines) + "\n"
        if b["provenance"] != "source":
            s += r"\noindent" + self.marker() + r"\par\smallskip" + "\n"
        return s

    def block(self, b, suppress_title=False):
        t, s = b["type"], ""
        title = b.get("title")
        if title and not suppress_title and not (t == "note" and b.get("role") == "summary"):
            key = _heading_key(title)
            if key not in self._source_keys and title != self._last_heading:
                level = b.get("level")
                if not isinstance(level, int) or isinstance(level, bool) or not 1 <= level <= 6:
                    level = min(6, (self._current_level or 1) + 1)
                s += self._emit_heading(title, level, 4)
                self._last_heading = title
        if t == "heading":
            pass
        elif t in ("theory", "note"):
            body = render_text(b["text"])
            if t == "note" and b.get("role") == "summary":
                s += (r"\begin{sfsummarybox}{" + esc_text(self.labels["summary"])
                      + r" \textperiodcentered\ " + self.marker() + "}\n"
                      + r"{\RaggedRight " + body + r"\par}" + "\n"
                      + r"\end{sfsummarybox}" + "\n")
            elif b["provenance"] != "source":
                title_text = self.labels["supplement"] if t == "theory" else self.labels["note"]
                s += (r"\begin{sfconceptbox}{" + esc_text(title_text) + r" \textperiodcentered\ " + self.marker()
                      + "}\n" + body + "\n" + r"\end{sfconceptbox}" + "\n")
            elif t == "note":
                s += (r"\begin{sfnotebox}{" + esc_text(self.labels["note"]) + "}\n" + body + "\n"
                      + r"\end{sfnotebox}" + "\n")
            else:
                s += body + "\n\n"
        elif t == "code":
            lang = b.get("lang", "text")
            lang_labels = {"c": "C", "h": "C", "asm": "Assembly", "s": "Assembly", "ld": "Linker script",
                           "text": "Văn bản" if self.lang == "vi" else "Text"}
            lang_label = lang_labels.get(str(lang).lower(), str(lang))
            title_parts = [esc_text(lang_label)]
            if b.get("source_file"):
                sf = str(b["source_file"])
                if not self.source_file or Path(sf).name != Path(self.source_file).name:
                    title_parts.append(esc_text(sf))
            if b["provenance"] != "source":
                title_parts.append(self.marker())
            header = (r" \textperiodcentered\ ").join(title_parts)
            lines = len(str(b.get("text", "")).splitlines())
            env = "sfcodebox" if lines > 18 else "sfcodeboxu"
            s += r"\begin{" + env + "}{" + header + "}\n"
            s += self.listing(f"{b['id']}.txt", b["text"], lang, "sftext")
            s += r"\end{" + env + "}" + "\n"
        elif t == "terminal":
            shell = str(b.get("shell", ""))
            output = str(b.get("output", ""))
            state = b.get("output_state")
            if output.strip():
                out_state = "provided"
            elif state in schema.OUTPUT_STATES:
                out_state = state
            elif b["provenance"] == "source" and schema.is_silent_on_success(b.get("input", "")):
                out_state = "known_empty"
            else:
                out_state = "unknown"
            total_lines = len(str(b.get("input", "")).splitlines()) + len(output.splitlines())
            env = "sfterminalbox" if total_lines > 12 else "sfterminalboxu"
            generated = b["provenance"] != "source"
            header = esc_text(shell) if shell.strip() else esc_text(self.labels["terminal"])
            s += r"\begin{" + env + "}{" + header + "}\n"
            input_label = esc_text(self.labels["input"])
            if schema.is_non_linux_terminal(b):
                input_label += r" \textperiodcentered\ " + esc_text(self.labels["needs_verification"])
            s += r"\sflabel{sfterminalcmd}{" + input_label + "}\n"
            s += self.listing(f"{b['id']}_in.txt", b["input"], color="sfterminalcmd")
            s += r"\par\vspace{2.5pt}\noindent{\color{sfterminalout!35}\rule{\linewidth}{0.35pt}}\par\vspace{2.5pt}" + "\n"
            if out_state == "unknown":
                s += r"{\sffamily\small\color{sfterminalout}" + esc_text(self.labels["unknown_output"]) + "}\n"
            else:
                out_label = esc_text(self.labels["illustrative"] if generated else self.labels["output"])
                if generated:
                    out_label += r" \textperiodcentered\ " + self.marker(dark=True)
                output_body = (r"{\sffamily\small\color{sfterminalout}"
                               + esc_text(self.labels["no_output"]) + "}\n" if out_state == "known_empty"
                               else self.listing(f"{b['id']}_out.txt", output, color="sfterminalout"))
                line_count = 1 if out_state == "known_empty" else max(1, len(output.splitlines()))
                if line_count < 2:
                    plain_label = (r"\noindent{\sffamily\footnotesize\bfseries\color{sfterminalout}"
                                   + out_label + r"}\par\nopagebreak\vspace{0.5pt}")
                    s += (r"\par\noindent\begin{minipage}{\linewidth}" + plain_label
                          + output_body + r"\end{minipage}\par" + "\n")
                else:
                    s += r"\sflabel{sfterminalout}{" + out_label + "}\n" + output_body
            s += r"\end{" + env + "}" + "\n"
        elif t == "table":
            s += self._table(b)
        elif t == "diagram":
            s += self._diagram_cache[b["id"]] if b["id"] in self._diagram_cache else self.diagram(b)
        self.manifest.append({"id": b["id"], "type": t, "provenance": b["provenance"], "badged": self.mark in s})
        return s + "\n"

    def _block_need_lines(self, b):
        t = b.get("type")
        if t == "table":
            rows = len(b.get("rows") or []) if isinstance(b.get("rows"), list) else 4
            return min(18, int(rows * 1.35) + 3) if rows <= 10 else 4
        if t == "code":
            lines = len(str(b.get("text", "")).splitlines())
            return min(18, lines + 2) if lines <= 18 else 4
        if t == "terminal":
            lines = len(str(b.get("input", "")).splitlines()) + len(str(b.get("output", "")).splitlines())
            return min(18, lines + 3) if lines <= 12 else 4
        if t == "note" and b.get("role") == "summary":
            return min(18, len(str(b.get("text", "")).splitlines()) + 4)
        if t == "diagram":
            return 11
        return 4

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
            heads = self._plan_before.get(index, [])
            if heads:
                # Reserve room for the whole parent->first-subsection chain and its
                # following block so a parent heading never sits orphaned at the foot.
                need = min(18, self._block_need_lines(original) + 2 * len(heads))
                for pos, heading in enumerate(heads):
                    body_parts.append(self._canonical_heading(heading, need if pos == 0 else 3))
            b = dict(original, id=f"block{index:04d}")
            title_key = _heading_key(original.get("title")) if isinstance(original.get("title"), str) else ""
            suppress = index in self._matched_blocks or (title_key and title_key in self._source_keys)
            body_parts.append(self.block(b, suppress_title=suppress))
            self.manifest[-1]["id"] = original["id"]
        for pos, heading in enumerate(self._plan_before.get(len(self.blocks), [])):
            body_parts.append(self._canonical_heading(heading, 3 if pos else 5))
        body = "".join(body_parts)
        if any(m["provenance"] != "source" and not m["badged"] for m in self.manifest):
            raise ValueError("missing provenance marker")
        lang = "vietnamese" if self.lang == "vi" else "english"
        plain = esc(plain_title(title))
        labels = self.labels
        colors = "".join(rf"\definecolor{{sf{k.replace('_', '')}}}{{HTML}}{{{v}}}" for k, v in self._colors.items())
        source_line = ""
        source_box = ""
        if self.source_file:
            source_line = (r"{\sffamily\small\color{sfmuted}" + esc_text(labels["source_file"]) + r":\quad"
                           + r"{\ttfamily\color{sfheading}" + esc_text(self.source_file) + r"}}\par")
            source_box = (r"\noindent\begin{tcolorbox}[colback=sfcodebg,colframe=sfcodebg,boxrule=0pt,arc=2pt,"
                          r"left=8pt,right=8pt,top=5pt,bottom=5pt,width=\linewidth]" + "\n" + source_line
                          + "\n" + r"\end{tcolorbox}")
        short_title = plain_title(title)
        if len(short_title) > 52:
            short_title = short_title[:49].rstrip() + "..."
        pre = r"""\documentclass[11pt,a4paper,oneside]{report}
\usepackage[margin=2.1cm,top=2.35cm,bottom=2.2cm,headheight=24pt,headsep=0.42cm,footskip=0.95cm]{geometry}
\usepackage{fontspec}\usepackage{polyglossia}\setmainlanguage{@@LANG@@}
\setmainfont{@@TNAME@@}@@TOPT@@
\setmonofont{@@MNAME@@}@@MOPT@@
@@SANS@@
\usepackage[table]{xcolor}\usepackage{graphicx}\usepackage{longtable}\usepackage{array}\usepackage{ragged2e}
\usepackage{fvextra}\usepackage{tcolorbox}\tcbuselibrary{breakable}
\usepackage{tikz}\usepackage{float}\usepackage{caption}\usepackage{titletoc}\usepackage{titlesec}
\usepackage{hyperref}\usepackage{xurl}\usepackage{needspace}
@@COLORS@@
\newcommand{\SFtok}[2]{\textcolor{#1}{#2}}
\hypersetup{colorlinks=true,linkcolor=sfblue,urlcolor=sfblue,citecolor=sfblue,
  bookmarksdepth=5,bookmarksopen=true,pdftitle={@@PDFTITLE@@},pdfcreator={StudyForge}}
\renewcommand{\contentsname}{@@CONTENTS@@}
\renewcommand{\baselinestretch}{1.1}
\setlength{\parindent}{0pt}\setlength{\parskip}{0.54em}\tolerance=2000\setlength{\emergencystretch}{8em}
\clubpenalty=1000\widowpenalty=1000\displaywidowpenalty=1000\raggedbottom
\captionsetup{font={small},textfont={color=sfheading},justification=centering,skip=6pt,labelformat=empty}
\fvset{fontsize=\small,breaklines=true,breakanywhere=true,numbers=none,vspace=0pt}
\newcommand{\sflabel}[2]{\par\Needspace{3\baselineskip}\noindent{\sffamily\footnotesize\bfseries\color{#1}#2}\par\nopagebreak\vspace{0.5pt}}
\tcbset{sfcodebase/.style={colback=sfcodebg,colframe=sftableborder,coltitle=sfheading,colbacktitle=sfcodeheader,
  fonttitle=\sffamily\footnotesize\bfseries,titlerule=0pt,before skip=0.35em,after skip=0.8em,
  boxrule=0.5pt,arc=1.5pt,left=6pt,right=6pt,top=2pt,bottom=4pt,fontupper=\small\color{sftext}},
  sftermbase/.style={colback=sfterminalbg,colframe=sfterminalheader,coltitle=sfterminalcmd,colbacktitle=sfterminalheader,
  fonttitle=\sffamily\footnotesize\bfseries,titlerule=0pt,before skip=0.35em,after skip=0.8em,
  boxrule=0.55pt,arc=1.5pt,left=6pt,right=6pt,top=2pt,bottom=3pt,fontupper=\small\color{sfterminalcmd}}}
\newtcolorbox{sfcodebox}[1]{breakable,sfcodebase,title={#1},
  title after break={#1\ \textcolor{sfmuted}{\normalfont\footnotesize (@@CONTINUED@@)}}}
\newtcolorbox{sfcodeboxu}[1]{sfcodebase,title={#1}}
\newtcolorbox{sfterminalbox}[1]{breakable,sftermbase,title={#1},
  title after break={#1\ \textcolor{sfterminalout}{\normalfont\footnotesize (@@CONTINUED@@)}}}
\newtcolorbox{sfterminalboxu}[1]{sftermbase,title={#1}}
\newtcolorbox{sfnotebox}[1]{breakable,colback=sfconceptbg,colframe=sfteal,coltitle=sfteal,
  colbacktitle=sfconceptbg,fonttitle=\sffamily\footnotesize\bfseries,title={#1},
  title after break={#1\ \textcolor{sfmuted}{\normalfont\footnotesize (@@CONTINUED@@)}},
  titlerule=0pt,before skip=0.35em,after skip=0.55em,boxrule=0.55pt,arc=1.5pt,
  left=7pt,right=7pt,top=3pt,bottom=4pt,fontupper=\small}
\newtcolorbox{sfsummarybox}[1]{colback=sfconceptbg,colframe=sfteal,coltitle=sfteal,
  colbacktitle=sfconceptbg,fonttitle=\sffamily\footnotesize\bfseries,title={#1},
  titlerule=0pt,before skip=0.3em,after skip=0.5em,boxrule=0.55pt,arc=1.5pt,
  left=6pt,right=6pt,top=2pt,bottom=3pt,fontupper=\small}
\newtcolorbox{sfconceptbox}[1]{breakable,colback=sfconceptbg,colframe=sfamber,coltitle=sfamber,
  colbacktitle=sfconceptbg,fonttitle=\sffamily\footnotesize\bfseries,title={#1},
  title after break={#1\ \textcolor{sfmuted}{\normalfont\footnotesize (@@CONTINUED@@)}},
  titlerule=0pt,before skip=0.35em,after skip=0.55em,boxrule=0.55pt,arc=1.5pt,
  left=7pt,right=7pt,top=3pt,bottom=4pt,fontupper=\small}
\newtcolorbox{sfplaceholderbox}[1]{breakable,colback=sflight,colframe=sfborder,coltitle=sfheading,
  colbacktitle=sflight,fonttitle=\sffamily\footnotesize\bfseries,title={#1},
  title after break={#1\ \textcolor{sfmuted}{\normalfont\footnotesize (@@CONTINUED@@)}},
  titlerule=0pt,before skip=0.35em,after skip=0.55em,boxrule=0.5pt,arc=1.5pt,
  left=7pt,right=7pt,top=4pt,bottom=5pt,fontupper=\small}
\usepackage{fancyhdr}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\headrule}{\hbox to\headwidth{\color{sfborder}\leaders\hrule height \headrulewidth\hfill}}
\fancyhead[L]{\sffamily\footnotesize\color{sfmuted}\sfdocshort}
\fancyhead[R]{\sffamily\footnotesize\color{sfmuted}\rightmark}
\fancyfoot[C]{\sffamily\small\color{sfmuted}\thepage}
\fancypagestyle{plain}{\fancyhf{}\fancyfoot[C]{\sffamily\small\color{sfmuted}\thepage}\renewcommand{\headrulewidth}{0pt}}
\setcounter{tocdepth}{5}
\titleformat{\chapter}[hang]{\sffamily\bfseries\color{sfheading}}{}{0pt}{\fontsize{20}{25}\selectfont}
\titlespacing*{\chapter}{0pt}{0pt}{16pt}
\titlecontents{chapter}[0pt]{\vspace{3pt}\sffamily\bfseries\color{sfheading}}{}{}{\hfill\color{sfmuted}\thecontentspage}[\vspace{2pt}]
\titlecontents{section}[0pt]{\sffamily\bfseries\color{sfheading}}{}{}{\titlerule*[0.55pc]{.}\color{sfmuted}\thecontentspage}
\titlecontents{subsection}[1.2em]{\small\sffamily\color{sfheading}}{}{}{\titlerule*[0.5pc]{.}\color{sfmuted}\thecontentspage}
\titlecontents{subsubsection}[2.6em]{\small\sffamily\color{sfmuted}}{}{}{\titlerule*[0.45pc]{.}\color{sfmuted}\thecontentspage}
\titlecontents{paragraph}[3.8em]{\footnotesize\sffamily\color{sfmuted}}{}{}{\titlerule*[0.4pc]{.}\color{sfmuted}\thecontentspage}
\titlecontents{subparagraph}[5.0em]{\footnotesize\sffamily\color{sfmuted}}{}{}{\titlerule*[0.35pc]{.}\color{sfmuted}\thecontentspage}
\newcommand{\sfdocshort}{@@SHORT@@}
\renewcommand{\chaptermark}[1]{}
\begin{document}
\pagenumbering{gobble}
\begin{titlepage}
\thispagestyle{empty}
\color{sfheading}
\begin{tikzpicture}[remember picture,overlay]
\fill[sfblue] (current page.north west) rectangle ([xshift=0.36cm]current page.south west);
\end{tikzpicture}
\hspace*{0.45cm}%
\begin{minipage}[t][0.9\textheight][t]{0.92\linewidth}
\vspace*{0.15cm}
\noindent{\sffamily\footnotesize\bfseries\color{sfmuted}\MakeUppercase{@@DOCTYPE@@}}\par
\vspace{0.25cm}
\noindent{\color{sfborder}\rule{\linewidth}{0.6pt}}\par
\vfill
\noindent{\sffamily\bfseries\fontsize{28}{36}\selectfont\color{sfheading}@@TITLE@@\par}
\vspace{0.45cm}
\noindent{\color{sfblue}\rule{3.2cm}{2.4pt}}\par
\vspace{0.65cm}
@@SOURCEBOX@@
\vfill
\noindent{\color{sfborder}\rule{\linewidth}{0.6pt}}\par
\vspace{0.25cm}
\noindent{\sffamily\bfseries\color{sfheading}StudyForge}\par
\vspace{0.1cm}
\noindent{\sffamily\footnotesize\color{sfmuted}@@DOCTYPE@@\par}
\vspace{0.22cm}
\noindent{\color{sfborder}\rule{\linewidth}{0.6pt}}\par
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
            "@@CONTINUED@@": esc_text(labels["continued"]), "@@SHORT@@": esc(short_title),
            "@@DOCTYPE@@": esc_text(labels["doc_type"]), "@@TITLE@@": inline(title),
            "@@SOURCE@@": source_line, "@@SOURCEBOX@@": source_box,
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
        log_text = r.stdout + r.stderr
        (self.out / "logs" / "latexmk.log").write_text(log_text)
        self.latex_errors = _latex_error_count(log_text)
        pdf = self.tex_dir / "lesson.pdf"
        if r.returncode != 0 or not pdf.exists():
            first = next((l for l in log_text.splitlines() if l.startswith("!")), "see logs/latexmk.log")
            raise RuntimeError(f"LaTeX build failed: {first}")
        self.page_count = _pdf_page_count(log_text)
        final = self.out / "lesson.pdf"; shutil.copy(pdf, final)
        (self.out / "manifest.latex.json").write_text(json.dumps(self.manifest, indent=1))
        return final

    def _doc_entry(self, title):
        plain = esc(plain_title(title))
        formatted = inline(title)
        return ("\\phantomsection\n"
                + "\\addcontentsline{toc}{chapter}{" + formatted + "}\n"
                + "\\markright{}\n")
