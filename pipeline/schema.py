"""Block schema: defined once. Prompt text, validator, and renderers derive from here."""
import re
import unicodedata
from pathlib import Path

from pipeline import contracts, headings

TYPES = set(contracts.load("blocks.v2.schema.json")["$defs"]) - {"block"}
PROVENANCE = contracts.enum("theory", "provenance")
KINDS = contracts.enum("diagram", "kind")
OUTPUT_STATES = contracts.enum("terminal", "output_state")
NOTE_ROLES = {contracts.load("blocks.v2.schema.json")["$defs"]["note"]["properties"]["role"]["const"]}
SUMMARY_MIN_SUBSECTIONS = 2
# Content guidance is stored alongside the structural contract.
SCHEMA_TEXT = contracts.block_prompt()
SUMMARY_SCHEMA_TEXT = contracts.block_prompt("summary")


def parse_document(text):
    m = re.search(r"<<<BLOCKS\s*(.*?)\s*BLOCKS>>>", text, re.S)
    if not m:
        raise ValueError("no <<<BLOCKS ... BLOCKS>>> region found")
    import json
    body = re.sub(r"^```\w*\s*|\s*```$", "", m.group(1).strip())
    obj = json.loads(body)
    if not isinstance(obj, dict) or not isinstance(obj.get("blocks"), list):
        raise ValueError('top level must be {"blocks": [...]}')
    errors = contracts.envelope_errors(obj)
    if errors:
        raise ValueError("; ".join(errors))
    return obj


def parse_blocks(text):
    """Compatibility reader for callers that only need the ordered block list."""
    return parse_document(text)["blocks"]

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
def _rule_words(profile_rules, key):
    if not isinstance(profile_rules, dict):
        return set()
    values = profile_rules.get(key, [])
    if not isinstance(values, list):
        return set()
    return {value.casefold() for value in values if isinstance(value, str) and value}
_QUOTED = re.compile(r'"([^"\n]{2,})"|“([^”\n]{2,})”|‘([^’\n]{2,})’|(?<!\w)\'([^\'\n]{2,})\'(?!\w)')


def _plain_for_match(text):
    text = unicodedata.normalize("NFC", str(text))
    text = re.sub(r"`([^`\n]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"\*([^*]+)\*", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def exact_source_sentence(text, source_texts):
    """True when text equals one exact source sentence/line/alt text, with
    Markdown markup removed; combining or restating prose does not count."""
    if not isinstance(text, str):
        return False
    # Compare with the same markup-stripping applied to the source side below;
    # a verbatim quote of a source line keeps its inline markup and must match.
    target = _plain_for_match(text)
    if not target:
        return False
    sources = source_texts.values() if isinstance(source_texts, dict) else source_texts or ()
    for source in sources:
        if not isinstance(source, str):
            continue
        source = unicodedata.normalize("NFC", source)
        for alt in re.findall(r"!\[([^\]]*)\]\([^)]*\)", source):
            if _plain_for_match(alt) == target:
                return True
        in_fence, fence = False, None
        for raw in source.splitlines():
            stripped = raw.strip()
            mf = re.match(r"^(`{3,}|~{3,})", stripped)
            if mf:
                marker = mf.group(1)
                if not in_fence:
                    in_fence, fence = True, marker
                elif marker[0] == fence[0] and len(marker) >= len(fence):
                    in_fence, fence = False, None
                continue
            if in_fence or not stripped:
                continue
            if stripped.startswith("|"):
                for cell in stripped.strip("|").split("|"):
                    if _plain_for_match(cell.strip()) == target:
                        return True
                continue
            cleaned = re.sub(r"^(?:#{1,6}\s+|>\s*|[-*•]\s+|\d+[.)]\s+)", "", stripped)
            cleaned = _plain_for_match(cleaned)
            for part in re.split(r"(?<=[.!?…])\s+", cleaned):
                if part.strip() == target:
                    return True
    return False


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


def _natural_prose(text, source_flat, tech_tokens, command_words=()):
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
        if t.casefold() in tech_tokens or t.casefold() in command_words:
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


def _language_context(source_texts, profile_rules=None):
    command_words = _rule_words(profile_rules, "command_words")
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
                natural, _, _ = _natural_prose(part, flat, tech, command_words)
                wordset = set(re.findall(r"[a-zA-ZÀ-ỹ]+", natural.lower()))
                if wordset:
                    sentences.append((part, wordset))
    return {"full": full, "flat": flat, "plain": re.sub(r"\s+", " ", " ".join(plain_lines)).strip(),
            "tech": tech, "command_words": command_words, "sentences": sentences}


def _block_source_span(text, ctx):
    """Locate the source text span matching a block, falling back to the lesson."""
    raw = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(text))).strip()
    candidates = [raw, _plain_for_match(raw)]
    for candidate in candidates:
        if candidate and (candidate in ctx["flat"] or candidate in ctx["plain"]):
            return candidate
    block_natural, _, _ = _natural_prose(raw, ctx["flat"], ctx["tech"], ctx.get("command_words", ()))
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
def _silent_rules(profile_rules):
    silent = profile_rules.get("silent_on_success") if isinstance(profile_rules, dict) else None
    if not isinstance(silent, dict):
        return set(), {}
    executables = {str(item).casefold() for item in silent.get("executables", [])
                   if isinstance(item, str) and item}
    flags = {}
    raw_flags = silent.get("with_any_flag", {})
    if isinstance(raw_flags, dict):
        for executable, names in raw_flags.items():
            if isinstance(executable, str) and executable and isinstance(names, list):
                flags[executable.casefold()] = {name for name in names if isinstance(name, str) and name}
    return executables, flags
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


def is_silent_on_success(command, profile_rules=None):
    """True when every logical command matches selected profile silent-on-success rules."""
    executables, flags = _silent_rules(profile_rules)
    commands = _logical_commands(command)
    if not commands:
        return False
    for command in commands:
        parts = command.split()
        if not parts:
            continue
        exe = parts[0].strip("\"'").rsplit("/", 1)[-1].lower()
        if exe in executables:
            continue
        if exe in flags and (set(parts[1:]) & flags[exe]):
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


def sanitize_blocks(blocks, source_texts=None, profile_rules=None):
    """Deterministic normalization with no extra AI request: drop placeholder-only
    lines from AI terminal outputs (or mark output unknown when nothing real remains),
    drop non-Linux OS variants when a Linux variant exists, default missing empty
    output state to unknown, and keep known_empty only for commands matching the
    selected profile's silent-on-success rules with source provenance."""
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
                            and is_silent_on_success(block.get("input", ""), profile_rules))
                if state == "known_empty" and not known_ok:
                    block = dict(block, output_state="unknown")
                elif state not in OUTPUT_STATES:
                    block = dict(block, output_state="unknown")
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
        if info["words"] < min_source_words and info["subsections"] < SUMMARY_MIN_SUBSECTIONS:
            reason = (f"chapter {chapters[current]!r} has only {info['words']} source words "
                      f"and {info['subsections']} subsections (needs {min_source_words} words "
                      f"or {SUMMARY_MIN_SUBSECTIONS} subsections)")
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
                            min_summary_words=150, summary_copy_overlap=0.70,
                            lesson_dir=None, cfg=None, restore_headings=True,
                            summary_filter=True, ensure_urls=True, summary_md_text=None,
                            max_embedded=None):
    """Apply deterministic legacy-diagram, code-whitespace, summary and source-reference
    normalization, returning (blocks, warnings). Per-part validation passes
    restore_headings/summary_filter/ensure_urls=False; the whole-lesson gate runs
    them after parts are merged."""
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
    if cfg is not None:
        from pipeline import visuals
        if max_embedded is None:
            normalized, rejected_warnings = visuals.degrade_diagrams(
                normalized, md_text, lesson_dir, source_texts or {}, cfg)
        else:
            normalized, rejected_warnings = visuals.degrade_diagrams(
                normalized, md_text, lesson_dir, source_texts or {}, cfg,
                max_embedded=max_embedded)
        diagram_warnings += rejected_warnings
    if restore_headings:
        blocks, heading_warnings = headings.restore(normalized, md_text)
    else:
        blocks, heading_warnings = normalized, []
    blocks, code_warnings = restore_whitespace_code_blocks(blocks, source_texts)
    if summary_filter:
        blocks, summary_warnings = sanitize_summaries(
            blocks, summary_md_text or md_text, source_texts, min_source_words=min_summary_words,
            copy_overlap=summary_copy_overlap)
    else:
        blocks, summary_warnings = blocks, []
    if ensure_urls:
        blocks, url_warnings = ensure_source_urls(blocks, md_text, source_texts)
    else:
        blocks, url_warnings = blocks, []
    return blocks, diagram_warnings + heading_warnings + code_warnings + summary_warnings + url_warnings


def summary_word_count(blocks):
    """Visible summary words across heading/theory/note/table/diagram text."""
    parts = []
    for block in blocks or []:
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "heading":
            if isinstance(block.get("title"), str):
                parts.append(block["title"])
        elif kind in ("theory", "note"):
            if isinstance(block.get("text"), str):
                parts.append(block["text"])
        elif kind == "table":
            if isinstance(block.get("header"), list):
                parts.extend(cell for cell in block["header"] if isinstance(cell, str))
            if isinstance(block.get("rows"), list):
                for row in block["rows"]:
                    if isinstance(row, list):
                        parts.extend(cell for cell in row if isinstance(cell, str))
        elif kind == "diagram" and isinstance(block.get("caption"), str):
            parts.append(block["caption"])
    text = "\n".join(parts)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"[*_#]|^\s*(?:[-+•]|\d+[.)])\s+", " ", text, flags=re.M)
    return len(re.findall(r"[^\W_]+", text, re.UNICODE))


def source_word_count(md_text):
    return len(re.findall(r"[^\W_]+", str(md_text), re.UNICODE))


_STEP_HEADING = re.compile(r"(?im)^\s*#{1,6}\s+.*\b(?:bước|step|phase|giai\s+đoạn)\s*\d+")
_ORDERED_LINE = re.compile(r"(?m)^\s*\d+[.)]\s+\S")
_SEQUENCE_CUES = re.compile(
    r"(?i)\b(?:first|then|next|after\s+that|finally)\b|\b(?:đầu\s+tiên|sau\s+đó|tiếp\s+theo|cuối\s+cùng)\b")


def lesson_expects_scene(md_text, profile_name=None):
    """Deterministic summary-mode signal that a lesson describes a process/structure."""
    text = str(md_text or "")
    if profile_name == "embedded" and source_word_count(text) >= 40:
        return True
    if len(_ORDERED_LINE.findall(text)) >= 3:
        return True
    if _STEP_HEADING.search(text):
        return True
    return len(_SEQUENCE_CUES.findall(text)) >= 2


def _summary_appears(value, sources):
    value = unicodedata.normalize("NFC", value)
    if not value.strip():
        return False
    left = r"(?<![\w./$#:+-])" if re.match(r"[\w./$#:+-]", value[0]) else ""
    if re.match(r"^[+-]?\d", value):
        left += r"(?<!\d,)"
    right = r"(?![\w/$#:+-]|\.[\w]|,\d)" if re.match(r"[\w./$#:+-]", value[-1]) else ""
    # Extraction trims a trailing .,:; from a token (gdb addresses "80000ec:",
    # label comments "STM32F103C8:"), so the search must accept it back.
    return any(re.search(left + re.escape(value) + r"[.,:;]?" + right, source) for source in sources)


# Common prose acronyms are not technical tokens unless they appear inside code spans;
# the phrase TL;DR is ignored explicitly rather than whitelisting DR as a register-like token.
_PROSE_ACRONYMS = {
    "OK", "OKAY", "FAQ", "FAQS", "ASAP", "DIY", "FYI", "IMO", "IMHO", "LOL", "AFAIK", "BTW",
}


def summary_technical_tokens(text, command_words=()):
    """Technical tokens in summary prose: code spans, numbers, hex, paths, symbols, identifiers, commands."""
    text = unicodedata.normalize("NFC", str(text))
    commands = {word.casefold() for word in command_words if isinstance(word, str) and word}
    tokens = set()
    for span in re.findall(r"`([^`\n]+)`", text):
        for raw in re.findall(r"[\w./$#:+,\-]+", span, re.UNICODE):
            token = raw.rstrip(".,:;")
            if any(ch.isascii() and ch.isalnum() for ch in token):
                tokens.add(token)
    prose = re.sub(r"`[^`\n]+`", " ", text)
    prose = re.sub(r"(?i)\bTL;DR\b", " ", prose)
    prose = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", prose)
    prose = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", prose)
    prose = re.sub(r"\*\*([^*]+)\*\*", r"\1", prose)
    prose = re.sub(r"\*([^*]+)\*", r"\1", prose)
    lines = []
    for line in prose.splitlines():
        lines.append(re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", line))
    prose = "\n".join(lines)
    for raw in re.findall(r"[\w./$#:+,\-]+", prose, re.UNICODE):
        # Leading source-boundary chars stay (the dot in `.isr_vector`): stripping them made
        # verbatim source tokens unfindable because sources always carry the prefix.
        token = raw.lstrip("()[]{}\"'“”‘’").rstrip(".,:;()[]{}\"'“”‘’")
        if not token or token in {"-", "+"}:
            continue
        if token.casefold() in commands:
            tokens.add(token)
            continue
        # Unicode word runs keep diacritics inside one token, so a natural slash phrase such as
        # "vào/ra" is not technical; only all-ASCII slash compounds are treated as paths.
        if (any(ch.isdigit() for ch in token) or any(ch in "._$#:" for ch in token)
                or ("/" in token and token.isascii())
                or re.match(r"^-[A-Za-z]", token)
                or (re.search(r"[a-z][A-Z]|[A-Z][A-Z]", token)
                    and token.upper() not in _PROSE_ACRONYMS)):
            tokens.add(token)
    return tokens


def _command_words(profile_rules):
    words = set()
    if isinstance(profile_rules, dict):
        for key in ("command_words", "scene_command_words"):
            values = profile_rules.get(key, [])
            if isinstance(values, list):
                words.update(value for value in values if isinstance(value, str) and value)
    return words


def summary_token_errors(blocks, source_texts, *, skip_ids=(), profile_rules=None):
    sources = [unicodedata.normalize("NFC", str(value)) for value in (source_texts or {}).values()
               if isinstance(value, str)]
    skip = set(skip_ids or ())
    commands = _command_words(profile_rules)
    errors = []
    for index, block in enumerate(blocks or []):
        if not isinstance(block, dict) or block.get("type") not in ("heading", "theory", "note", "table"):
            continue
        if block.get("id") in skip:
            continue
        texts = []
        if isinstance(block.get("title"), str):
            texts.append(block["title"])
        if block.get("type") in ("theory", "note"):
            if isinstance(block.get("text"), str):
                texts.append(block["text"])
        elif block.get("type") == "table":
            if isinstance(block.get("header"), list):
                texts.extend(cell for cell in block["header"] if isinstance(cell, str))
            if isinstance(block.get("rows"), list):
                for row in block["rows"]:
                    if isinstance(row, list):
                        texts.extend(cell for cell in row if isinstance(cell, str))
        missing = []
        for text in texts:
            for token in sorted(summary_technical_tokens(text, commands)):
                if token not in missing and not _summary_appears(token, sources):
                    missing.append(token)
        if missing:
            errors.append(
                f"block[{index}] id={block.get('id')!r}: summary source tokens absent from source: "
                + ", ".join(missing[:10]))
    return errors


def validate(blocks, lesson_dir, source_texts, warnings=None, *, profile_rules=None, mode="full"):
    """Return a list of error strings (empty = valid). source_texts: {filename: text}.
    Optional `warnings` list receives non-fatal language-check warnings.
    In summary mode non-source thematic headings are allowed; full mode requires
    source-provenance headings matching the source outline."""
    if mode not in ("full", "summary"):
        raise ValueError(f"unknown mode: {mode!r}")
    errs, ids = [], set()
    src_all = {k: _norm(v) for k, v in source_texts.items()}
    raw_all = {k: _lines(v) for k, v in source_texts.items()}
    src_vi = any(len(_VI.findall(unicodedata.normalize("NFC", v))) >= 5 for v in source_texts.values())
    lang_ctx = _language_context(source_texts, profile_rules) if src_vi else None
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
        structural = contracts.block_errors(b, 2 if mode == "summary" else 1)
        if structural:
            errs.extend(f"{w}: {error}" for error in structural)
            continue
        if t == "heading" and mode == "full" and b.get("provenance") != "source":
            errs.append(f"{w}: heading provenance must be 'source' in full mode")
        if mode == "summary" and t in ("heading", "theory", "note", "table") \
                and b.get("provenance") == "source":
            errs.append(f"{w}: summary mode {t} wording must use ai-generated or ai-inferred provenance")
        if t == "note" and b.get("role") == "summary":
            if b.get("provenance") != "ai-generated":
                errs.append(f"{w}: summary note provenance must be 'ai-generated'")
            bullets = _summary_bullets(b.get("text", "")) if isinstance(b.get("text"), str) else None
            if bullets is None or not 3 <= len(bullets) <= 5:
                errs.append(f"{w}: summary note must contain 3-5 bullet lines")
        if t == "terminal" and "output_state" in b:
            state = b.get("output_state")
            if state not in OUTPUT_STATES:
                errs.append(f"{w}: output_state must be 'known_empty' or 'unknown'")
            elif isinstance(b.get("output"), str) and b["output"].strip():
                errs.append(f"{w}: output_state is only valid when output is empty")
            elif state == "known_empty" and not is_silent_on_success(b.get("input", ""), profile_rules):
                errs.append(f"{w}: output_state 'known_empty' requires a silent-on-success command; use 'unknown'")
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
            _, words, vi = _natural_prose(text, lang_ctx["flat"], lang_ctx["tech"], lang_ctx["command_words"])
            ratio = vi / max(1, words)
            raw_words = len(re.findall(r"[a-zA-ZÀ-ỹ]+", text))
            raw_vi = len(_VI.findall(unicodedata.normalize("NFC", text)))
            if words < _LANGUAGE_MIN_WORDS:
                if len(text) > 30 and raw_vi / max(1, raw_words) < _LANGUAGE_THRESHOLD and warnings is not None:
                    warnings.append(f"{w}: language check skipped: only {words} natural-language word(s) after excluding technical tokens")
            else:
                span = _block_source_span(text, lang_ctx)
                _, span_words, span_vi = _natural_prose(span, lang_ctx["flat"], lang_ctx["tech"], lang_ctx["command_words"])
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
            if b.get("provenance") == "source" and not exact_source_sentence(b.get("caption"), source_texts):
                errs.append(f"{w}: source diagram caption must be an exact source sentence")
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
    return headings.match(blocks, headings.source_outline(md_text))[1]
