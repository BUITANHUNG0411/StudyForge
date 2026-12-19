"""Block schema: defined once. Prompt text, validator, and renderers derive from here."""
import re
import unicodedata
from pathlib import Path

TYPES = {"theory", "code", "terminal", "diagram", "table", "note", "heading"}
PROVENANCE = {"source", "ai-inferred", "ai-generated"}
KINDS = {"embedded", "reference"}
OUTPUT_STATES = {"known_empty", "unknown"}
NOTE_ROLES = {"summary"}

SCHEMA_TEXT = """Return ONE strict, literal JSON object between the delimiters <<<BLOCKS and BLOCKS>>> and nothing else outside them:
<<<BLOCKS
{"blocks": [ ... ]}
BLOCKS>>>
The envelope MUST be valid standard JSON that a strict JSON parser accepts literally: double-quoted keys and strings, commas between elements, no trailing commas, and no comments. Output data only, not code. Do NOT use JavaScript expressions or executable syntax anywhere in the JSON, including method calls such as .map(), functions or arrow functions, template literals, comments, variables, or evaluated expressions. Do not return anything outside the delimiters.
Every block has: "id" (unique string), "type", "provenance" ("source" | "ai-inferred" | "ai-generated"). Optional on any block: "title" (a source heading copied verbatim from the heading it belongs to; put it on the first block of that section) and "level" (integer 1-6, the source Markdown heading depth: #=1, ##=2, ###=3, ...). Preserve every source heading and its hierarchy in source order; never invent headings and never drop a parent heading. If a source heading has no directly owned body content before its first child heading, emit a heading block such as {"id":"h1","type":"heading","provenance":"source","title":"1. Chuẩn bị...","level":2} so the parent heading is represented.
Types and extra fields:
- heading: "title" (required exact source heading) and optional "level" (1-6); provenance MUST be "source"; carries no body content.
- theory / note: "text" (inline Markdown subset only: `code`, **bold**, *italic*, [label](url) links, and lists). Keep lists as one item per line using `- ` for bullets or `1. ` / `1) ` for numbered items; never collapse list items into one paragraph. Preserve Markdown links: relative lesson/repo paths render as plain text, external http(s) URLs as hyperlinks (reference tables also show the URL visibly). A sentence ending with ":" or "ví dụ" must be immediately followed by the code/terminal/table/list block it introduces; never leave a dangling lead-in.
- note summary role: optional "role": "summary" on a note block only, provenance MUST be "ai-generated". Emit exactly one summary note at the start of each top-level chapter (immediately after its chapter heading): 3–5 short bullet lines (`- ...`, one bullet per line) restating what the chapter teaches, restating only facts already in the source. Summary bullets state knowledge only: never write meta bullets about the lesson or document itself, figures/images, attached or missing assets, or availability of illustrations (for example avoid "lesson", "bài này", "hình minh họa"). Never introduce a number, hex value, register, file name or code identifier absent from the source lesson; invalid, duplicate, meta/near-copy, or low-content summaries are dropped with a warning.
- code: "lang", "source_file" (e.g. "lesson.md"), "text" (verbatim)
- terminal: "shell", "input" (command, verbatim), "output" (string), optional "output_state" ("known_empty" | "unknown", only with empty output). Never fabricate a missing result: if the source supplies a real output, keep it; if the source states the command is silent on success (e.g. mkdir, cp, gcc -E/-S/-c, ld, objcopy) and the surrounding context expects success (not a expected-failure/error/warning negative test), use "output": "", "output_state": "known_empty", provenance "source" (rendered as no output). If the command is a negative test or the source does not provide output, use "output": "", "output_state": "unknown", provenance "source": never claim the command produces no output and never emit placeholder-only output or <...> template tokens such as "<kích thước>" or "<ngày giờ>"; unknown output renders a neutral "run the command to see its output" line, never "no output". When the source itself describes a genuinely needed concrete result, a clearly illustrative non-placeholder output with provenance "ai-generated" is allowed (rendered with the unverified marker, with no invented versions, absolute paths, timings or device IDs). Mixed-OS tie-break: if the source has both a Linux variant and a Windows/MSYS/PowerShell/cmd variant, emit only the Linux variant and keep the surrounding explanation consistent (do not refer to a dropped variant as if present); if only a non-Linux variant exists, keep it verbatim (rendered with the needs-verification label) and never invent a Linux translation or parallel non-Linux variant.
- table: "header" (list of strings), "rows" (list of lists of strings). Every row must be written as a nested JSON array of literal strings; never use pipes, ".map()", or JavaScript to split rows. Concise valid table block example:
  {"id":"t1","type":"table","provenance":"source","header":["Cách viết","Cách hiểu"],"rows":[["r2, r3","Thanh ghi"],["[r3]","Bộ nhớ"]]}
- diagram: "kind" + "caption". kind "embedded": "asset_path" (an asset that exists, relative to the lesson). kind "reference": for a missing/unusable image or a text-described diagram without a usable source image: caption only, no asset_path.
Provenance: "source" for content copied or faithfully condensed from the lesson; "ai-generated" for content you write; "ai-inferred" for trivial restructuring wording. Supplementary explanation channel: a "theory" or "note" block with provenance "ai-generated" that clarifies or connects concepts the lesson already raises. It renders with a visible unverified marker, so keep it clearly separate from source material. It must NEVER introduce facts, specifications, measurements, register values, versions, or source references absent from the lesson, and must never be attributed to the source. The other allowed non-source content is an explicitly illustrative terminal output. Give a supplementary block its own short "title" (not a source heading); keep source blocks under their source headings in source order."""


def parse_blocks(text):
    m = re.search(r"<<<BLOCKS\s*(.*?)\s*BLOCKS>>>", text, re.S)
    if not m:
        raise ValueError("no <<<BLOCKS ... BLOCKS>>> region found")
    import json
    body = re.sub(r"^```\w*\s*|\s*```$", "", m.group(1).strip())
    obj = json.loads(body)
    if not isinstance(obj, dict) or not isinstance(obj.get("blocks"), list):
        raise ValueError('top level must be {"blocks": [...]}')
    return obj["blocks"]

def _norm(s):
    return re.sub(r"\s+", " ", s.replace("\r\n", "\n")).strip()

def _exact(s):
    return s.replace("\r\n", "\n").strip("\n")

def _lines(s):
    return _exact(s)

def _verbatim_code(text, source):
    # Match at a line boundary so a substring cannot discard leading indentation.
    text, source = _lines(text), _lines(source)
    return any(source.startswith(text, start) and
               (start + len(text) == len(source) or source[start + len(text)] == "\n")
               for start in [0] +
               [m.end() for m in re.finditer("\n", source)])


_VI = re.compile("[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]", re.I)
_LANGUAGE_THRESHOLD = 0.15
_LANGUAGE_MIN_WORDS = 8
_CLI_COMMANDS = {
    "pwd", "ls", "cd", "mkdir", "rmdir", "cp", "mv", "rm", "cat", "echo",
    "chmod", "grep", "sed", "awk", "gcc", "clang", "make", "ld", "nm",
    "objcopy", "objdump", "readelf", "gdb", "openocd", "git", "sudo",
}
_QUOTED = re.compile(r'"([^"\n]{2,})"|“([^”\n]{2,})”|‘([^’\n]{2,})’|(?<!\w)\'([^\'\n]{2,})\'(?!\w)')


def _plain_for_match(text):
    text = unicodedata.normalize("NFC", str(text))
    text = re.sub(r"`([^`\n]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _source_technical_tokens(sources):
    """Tokens from source inline code and fenced blocks (commands, identifiers)."""
    tokens, inside, mark = set(), False, None
    for src in sources:
        for line in src.splitlines():
            mf = re.match(r"^\s*(`{3,}|~{3,})", line)
            if mf:
                marker = mf.group(1)
                if not inside:
                    inside, mark = True, marker
                elif marker[0] == mark[0] and len(marker) >= len(mark):
                    inside, mark = False, None
                continue
            if inside:
                tokens.update(re.findall(r"[A-Za-z0-9_./+#:-]+", line))
            else:
                for span in re.findall(r"`([^`\n]+)`", line):
                    tokens.update(re.findall(r"[A-Za-z0-9_./+#:-]+", span))
    return {t.casefold() for t in tokens if re.search(r"[A-Za-z]", t)}


def _natural_prose(text, source_flat, tech_tokens):
    """Strip technical/non-prose tokens and measure remaining Vietnamese prose."""
    s = unicodedata.normalize("NFC", str(text))
    s = re.sub(r"```.*?```|~~~.*?~~~", " ", s, flags=re.S)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"`[^`]*`", " ", s)
    s = re.sub(r"https?://[^\s<>()\"\]]+", " ", s)

    def drop_quote(match):
        inner = next((g for g in match.groups() if g is not None), "")
        plain = _plain_for_match(inner)
        return " " if plain and plain in source_flat else match.group(0)

    s = _QUOTED.sub(drop_quote, s)
    kept = []
    for token in s.split():
        t = token.strip(".,;:!?()[]{}\"'“”‘’«»")
        if not t:
            continue
        if t.casefold() in tech_tokens or t.casefold() in _CLI_COMMANDS:
            continue
        if any(ch in t for ch in "/\\_=<>$~{}[]|^@#*&+%`"):
            continue
        if "-" in t or "." in t or any(ch.isdigit() for ch in t):
            continue
        if re.search(r"[A-Za-z]", t) and (
                re.fullmatch(r"[A-Z]+", t) or re.search(r"[a-z][A-Z]|[A-Z][A-Z]", t)):
            continue
        if not re.search(r"[^\W\d_]", t):
            continue
        kept.append(t)
    natural = " ".join(kept)
    words = len(re.findall(r"[a-zA-ZÀ-ỹ]+", natural))
    vi = len(_VI.findall(natural))
    return natural, words, vi


def _language_context(source_texts):
    sources = [unicodedata.normalize("NFC", str(v)) for v in source_texts.values() if isinstance(v, str)]
    full = "\n".join(sources)
    flat = re.sub(r"\s+", " ", full).strip()
    tech = _source_technical_tokens(sources)
    sentences, plain_lines = [], []
    for src in sources:
        inside, mark = False, None
        for raw in src.splitlines():
            line = raw.strip()
            mf = re.match(r"^(```+|~~~+)", line)
            if mf:
                marker = mf.group(1)
                if not inside:
                    inside, mark = True, marker
                elif marker[0] == mark[0] and len(marker) >= len(mark):
                    inside, mark = False, None
                continue
            if inside or not line:
                continue
            plain_lines.append(_plain_for_match(line))
            if line.startswith(("#", "|", "![")):
                continue
            line = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", line)
            for part in re.split(r"(?<=[.!?…])\s+", _plain_for_match(line)):
                if not part.strip():
                    continue
                natural, _, _ = _natural_prose(part, flat, tech)
                wordset = set(re.findall(r"[a-zA-ZÀ-ỹ]+", natural.lower()))
                if wordset:
                    sentences.append((part, wordset))
    return {"full": full, "flat": flat, "plain": re.sub(r"\s+", " ", " ".join(plain_lines)).strip(),
            "tech": tech, "sentences": sentences}


def _block_source_span(text, ctx):
    """Locate the source text span matching a block, falling back to the lesson."""
    raw = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(text))).strip()
    candidates = [raw, _plain_for_match(raw)]
    for candidate in candidates:
        if candidate and (candidate in ctx["flat"] or candidate in ctx["plain"]):
            return candidate
    block_natural, _, _ = _natural_prose(raw, ctx["flat"], ctx["tech"])
    block_set = set(re.findall(r"[a-zA-ZÀ-ỹ]+", block_natural.lower()))
    best, best_score = None, 0
    for sentence, wordset in ctx["sentences"]:
        score = len(block_set & wordset)
        if score > best_score:
            best, best_score = sentence, score
    if best is not None and block_set and best_score >= max(2, int(0.25 * len(block_set))):
        return best
    return ctx["full"]

_PLACEHOLDER_TAG = re.compile(r"<[^<>\n]+>")
_NON_LINUX_CMD = re.compile(r"""(?ix)(?:^|[\s"'])(?:[A-Za-z]:[\\/]|/c/)|%[A-Za-z_][A-Za-z0-9_]*%|\bMSYS2?\b|\b(?:powershell|pwsh|cmd(?:\.exe)?)\b""")
_SILENT_COMMANDS = {"mkdir", "cp", "ld", "arm-none-eabi-ld", "objcopy", "arm-none-eabi-objcopy"}
_FAILURE_CONTEXT = re.compile(
    r"(?i)(?:dự\s+kiến\s+lỗi|phép\s+thử\s+(?:dự\s+kiến\s+lỗi|âm\s+tính)|dự\s+kiến\s+thất\s+bại|"
    r"cố\s+ý\s+không\s+đủ\s+chỗ|quá\s+nhỏ\s+để\s+xem\s+linker\s+báo\s+lỗi|"
    r"phải\s+báo\s+(?:undefined|thiếu\s+symbol|lỗi|section|vùng)|linker\s+(?:phải|sẽ)\s+báo|"
    r"undefined\s+reference|vùng\s+FLASH\s+bị\s+overflow|không\s+vừa\s+vùng|"
    r"expected\s+(?:to\s+)?fail|expect(?:s|ed)?\s+(?:an?\s+)?(?:error|failure)|"
    r"must\s+report\s+(?:an?\s+)?(?:error|undefined|overflow)|error\s+or\s+warning)")


def _logical_commands(command):
    logical, current = [], ""
    for line in str(command).replace("\r\n", "\n").split("\n"):
        text = line.rstrip()
        current = (current + " " + text.lstrip()).strip() if current else text.strip()
        if current.endswith("\\"):
            current = current[:-1].rstrip()
            continue
        if current:
            logical.append(current)
        current = ""
    if current:
        logical.append(current)
    return logical


def is_silent_on_success(command):
    """True when every logical command is in the known silent-on-success allowlist."""
    commands = _logical_commands(command)
    if not commands:
        return False
    for command in commands:
        parts = command.split()
        if not parts:
            continue
        exe = parts[0].strip("\"'").rsplit("/", 1)[-1].lower()
        if exe in _SILENT_COMMANDS:
            continue
        if exe in {"gcc", "arm-none-eabi-gcc"} and (set(parts[1:]) & {"-E", "-S", "-c"}):
            continue
        return False
    return True


def placeholder_lines(text):
    return [line for line in str(text).splitlines() if _PLACEHOLDER_TAG.search(line)]


def is_placeholder_only_output(text):
    lines = [line for line in str(text).splitlines() if line.strip()]
    return bool(lines) and all(_PLACEHOLDER_TAG.search(line) for line in lines)


def has_placeholder_lines(text):
    return any(_PLACEHOLDER_TAG.search(line) for line in str(text).splitlines())


def strip_placeholder_lines(text):
    kept = [line for line in str(text).splitlines() if not _PLACEHOLDER_TAG.search(line)]
    while kept and not kept[0].strip():
        kept.pop(0)
    while kept and not kept[-1].strip():
        kept.pop()
    return "\n".join(kept)


def is_non_linux_terminal(block):
    shell = str(block.get("shell", "")).lower()
    if shell in {"powershell", "pwsh", "cmd", "bat", "batch"}:
        return True
    return bool(_NON_LINUX_CMD.search(str(block.get("input", ""))))


def _context_expects_failure(blocks, index, source_texts=None):
    """True when neighbouring prose or the source around a command expects an
    error/warning (negative test); such commands must not claim known-empty
    success output."""
    block = blocks[index]
    texts = [str(block.get("title", ""))]
    for j in (index - 1, index + 1):
        if 0 <= j < len(blocks) and isinstance(blocks[j], dict):
            other = blocks[j]
            if other.get("type") in ("theory", "note", "heading"):
                texts.append(str(other.get("title", "")))
                texts.append(str(other.get("text", "")))
    if source_texts:
        command = _lines(block.get("input", ""))
        if command:
            for source in source_texts.values():
                pos = source.find(command)
                if pos < 0:
                    continue
                lines = source.splitlines(keepends=True)
                starts, offset = [], 0
                for line in lines:
                    starts.append(offset)
                    offset += len(line)
                line_idx = next((i for i, start in enumerate(starts)
                                 if start <= pos < start + len(lines[i])), len(lines) - 1)
                open_idx = line_idx
                while open_idx > 0 and not lines[open_idx].lstrip().startswith("```"):
                    open_idx -= 1
                close_idx = next((i for i in range(line_idx, len(lines))
                                  if lines[i].lstrip().startswith("```") and i >= open_idx), None)
                if lines[open_idx].lstrip().startswith("```") and close_idx is not None:
                    fence_start = starts[open_idx]
                    fence_end = starts[close_idx] + len(lines[close_idx])
                    before = re.split(r"\n\s*\n", source[max(0, fence_start - 300):fence_start])[-1]
                    after = re.split(r"\n\s*\n", source[fence_end:fence_end + 400].lstrip("\n"), maxsplit=1)[0]
                    texts.extend([before, after])
                else:
                    texts.append(source[max(0, pos - 300):pos])
                    texts.append(source[pos + len(command):pos + len(command) + 300])
                break
    return any(_FAILURE_CONTEXT.search(unicodedata.normalize("NFC", text)) for text in texts if text)


def sanitize_blocks(blocks, source_texts=None):
    """Deterministic normalization with no extra AI request: drop placeholder-only
    lines from AI terminal outputs (or mark output unknown when nothing real remains),
    drop non-Linux OS variants when a Linux variant exists, and normalize empty
    terminal output states (known_empty only for silent commands whose surrounding
    source context expects success)."""
    if not isinstance(blocks, list):
        return blocks
    terminals = [b for b in blocks if isinstance(b, dict) and b.get("type") == "terminal"]
    has_linux = any(not is_non_linux_terminal(b) for b in terminals)
    out = []
    for index, block in enumerate(blocks):
        if isinstance(block, dict) and block.get("type") == "terminal":
            if has_linux and is_non_linux_terminal(block):
                continue
            if block.get("provenance") != "source" and has_placeholder_lines(block.get("output", "")):
                cleaned = strip_placeholder_lines(block.get("output", ""))
                if cleaned.strip():
                    block = dict(block, output=cleaned)
                    block.pop("output_state", None)
                else:
                    block = dict(block, output="", provenance="source", output_state="unknown")
            if not str(block.get("output", "")).strip():
                state = block.get("output_state")
                known_ok = (block.get("provenance") == "source"
                            and is_silent_on_success(block.get("input", ""))
                            and not _context_expects_failure(blocks, index, source_texts))
                if state == "known_empty" and not known_ok:
                    block = dict(block, output_state="unknown")
                elif state not in OUTPUT_STATES:
                    block = dict(block, output_state="known_empty" if known_ok else "unknown")
        out.append(block)
    return out

def _chapter_source_stats(md_text):
    """Top-level chapter source stats: normalized title key -> {title, words,
    subsections}. Fenced code headings are excluded; body word count includes
    code/table content so code-heavy chapters still count as content."""
    text = unicodedata.normalize("NFC", str(md_text))
    lines = text.splitlines()
    headings, fence = [], None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        mf = re.match(r"^(```+|~~~+)", stripped)
        if mf:
            mark = mf.group(1)
            if fence is None:
                fence = (mark[0], len(mark))
            elif mark[0] == fence[0] and len(mark) >= fence[1]:
                fence = None
            continue
        if fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            headings.append((idx, len(m.group(1)), m.group(2).strip()))
    levels = [level for _, level, _ in headings]
    top_level = 2 if 2 in levels else (1 if levels.count(1) > 1 else None)
    if top_level is None:
        return {}
    heading_at = {idx: (level, title) for idx, level, title in headings}
    stats, current, in_fence, fence = {}, None, False, None
    for idx, line in enumerate(lines):
        stripped = line.strip()
        mf = re.match(r"^(```+|~~~+)", stripped)
        if mf:
            mark = mf.group(1)
            if not in_fence:
                in_fence, fence = True, (mark[0], len(mark))
            elif mark[0] == fence[0] and len(mark) >= fence[1]:
                in_fence, fence = False, None
            continue
        if not in_fence and idx in heading_at:
            level, title = heading_at[idx]
            if level == top_level:
                key = " ".join(title.split())
                current = key
                stats.setdefault(current, {"title": title, "words": 0, "subsections": 0})
            elif level > top_level and current is not None:
                stats[current]["subsections"] += 1
            elif level < top_level:
                current = None
            continue
        if current is not None:
            stats[current]["words"] += len(re.findall(r"[^\W_]+", line, re.UNICODE))
    return stats


def _top_level_chapters(md_text):
    return [info["title"] for info in _chapter_source_stats(md_text).values()]


def _summary_bullets(text):
    lines = [line.strip() for line in str(text).replace("\r\n", "\n").splitlines() if line.strip()]
    bullets = []
    for line in lines:
        m = re.match(r"^[-*•]\s+(.+)$", line)
        if not m:
            return None
        bullets.append(m.group(1).strip())
    return bullets


def _summary_tokens(text):
    text = unicodedata.normalize("NFC", str(text))
    lines = [re.sub(r"^\s*[-*•]\s+", "", line.strip()) for line in text.splitlines() if line.strip()]
    body = "\n".join(lines)
    tokens = set()
    for span in re.findall(r"`([^`]+)`", body):
        tokens.update(re.findall(r"[A-Za-z0-9_./+#-]+", span))
    body_no_code = re.sub(r"`[^`]*`", " ", body)
    tokens.update(re.findall(r"\b0[xX][0-9A-Fa-f]+\b", body_no_code))
    body_no_hex = re.sub(r"\b0[xX][0-9A-Fa-f]+\b", " ", body_no_code)
    tokens.update(re.findall(r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?(?![A-Za-z0-9_])", body_no_hex))
    tokens.update(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+\b", body_no_code))
    tokens.update(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*_[A-Za-z0-9_]+\b", body_no_code))
    tokens.update(re.findall(r"\b[A-Za-z]*[a-z][A-Z][A-Za-z0-9]*\b", body_no_code))
    tokens.update(re.findall(r"\b[A-Z][A-Z0-9]{2,}\b", body_no_code))
    return tokens


def _token_in_source(token, source_nfc, source_lower):
    if re.fullmatch(r"(?:0[xX][0-9A-Fa-f]+|\d+(?:\.\d+)?)", token):
        return token.lower() in source_lower
    return token in source_nfc


_META_SUMMARY_BULLET = re.compile(r"""(?ix)
\b(?:lesson|bài\s+này|tài\s+liệu\s+này|văn\s+bản\s+này|document|this\s+document)\b
|\b(?:hình\s+minh\s+họa|hình\s+ảnh|hình\s+vẽ|tệp\s+ảnh|ảnh\s+(?:bảng|minh\s+họa|chụp|thực\s+tế)|không\s+có\s+hình|không\s+kèm\s+hình)\b
|\b(?:đi\s+kèm|kèm)\s+(?:minh\s+họa|ảnh|hình)\b
|\b(?:figures?|images?|diagrams?|illustrations?|photos?|screenshots?|attached|attachment|missing|reference\s+only|not\s+available)\b
""")
_WORD_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)


def _plain_markdown(text):
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    return text


def _source_sentences(md_text):
    sentences, fence = [], False
    for raw in unicodedata.normalize("NFC", str(md_text)).splitlines():
        line = raw.strip()
        if re.match(r"^(```|~~~)", line):
            fence = not fence
            continue
        if fence or not line or line.startswith(("#", "|", "![")):
            continue
        line = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", line)
        for part in re.split(r"(?<=[.!?…])\s+", _plain_markdown(line)):
            tokens = frozenset(_WORD_TOKEN.findall(part.lower()))
            if len(tokens) >= 4:
                sentences.append(tokens)
    return sentences


def _near_copy_bullet(bullet, source_sentences, threshold):
    if threshold <= 0:
        return False
    tokens = frozenset(_WORD_TOKEN.findall(unicodedata.normalize("NFC", bullet).lower()))
    if len(tokens) < 4:
        return False
    for sentence in source_sentences:
        union = tokens | sentence
        if union and len(tokens & sentence) / len(union) >= threshold:
            return True
    return False


def sanitize_summaries(blocks, md_text, source_texts=None, *,
                       min_source_words=150, copy_overlap=0.70):
    """Validate summary note blocks deterministically: at most one per top-level
    chapter, 3-5 bullets, ai-generated, no tokens absent from the source lesson,
    chapter has enough source content (min_source_words or 2 subsections), and
    bullets state knowledge only (drop meta bullets and near-copies of source
    sentences; fewer than 3 remaining drops the summary). All drops are warnings."""
    if not isinstance(blocks, list):
        return blocks, []
    stats = _chapter_source_stats(md_text)
    chapters = {key: info["title"] for key, info in stats.items()}
    source = "\n".join([md_text] + list((source_texts or {}).values()))
    source_nfc = unicodedata.normalize("NFC", source)
    source_lower = source_nfc.lower()
    sentences = _source_sentences(md_text)
    current = None
    seen = set()
    out, warnings = [], []
    for block in blocks:
        if not isinstance(block, dict):
            out.append(block)
            continue
        if isinstance(block.get("title"), str):
            key = " ".join(unicodedata.normalize("NFC", block["title"]).split())
            if key in chapters:
                current = key
        if not (block.get("type") == "note" and block.get("role") == "summary"):
            out.append(block)
            continue
        reason = None
        bullets = _summary_bullets(block.get("text", ""))
        if current is None:
            reason = "not inside a top-level chapter"
        elif current in seen:
            reason = f"duplicate summary for chapter {chapters[current]!r}"
        elif block.get("provenance") != "ai-generated":
            reason = "provenance must be 'ai-generated'"
        elif bullets is None:
            reason = "summary must contain only bullet lines"
        elif not 3 <= len(bullets) <= 5:
            reason = f"expected 3-5 bullets, found {len(bullets)}"
        else:
            missing = sorted(t for t in _summary_tokens(block.get("text", ""))
                             if not _token_in_source(t, source_nfc, source_lower))
            if missing:
                reason = "tokens not in source: " + ", ".join(missing[:10])
        if reason:
            warnings.append(f"summary block {block.get('id')!r} dropped: {reason}")
            continue
        info = stats.get(current, {"words": 0, "subsections": 0})
        if info["words"] < min_source_words and info["subsections"] < 2:
            reason = (f"chapter {chapters[current]!r} has only {info['words']} source words "
                      f"and {info['subsections']} subsections (needs {min_source_words} words "
                      f"or 2 subsections)")
            warnings.append(f"summary block {block.get('id')!r} dropped: {reason}")
            continue
        kept, dropped = [], []
        for bullet in bullets:
            if _META_SUMMARY_BULLET.search(bullet):
                dropped.append(f"meta: {bullet[:60]}")
            elif _near_copy_bullet(bullet, sentences, copy_overlap):
                dropped.append(f"near-copy: {bullet[:60]}")
            else:
                kept.append(bullet)
        if len(kept) < 3:
            reason = (f"fewer than 3 bullets remain after filtering ({len(kept)} kept"
                      + (f"; {'; '.join(dropped[:3])}" if dropped else "") + ")")
            warnings.append(f"summary block {block.get('id')!r} dropped: {reason}")
            continue
        if dropped:
            warnings.append(f"summary block {block.get('id')!r} trimmed: dropped "
                            f"{len(dropped)} bullet(s): {'; '.join(dropped[:3])}")
        if len(kept) != len(bullets):
            block = dict(block, text="\n".join(f"- {bullet}" for bullet in kept))
        seen.add(current)
        out.append(block)
    return out, warnings


_URL_RE = re.compile(r"https?://[^\s<>()\"\]]+")
_URL_LABEL_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")


def extract_urls(text):
    urls = []
    for match in _URL_RE.finditer(str(text)):
        url = match.group(0).rstrip(".,;:)")
        if url not in urls:
            urls.append(url)
    return urls


def _iter_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _iter_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_strings(item)


def ensure_source_urls(blocks, md_text, source_texts=None):
    """Check the source URL set against the blocks; warn and append a
    deterministic references table from the source if any URL is missing."""
    if not isinstance(blocks, list):
        return blocks, []
    urls = extract_urls(md_text)
    if not urls:
        return blocks, []
    present = set()
    for block in blocks:
        for text in _iter_strings(block):
            present.update(extract_urls(text))
    missing = [url for url in urls if url not in present]
    if not missing:
        return blocks, []
    labels = {}
    for match in _URL_LABEL_RE.finditer(md_text):
        url = match.group(2).rstrip(".,;:)")
        labels.setdefault(url, match.group(1).strip())
    vi = len(_VI.findall(unicodedata.normalize("NFC", md_text))) >= 5
    title = "Tài liệu tra cứu" if vi else "References"
    header = ["Tài liệu", "Đường dẫn"] if vi else ["Reference", "URL"]
    ids = {b.get("id") for b in blocks if isinstance(b, dict)}
    index = 1
    while f"sf-references-{index}" in ids:
        index += 1
    block = {"id": f"sf-references-{index}", "type": "table", "provenance": "source",
             "title": title, "header": header,
             "rows": [[labels.get(url, url), url] for url in missing]}
    warning = f"missing source URLs ({len(missing)}): {', '.join(missing[:5])}; appended deterministic {title} table"
    return list(blocks) + [block], [warning]


_LEAD_IN_END = re.compile(r"(?::|(?<!\w)ví\s+dụ(?:\s*:)?)\s*$", re.I)


def _last_sentence(text):
    parts = re.split(r"(?<=[.!?])\s+", text.strip(), flags=re.M)
    return parts[-1] if parts else ""


def _is_introduced_block(block):
    if not isinstance(block, dict):
        return False
    if block.get("type") in ("code", "terminal", "table"):
        return True
    if block.get("type") in ("theory", "note"):
        text = str(block.get("text", "")).lstrip()
        return bool(re.match(r"^(?:[-*•]|\d+[.)])\s+", text))
    return False


def lead_in_warnings(blocks):
    """Advisory validation warnings for dangling or doubled lead-in sentences."""
    warnings = []
    if not isinstance(blocks, list):
        return warnings
    for index, block in enumerate(blocks):
        if not isinstance(block, dict) or block.get("type") not in ("theory", "note") \
                or block.get("role") == "summary":
            continue
        text = str(block.get("text", "")).strip().rstrip("*").strip()
        if not text or not _LEAD_IN_END.search(text):
            continue
        no_code = re.sub(r"`[^`]*`", " ", text)
        last = _last_sentence(no_code)
        if last.count(":") >= 2:
            warnings.append(
                f"block {block.get('id')!r}: multiple lead-in clauses ending with ':'/'ví dụ'; split so each introduced block directly follows its lead-in")
            continue
        nxt = blocks[index + 1] if index + 1 < len(blocks) else None
        if not _is_introduced_block(nxt):
            nxt_type = nxt.get("type") if isinstance(nxt, dict) else "end of document"
            warnings.append(
                f"block {block.get('id')!r}: lead-in ends with ':'/'ví dụ' but is followed by {nxt_type}, not the introduced code/terminal/table/list block")
    return warnings


def _fenced_code_blocks(source):
    blocks, fence, current = [], None, []
    for line in str(source).replace("\r\n", "\n").split("\n"):
        m = re.match(r"^\s*(`{3,}|~{3,})", line)
        if fence is None:
            if m:
                fence, current = m.group(1), []
            continue
        if re.match(r"^\s*" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*$", line):
            blocks.append("\n".join(current))
            fence, current = None, []
        else:
            current.append(line)
    return blocks


def _whitespace_signature(text):
    lines = str(text).replace("\r\n", "\n").strip("\n").split("\n")
    return "\n".join(re.sub(r"[ \t]+", " ", line.strip()) for line in lines)


def restore_whitespace_code_blocks(blocks, source_texts=None):
    """Repair code blocks that differ from a source fenced block only in spaces/tabs;
    any token or line-structure difference is left for validation to reject."""
    if not isinstance(blocks, list) or not source_texts:
        return blocks, []
    candidates = {}
    for name, source in source_texts.items():
        if not isinstance(source, str):
            continue
        raw = source.replace("\r\n", "\n")
        candidates[name] = (_lines(raw), [(block, _whitespace_signature(block))
                                          for block in _fenced_code_blocks(raw)])
    out, warnings = [], []
    for block in blocks:
        if isinstance(block, dict) and block.get("type") == "code" \
                and isinstance(block.get("text"), str) and isinstance(block.get("source_file"), str):
            source_file = block["source_file"]
            source_entry = candidates.get(source_file)
            if source_entry is not None:
                raw_source, fenced = source_entry
                text = block["text"]
                if not _verbatim_code(text, raw_source):
                    sig = _whitespace_signature(text)
                    match = next((candidate for candidate, candidate_sig in fenced
                                  if candidate_sig == sig), None)
                    if match is not None:
                        block = dict(block, text=match)
                        warnings.append(
                            f"code block {block.get('id')} restored from source (whitespace)")
        out.append(block)
    return out, warnings


def normalize_lesson_blocks(blocks, md_text, source_texts=None, *,
                            min_summary_words=150, summary_copy_overlap=0.70):
    """Apply deterministic legacy-diagram, code-whitespace, summary and source-reference
    normalization, returning (blocks, warnings)."""
    diagram_warnings = []
    normalized = []
    for block in blocks:
        if isinstance(block, dict) and block.get("type") == "diagram" and block.get("kind") == "tikz":
            block = dict(block, kind="reference")
            block.pop("tikz", None)
            block.pop("asset_path", None)
            diagram_warnings.append(
                f"diagram block {block.get('id')!r}: legacy tikz converted to reference placeholder")
        normalized.append(block)
    blocks, code_warnings = restore_whitespace_code_blocks(normalized, source_texts)
    blocks, summary_warnings = sanitize_summaries(
        blocks, md_text, source_texts, min_source_words=min_summary_words,
        copy_overlap=summary_copy_overlap)
    blocks, url_warnings = ensure_source_urls(blocks, md_text, source_texts)
    return blocks, diagram_warnings + code_warnings + summary_warnings + url_warnings


def validate(blocks, lesson_dir, source_texts, warnings=None):
    """Return a list of error strings (empty = valid). source_texts: {filename: text}.
    Optional `warnings` list receives non-fatal language-check warnings."""
    errs, ids = [], set()
    src_all = {k: _norm(v) for k, v in source_texts.items()}
    raw_all = {k: _lines(v) for k, v in source_texts.items()}
    src_vi = any(len(_VI.findall(unicodedata.normalize("NFC", v))) >= 5 for v in source_texts.values())
    lang_ctx = _language_context(source_texts) if src_vi else None
    terminal_blocks = [b for b in blocks if isinstance(b, dict) and b.get("type") == "terminal"]
    has_linux = any(not is_non_linux_terminal(b) for b in terminal_blocks)
    for i, b in enumerate(blocks):
        if not isinstance(b, dict):
            errs.append(f"block[{i}]: not an object"); continue
        w = f"block[{i}] id={b.get('id')!r}"
        if not isinstance(b.get("id"), str) or not b["id"].strip() or b["id"] in ids:
            errs.append(f"{w}: id missing, not a string or duplicate")
        else:
            ids.add(b["id"])
        t = b.get("type")
        if not isinstance(t, str) or t not in TYPES: errs.append(f"{w}: invalid type {t!r}"); continue
        if not isinstance(b.get("provenance"), str) or b.get("provenance") not in PROVENANCE: errs.append(f"{w}: invalid provenance {b.get('provenance')!r}")
        need = {"theory": ["text"], "note": ["text"], "code": ["lang", "text", "source_file"],
                "terminal": ["shell", "input"], "table": ["header", "rows"], "diagram": ["kind", "caption"],
                "heading": ["title"]}[t]
        for f in need:
            if not b.get(f): errs.append(f"{w}: missing or empty field {f!r}")
            elif f in ("header", "rows"):
                if not isinstance(b[f], list): errs.append(f"{w}: field {f!r} must be a list")
            elif not isinstance(b[f], str): errs.append(f"{w}: field {f!r} must be a string")
        if t == "table" and isinstance(b.get("header"), list) and isinstance(b.get("rows"), list):
            cells = b["header"] + [c for r in b["rows"] if isinstance(r, list) for c in r]
            if any(not isinstance(r, list) for r in b["rows"]) or any(not isinstance(c, str) for c in cells):
                errs.append(f"{w}: table cells must be strings in lists")
        if "title" in b and not isinstance(b["title"], str): errs.append(f"{w}: title must be a string")
        if "role" in b:
            if t != "note" or b.get("role") not in NOTE_ROLES:
                errs.append(f"{w}: role must be 'summary' and is only valid on note blocks")
        if t == "note" and b.get("role") == "summary":
            if b.get("provenance") != "ai-generated":
                errs.append(f"{w}: summary note provenance must be 'ai-generated'")
            bullets = _summary_bullets(b.get("text", "")) if isinstance(b.get("text"), str) else None
            if bullets is None or not 3 <= len(bullets) <= 5:
                errs.append(f"{w}: summary note must contain 3-5 bullet lines")
        if "level" in b:
            lvl = b["level"]
            if not isinstance(lvl, int) or isinstance(lvl, bool) or not 1 <= lvl <= 6:
                errs.append(f"{w}: level must be an integer from 1 to 6")
            elif not isinstance(b.get("title"), str) or not b["title"].strip():
                errs.append(f"{w}: level requires a non-empty source title")
        if t == "heading" and b.get("provenance") != "source":
            errs.append(f"{w}: heading blocks must have provenance 'source'")
        if t == "terminal" and not isinstance(b.get("output"), str):
            errs.append(f"{w}: terminal needs an 'output' string (empty string if the command prints nothing)")
        if t == "terminal" and "output_state" in b:
            state = b.get("output_state")
            if state not in OUTPUT_STATES:
                errs.append(f"{w}: output_state must be 'known_empty' or 'unknown'")
            elif isinstance(b.get("output"), str) and b["output"].strip():
                errs.append(f"{w}: output_state is only valid when output is empty")
            elif state == "known_empty" and not is_silent_on_success(b.get("input", "")):
                errs.append(f"{w}: output_state 'known_empty' requires a silent-on-success command; use 'unknown'")
            elif state == "known_empty" and _context_expects_failure(blocks, i, source_texts):
                errs.append(f"{w}: output_state 'known_empty' not allowed when surrounding context expects an error/warning")
        if t == "terminal" and b.get("provenance") != "source" and isinstance(b.get("output"), str) and not b["output"].strip():
            errs.append(f"{w}: empty output needs provenance 'source' (nothing was generated)")
        if t == "terminal" and b.get("provenance") != "source" and has_placeholder_lines(b.get("output", "")):
            errs.append(f"{w}: illustrative terminal output contains placeholder-only template lines; remove them or use unknown output")
        if t == "terminal" and has_linux and is_non_linux_terminal(b):
            errs.append(f"{w}: non-Linux OS variant kept although a Linux variant exists")
        if t == "code" and b.get("text"):
            sf = src_all.get(b.get("source_file")) if isinstance(b.get("source_file"), str) else None
            if sf is None: errs.append(f"{w}: source_file {b.get('source_file')!r} is not a lesson file")
            elif not isinstance(b["text"], str) or not _verbatim_code(b["text"], raw_all[b["source_file"]]): errs.append(f"{w}: code is not verbatim from {b.get('source_file')}")
        if t == "terminal" and b.get("provenance") == "source":
            for f in ("input", "output"):
                if isinstance(b.get(f), str) and b[f].strip() and not any(_lines(b[f]) in s for s in raw_all.values()):
                    errs.append(f"{w}: terminal {f} is not verbatim from source but provenance is 'source'")
        if t in ("theory", "note") and src_vi and isinstance(b.get("text"), str) and b["text"].strip():
            text = b["text"]
            _, words, vi = _natural_prose(text, lang_ctx["flat"], lang_ctx["tech"])
            ratio = vi / max(1, words)
            raw_words = len(re.findall(r"[a-zA-ZÀ-ỹ]+", text))
            raw_vi = len(_VI.findall(unicodedata.normalize("NFC", text)))
            if words < _LANGUAGE_MIN_WORDS:
                if len(text) > 30 and raw_vi / max(1, raw_words) < _LANGUAGE_THRESHOLD and warnings is not None:
                    warnings.append(f"{w}: language check skipped: only {words} natural-language word(s) after excluding technical tokens")
            else:
                span = _block_source_span(text, lang_ctx)
                _, span_words, span_vi = _natural_prose(span, lang_ctx["flat"], lang_ctx["tech"])
                if span_words >= _LANGUAGE_MIN_WORDS and span_vi / max(1, span_words) >= _LANGUAGE_THRESHOLD \
                        and ratio < _LANGUAGE_THRESHOLD:
                    errs.append(f"{w}: text does not keep the lesson language (Vietnamese source); do not translate")
        if t == "terminal" and isinstance(b.get("input"), str) and b["input"].strip() and not any(_lines(b["input"]) in s for s in raw_all.values()):
            errs.append(f"{w}: terminal input is not verbatim from source")
        if t == "table" and isinstance(b.get("header"), list) and isinstance(b.get("rows"), list) \
                and all(isinstance(r, list) for r in b["rows"]):
            n = len(b["header"])
            if any(len(r) != n for r in b["rows"]): errs.append(f"{w}: row length differs from header length")
        if t == "diagram":
            k = b.get("kind")
            if not isinstance(k, str) or k not in KINDS: errs.append(f"{w}: invalid diagram kind {k!r}")
            elif k == "embedded":
                ap = b.get("asset_path")
                if not ap: errs.append(f"{w}: embedded diagram needs asset_path")
                elif not isinstance(ap, str) or Path(ap).is_absolute() or ".." in Path(ap).parts or "\\" in ap:
                    errs.append(f"{w}: invalid asset path")
                elif not (Path(lesson_dir) / ap).is_file(): errs.append(f"{w}: asset_path {ap!r} does not exist")
    return errs

def check_heading_order(blocks, md_text):
    # Only source blocks are pinned to source headings and source order; synthesized
    # supplementary (non-source) sections and deterministic appended reference
    # tables may carry their own titles anywhere.
    heads = [re.sub(r"^#+\s*", "", l).strip() for l in md_text.splitlines() if re.match(r"^#{1,6}\s", l)]
    titles = [b["title"] for b in blocks if isinstance(b, dict) and b.get("title")
              and b.get("provenance") == "source"
              and not str(b.get("id", "")).startswith("sf-references-")]
    titles = [t for t in titles if isinstance(t, str)]
    unknown = [t for t in titles if t not in heads]
    if unknown:
        return [f"block titles do not match any source heading: {unknown}"]
    pos, cur = [], 0
    for t in titles:
        try:
            cur = heads.index(t, cur)
        except ValueError:
            return [f"block titles are out of source heading order: {titles}"]
        pos.append(cur)
    return [] if pos == sorted(pos) else [f"block titles are out of source heading order: {titles}"]
