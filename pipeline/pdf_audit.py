#!/usr/bin/env python3
"""Deterministic StudyForge PDF audit (stdlib + existing deps + poppler CLI)."""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import tomllib
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline import schema, stages  # noqa: E402
from render.latex import DEFAULT_COLORS, LABELS, plain_title  # noqa: E402

MIN_CONTRAST = 4.5
WCAG_PAIRS = (
    ("terminal command", "terminal_cmd", "terminal_bg"),
    ("terminal output", "terminal_out", "terminal_bg"),
    ("code text", "text", "code_bg"),
)
PLACEHOLDER_PDF = re.compile(r"^\s*(?:<[^<>]+>\s*)+(?:[\w./-]+(?:\s+[\w./-]+)*)?\s*$")


def sh(args, timeout=120):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def norm(s):
    return " ".join(unicodedata.normalize("NFC", str(s)).split())


def relative_luminance(rgb):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg):
    a, b = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return round((hi + 0.05) / (lo + 0.05), 2)


def rgb(hex_value):
    h = hex_value.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def load_json(path):
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data if isinstance(data, list) else data.get("blocks", [])


def page_texts(pdf, n_pages):
    text = sh(["pdftotext", "-layout", str(pdf), "-"]).stdout
    pages = text.split("\f")
    while pages and not pages[-1].strip() and len(pages) > n_pages:
        pages.pop()
    return (pages + [""] * n_pages)[:n_pages]


def pdf_pages(pdf):
    out = sh(["pdfinfo", str(pdf)]).stdout
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    return int(m.group(1)) if m else 0


def check_outline(pdf, source, n_pages, *, source_text=None, expected=None):
    try:
        from pypdf import PdfReader
    except ImportError:
        return {"ok": True, "skipped": "pypdf unavailable"}
    reader = PdfReader(str(pdf))
    flat = []
    def walk(items, depth=0, parent=None):
        prev = None
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1, prev if prev is not None else parent)
                continue
            idx = len(flat)
            try:
                page = reader.get_destination_page_number(item) + 1
            except Exception:
                page = None
            flat.append({"title": norm(plain_title(str(item.title))), "depth": depth,
                         "parent": parent, "page": page})
            prev = idx
    walk(reader.outline)
    if expected is None and source_text is None and not source:
        return {"ok": True, "skipped": "requires --source", "bookmarks": len(flat)}
    if expected is None:
        md = source_text if source_text is not None else Path(source).read_text(encoding="utf-8")
        expected = stages.source_outline(md)
    problems, first_diff = [], None
    if len(flat) != len(expected):
        problems.append(f"bookmark count {len(flat)} != outline {len(expected)}")
    for i, (got, exp) in enumerate(zip(flat, expected)):
        want = {"title": norm(plain_title(exp["title"])), "depth": exp["level"] - 1,
                "parent": exp["parent"]}
        for key in ("title", "depth", "parent"):
            if got[key] != want[key]:
                first_diff = first_diff or {"index": i, "field": key, "got": got[key], "expected": want[key]}
                problems.append(f"bookmark[{i}] {key}: {got[key]!r} != {want[key]!r}")
                break
        if not isinstance(got["page"], int) or not 1 <= got["page"] <= n_pages:
            problems.append(f"bookmark[{i}] invalid destination page {got['page']!r}")
    # Internal navigation links must reach every bookmark destination page.
    named = reader.named_destinations
    internal, internal_pages, external = 0, set(), set()
    for page in reader.pages:
        for annot in page.get("/Annots") or []:
            obj = annot.get_object()
            if obj.get("/Subtype") != "/Link":
                continue
            action = obj.get("/A")
            if action and action.get("/URI"):
                external.add(str(action["/URI"]))
                continue
            internal += 1
            dest = action.get("/D") if action else obj.get("/Dest")
            if dest is not None and str(dest) in named:
                internal_pages.add(reader.get_destination_page_number(named[str(dest)]) + 1)
    bookmarks = {item["page"] for item in flat if isinstance(item["page"], int)}
    missing_links = sorted(bookmarks - internal_pages)
    if missing_links:
        problems.append(f"bookmark destination pages without internal link: {missing_links[:10]}")
    bad_uri = sorted(u for u in external if not re.match(r"^https?://", u))
    if bad_uri:
        problems.append(f"non-http(s) external URIs: {bad_uri[:5]}")
    return {"ok": not problems, "bookmarks": len(flat), "outline": len(expected),
            "internal_links": internal, "external_links": len(external),
            "first_difference": first_diff, "problems": problems[:20]}


def check_localization(pdf_text, blocks, lang, source):
    if not lang:
        sample = Path(source).read_text(encoding="utf-8") if source else pdf_text
        lang = "vi" if len(schema._VI.findall(unicodedata.normalize("NFC", sample))) >= 5 else "en"
    expected = LABELS.get(lang, LABELS["en"])["marker"]
    problems = []
    if lang == "vi":
        if "AI-generated" in pdf_text:
            problems.append("English/mixed provenance marker 'AI-generated' in Vietnamese lesson")
        if "AI-generated, chưa kiểm chứng" in pdf_text:
            problems.append("mixed-language marker 'AI-generated, chưa kiểm chứng'")
    else:
        if "Do AI tạo" in pdf_text:
            problems.append("Vietnamese provenance marker in English lesson")
        if "AI-generated, chưa kiểm chứng" in pdf_text:
            problems.append("mixed-language marker 'AI-generated, chưa kiểm chứng'")
    count = pdf_text.count(expected)
    if blocks is not None:
        non_source = sum(1 for b in blocks if isinstance(b, dict) and b.get("provenance") != "source")
        if count < non_source:
            problems.append(f"expected at least {non_source} localized markers, found {count}")
    return {"ok": not problems, "language": lang, "expected_marker": expected,
            "marker_count": count, "problems": problems}


def _dash_strings(blocks, source):
    strings = []
    if blocks:
        for b in blocks:
            if not isinstance(b, dict):
                continue
            for key in ("title", "caption"):
                if isinstance(b.get(key), str):
                    strings.append(b[key])
            if b.get("type") == "table":
                strings.append(" ".join(str(x) for x in b.get("header", [])))
                strings.extend(str(x) for row in b.get("rows", []) if isinstance(row, list) for x in row)
    elif source:
        md = Path(source).read_text(encoding="utf-8")
        strings = [md]
    tokens = set()
    for text in strings:
        tokens.update(re.findall(r"--[A-Za-z][A-Za-z0-9_-]*", text))
    return sorted(tokens)


def check_dashes(pdf_text, blocks, source):
    if not blocks and not source:
        return {"ok": True, "skipped": "requires --blocks or --source"}
    tokens = _dash_strings(blocks, source)
    problems = []
    for token in tokens:
        for dash in ("–", "—"):  # en dash, em dash
            variant = dash + token[2:]
            if variant in pdf_text:
                problems.append({"source_token": token, "rendered": variant})
                break
    return {"ok": not problems, "tokens_checked": len(tokens), "problems": problems[:20]}


def _identifier_candidates(blocks, source):
    texts = []
    if blocks:
        for b in blocks:
            if not isinstance(b, dict):
                continue
            for key in ("title", "caption"):
                if isinstance(b.get(key), str):
                    texts.append(b[key])
            if b.get("type") == "table":
                texts.extend(str(x) for x in b.get("header", []))
                texts.extend(str(x) for row in b.get("rows", []) if isinstance(row, list) for x in row)
    elif source:
        texts = re.findall(r"`([^`]+)`", Path(source).read_text(encoding="utf-8"))
    tokens = set()
    for text in texts:
        for tok in re.findall(r"[A-Za-z_][A-Za-z0-9]*(?:[._/][A-Za-z0-9_]+)+", text):
            if len(tok) < 9:
                continue
            # URLs are links, not identifiers; \url wraps them safely at any character.
            if re.match(r"^(?:https?://|www\.)", tok, re.I) or re.match(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+/", tok, re.I):
                continue
            tokens.add(tok)
    return sorted(tokens)


def check_identifier_splits(pages, raw_pages, blocks, source):
    if not blocks and not source:
        return {"ok": True, "skipped": "requires --blocks or --source"}
    candidates = _identifier_candidates(blocks, source)
    problems = []
    for token in candidates:
        found = False
        for k in range(1, len(token)):
            # Legal breaks are adjacent to one of the allowed separator boundaries.
            if token[k - 1] in "_./" or token[k] in "_./":
                continue
            left, right = token[:k], token[k:]
            if len(left) < 3 or len(right) < 3:
                continue
            pattern = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(left) + r"\s{1,40}" + re.escape(right) + r"(?![A-Za-z0-9_])")
            for page_no, texts in enumerate(zip(pages, raw_pages), 1):
                for text in texts:
                    m = pattern.search(text)
                    if m:
                        problems.append({"identifier": token, "page": page_no,
                                         "split": norm(m.group(0))[:80]})
                        found = True
                        break
                if found:
                    break
            if found:
                break
    return {"ok": not problems, "identifiers_checked": len(candidates), "problems": problems[:20]}


def check_placeholders(pages, blocks):
    if blocks is not None:
        bad = []
        for b in blocks:
            if isinstance(b, dict) and b.get("type") == "terminal" and b.get("provenance") != "source" \
                    and schema.has_placeholder_lines(b.get("output", "")):
                bad.append(b.get("id"))
        return {"ok": not bad, "placeholder_blocks": bad}
    bad_pages = []
    for page_no, text in enumerate(pages, 1):
        run = 0
        for line in text.splitlines():
            if PLACEHOLDER_PDF.match(line):
                run += 1
            else:
                if run:
                    bad_pages.append(page_no)
                    break
                run = 0
        else:
            if run:
                bad_pages.append(page_no)
    return {"ok": not bad_pages, "pages_with_placeholder_templates": sorted(set(bad_pages))}


def check_no_output_claims(pages, blocks, lang):
    labels = LABELS.get(lang or "vi", LABELS["en"])
    out_label, in_label, no_out = norm(labels["output"]), norm(labels["input"]), norm(labels["no_output"])
    panels = []
    for page_no, text in enumerate(pages, 1):
        lines = [norm(line) for line in text.splitlines()]
        for idx, line in enumerate(lines):
            if line != no_out:
                continue
            j = idx - 1
            while j >= 0 and not lines[j]:
                j -= 1
            if j < 0 or lines[j] != out_label:
                continue
            k = j - 1
            while k >= 0 and lines[k] != in_label and not lines[k].startswith(in_label + " ·"):
                k -= 1
            if k < 0:
                continue
            command_lines = []
            for raw in (lines[pos] for pos in range(k + 1, j) if lines[pos]):
                if command_lines and re.match(r"^[,;:]?\s*(?:→|↪)\s*", raw):
                    command_lines[-1] += " " + re.sub(r"^[,;:]?\s*(?:→|↪)\s*", "", raw)
                else:
                    command_lines.append(raw)
            command = "\n".join(command_lines)
            panels.append({"page": page_no, "command": command})
    false_panels = [panel for panel in panels
                    if not schema.is_silent_on_success(panel["command"])]
    problems = [{"page": p["page"], "command": p["command"][:80]} for p in false_panels]
    return {"ok": not problems, "no_output_panels": len(panels),
            "false_no_output_claims": len(false_panels), "problems": problems[:20]}


def check_no_output_error_context(pages, lang):
    labels = LABELS.get(lang or "vi", LABELS["en"])
    out_label, in_label, no_out = norm(labels["output"]), norm(labels["input"]), norm(labels["no_output"])
    boundaries = {norm(labels[k]) for k in ("input", "output", "illustrative", "unknown_output", "no_output")}
    boundary_re = re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+\S|(?:Phần mở rộng|Phụ lục|[A-H])\.\s+\S|(?:sh|bash|zsh|gdb|pwsh|powershell|cmd))$")
    problems = []
    for page_no, text in enumerate(pages, 1):
        lines = [norm(line) for line in text.splitlines()]
        for idx, line in enumerate(lines):
            if line != no_out:
                continue
            j = idx - 1
            while j >= 0 and not lines[j]:
                j -= 1
            if j < 0 or lines[j] != out_label:
                continue
            prose, started = [], False
            for nxt in lines[idx + 1:]:
                if not nxt:
                    if started:
                        break
                    continue
                if nxt in boundaries or boundary_re.match(nxt) or nxt.startswith(norm(labels["illustrative"])):
                    break
                prose.append(nxt)
                started = True
                if len(prose) >= 8:
                    break
            after = "\n".join(prose)
            m = schema._FAILURE_CONTEXT.search(norm(after))
            if m:
                problems.append({"page": page_no, "phrase": m.group(0),
                                 "context": norm(after)[:120]})
    return {"ok": not problems, "problems": problems[:20]}


def check_orphan_output_labels(pdf, lang):
    labels = LABELS.get(lang or "vi", LABELS["en"])
    output_label = norm(labels["output"])
    illustrative = norm(labels["illustrative"])
    xml = sh(["pdftotext", "-bbox-layout", str(pdf), "-"]).stdout
    parsed = re.findall(r'<page width="[\d.]+" height="([\d.]+)">(.*?)</page>', xml, re.S)
    problems = []
    for page_no, (height, body) in enumerate(parsed, 1):
        h = float(height)
        lines = []
        for m in re.finditer(r'<line xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</line>', body, re.S):
            text = norm(" ".join(re.findall(r"<word[^>]*>([^<]*)</word>", m.group(3))))
            if text and 0.07 * h <= float(m.group(1)) <= 0.93 * h:
                lines.append((float(m.group(1)), text))
        lines.sort(key=lambda item: item[0])
        label_texts = {output_label, norm(labels["input"]), illustrative}
        for idx, (_, text) in enumerate(lines):
            if text == output_label or text.startswith(illustrative):
                following = len(lines) - idx - 1
                orphan = following == 0
                if following == 1:
                    nxt = lines[idx + 1][1]
                    orphan = nxt in label_texts or bool(re.match(
                        r"^(?:\d+(?:\.\d+)*\.?\s+\S|(?:Phần mở rộng|Phụ lục|[A-H])\.\s+\S)", nxt))
                if orphan:
                    problems.append({"page": page_no, "label": text[:70],
                                     "following_lines": following})
    return {"ok": not problems, "problems": problems[:20]}


def _prose_identifiers(blocks, source):
    candidates = set()
    texts = []
    if blocks:
        for b in blocks:
            if not isinstance(b, dict):
                continue
            if b.get("type") in ("theory", "note") and isinstance(b.get("text"), str):
                texts.append(b["text"])
    elif source:
        md = Path(source).read_text(encoding="utf-8")
        fence = False
        for line in md.splitlines():
            stripped = line.strip()
            if re.match(r"^(?:```|~~~)", stripped):
                fence = not fence
                continue
            if not fence and not (stripped.startswith("|") and stripped.endswith("|")):
                texts.append(line)
    for text in texts:
        for tok in re.findall(r"(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9]*(?:[._/][A-Za-z0-9_]+)+)", text):
            if len(tok) < 8:
                continue
            if re.match(r"^(?:https?://|www\.)", tok, re.I) or re.match(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+/", tok, re.I):
                continue
            candidates.add(tok)
    if blocks:
        nonprose = []
        for b in blocks:
            if not isinstance(b, dict) or b.get("type") in ("theory", "note"):
                continue
            for key in ("text", "input", "output", "title", "caption"):
                if isinstance(b.get(key), str):
                    nonprose.append(b[key])
            if b.get("type") == "table":
                nonprose.extend(str(x) for x in b.get("header", []))
                nonprose.extend(str(x) for row in b.get("rows", []) if isinstance(row, list) for x in row)
        blob = "\n".join(nonprose)
        candidates = {tok for tok in candidates if tok not in blob}
    return sorted(candidates)


def check_prose_identifier_splits(pages, raw_pages, blocks, source):
    if not blocks and not source:
        return {"ok": True, "skipped": "requires --blocks or --source"}
    candidates = _prose_identifiers(blocks, source)
    problems = []
    for token in candidates:
        found = False
        for k in range(1, len(token)):
            left, right = token[:k], token[k:]
            if len(left) < 3 or len(right) < 3:
                continue
            pattern = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(left) + r"\s{1,40}" + re.escape(right) + r"(?![A-Za-z0-9_])")
            for page_no, texts in enumerate(zip(pages, raw_pages), 1):
                for text in texts:
                    m = pattern.search(text)
                    if m:
                        problems.append({"identifier": token, "page": page_no,
                                         "split": norm(m.group(0))[:80]})
                        found = True
                        break
                if found:
                    break
            if found:
                break
    return {"ok": not problems, "prose_identifiers_checked": len(candidates), "problems": problems[:20]}


DANGLING_OS_PHRASE = re.compile(
    r"(?i)\b(?:hai|cả\s+hai|both|two)\s+(?:đường\s+dẫn|ví\s+dụ|biến\s+thể|paths?|variants?|examples?|OS\s+commands?|shell\s+commands?)\b")


def check_dangling_os_prose(pages, blocks, source):
    if not source:
        return {"ok": True, "skipped": "requires --source"}
    md = Path(source).read_text(encoding="utf-8")
    source_has_nonlinux = bool(schema._NON_LINUX_CMD.search(md))
    if blocks is not None:
        has_nonlinux_block = any(
            isinstance(b, dict) and b.get("type") == "terminal" and schema.is_non_linux_terminal(b)
            for b in blocks)
        sibling_dropped = source_has_nonlinux and not has_nonlinux_block
    else:
        sibling_dropped = source_has_nonlinux and not schema._NON_LINUX_CMD.search("\n".join(pages))
    problems = []
    if sibling_dropped:
        for page_no, text in enumerate(pages, 1):
            for m in DANGLING_OS_PHRASE.finditer(norm(text)):
                problems.append({"page": page_no, "phrase": m.group(0)})
    return {"ok": not problems, "sibling_variant_dropped": sibling_dropped, "problems": problems[:20]}


def check_markdown_links(pages, blocks, source, raw_pages=None):
    """Links must render as text/hyperlinks: no literal [label](url) in the PDF,
    and every source URL must be visibly present (allows line wrapping; uses
    raw column extraction when available so table columns do not interleave)."""
    if not source:
        return {"ok": True, "skipped": "requires --source"}
    md = Path(source).read_text(encoding="utf-8")
    urls = schema.extract_urls(md)
    problems = []
    for page_no, text in enumerate(pages, 1):
        for m in re.finditer(r"\[[^\]]+\]\([^)]+\)", text):
            problems.append({"page": page_no, "literal": norm(m.group(0))[:100]})
    full_text = "\n".join(raw_pages) if raw_pages is not None else "\n".join(pages)
    compact = re.sub(r"\s+", "", full_text)
    missing = [url for url in urls if re.sub(r"\s+", "", url) not in compact]
    for url in missing:
        problems.append({"missing_url": url})
    return {"ok": not problems, "source_urls": len(urls),
            "urls_missing": len(missing), "problems": problems[:20]}


def check_summary_boxes(pages, blocks, lang, summary=None):
    """Report chapter summary boxes; verify each rendered summary block appears.
    Extracted titles may be indented; kept/dropped counts use blocks plus
    summary.json warnings."""
    labels = LABELS.get(lang or "vi", LABELS["en"])
    title = norm(labels["summary"])
    full = "\n".join(pages)
    rendered = len(re.findall(r"(?m)^\s*" + re.escape(title) + r"(?:\s*·|\s*$)", full))
    warnings = summary.get("warnings", []) if isinstance(summary, dict) else (summary or [])
    drop_reasons = [w for w in warnings if isinstance(w, str)
                    and re.match(r"^summary block .+ dropped:", w)]
    base = {"ok": True, "report_only": True, "summary_boxes": rendered,
            "summary_dropped": len(drop_reasons),
            "summary_drop_reasons": drop_reasons[:20]}
    if blocks is None:
        return dict(base, summary_kept=None, skipped="requires --blocks")
    summaries = [b for b in blocks if isinstance(b, dict) and b.get("type") == "note"
                 and b.get("role") == "summary"]
    problems = [] if rendered >= len(summaries) else [{
        "expected_boxes": len(summaries), "rendered_boxes": rendered}]
    return dict(base, ok=not problems, summary_kept=len(summaries),
                summary_blocks=len(summaries), problems=problems)


def _line_has_collapsed_markers(line):
    markers = [(m.group(1), m.start()) for m in
               re.finditer(r"(?<!\S)(\d+[.)]|•)\s+\S", line)]
    for (left, _), (right, _) in zip(markers, markers[1:]):
        if left == "•" and right == "•":
            return True
        if left != "•" and right != "•" and left[-1] == right[-1]:
            try:
                if int(right[:-1]) == int(left[:-1]) + 1:
                    return True
            except ValueError:
                pass
    return False


def check_collapsed_lists(pages, blocks):
    """No numbered/bulleted sequence may stay collapsed on one PDF line."""
    problems = []
    occurrence = {}
    for text in pages:
        for line in {norm(ln) for ln in text.splitlines() if norm(ln)}:
            occurrence[line] = occurrence.get(line, 0) + 1
    for page_no, text in enumerate(pages, 1):
        for line in text.splitlines():
            line_norm = norm(line)
            if occurrence.get(line_norm, 0) >= 3:
                continue  # running header repeated across chapter pages
            if _line_has_collapsed_markers(line_norm):
                problems.append({"page": page_no, "line": line_norm[:120]})
    collapsed = 0
    if blocks:
        for b in blocks:
            if isinstance(b, dict) and b.get("type") in ("theory", "note") and isinstance(b.get("text"), str):
                if any(_line_has_collapsed_markers(norm(line)) for line in b["text"].splitlines()):
                    collapsed += 1
    return {"ok": not problems, "collapsed_blocks_recovered": collapsed,
            "problems": problems[:20]}


def check_missing_glyphs(pdf_text):
    problems = []
    if "\ufffd" in pdf_text:
        problems.append("replacement character U+FFFD in extracted text")
    bad = sorted({c for c in pdf_text if ord(c) < 32 and c not in "\n\r\t\f"})
    if bad:
        problems.append(f"control characters in extracted text: {[hex(ord(c)) for c in bad]}")
    return {"ok": not problems, "problems": problems}


def check_fonts(pdf, lang):
    out = sh(["pdffonts", str(pdf)]).stdout
    problems, fonts, winansi = [], [], []
    for line in out.splitlines()[2:]:
        cols = line.split()
        if len(cols) < 8:
            continue
        name = cols[0]
        encoding = cols[-6]
        emb, sub, uni = cols[-5], cols[-4], cols[-3]
        fonts.append({"name": name, "type": " ".join(cols[1:-6]), "encoding": encoding,
                      "embedded": emb == "yes", "unicode": uni == "yes"})
        if emb != "yes":
            problems.append(f"font not embedded: {name}")
        if "WinAnsi" in encoding:
            winansi.append(name)
            if uni != "yes":
                problems.append(f"WinAnsi font lacks a Unicode map: {name}")
    winansi_vietnamese = []
    if winansi:
        try:
            from pypdf import PdfReader
            reader = PdfReader(str(pdf))
            seen = set()
            def scan_resources(resources):
                res = resources.get_object() if hasattr(resources, "get_object") else resources
                for key, value in (res.get("/Font") or {}).items():
                    font = value.get_object()
                    name = str(font.get("/BaseFont"))
                    encoding = str(font.get("/Encoding"))
                    if "WinAnsi" not in encoding or (name, encoding) in seen:
                        continue
                    seen.add((name, encoding))
                    cmap = font.get("/ToUnicode")
                    if not cmap:
                        continue
                    try:
                        data = cmap.get_object().get_data().decode("latin-1", "ignore")
                    except Exception:
                        continue
                    dst = []
                    for m in re.finditer(r"<[0-9A-Fa-f]+>\s*<([0-9A-Fa-f]{2,})>", data):
                        try:
                            dst.append(int(m.group(1), 16))
                        except ValueError:
                            pass
                    def vi_outside_latin1(cp):
                        # WinAnsi itself covers Latin-1; flag Vietnamese glyphs only it cannot encode.
                        return (chr(cp) in "ăĂđĐơƠưƯ") or (0x1EA0 <= cp <= 0x1EF9) or (0x0300 <= cp <= 0x036F)
                    vi = sorted({chr(cp) for cp in dst if vi_outside_latin1(cp)})
                    if vi:
                        winansi_vietnamese.append({"font": name, "characters": "".join(vi)[:30]})
                for _, value in (res.get("/XObject") or {}).items():
                    xobj = value.get_object()
                    if xobj.get("/Resources"):
                        scan_resources(xobj["/Resources"])
            for page in reader.pages:
                if page.get("/Resources"):
                    scan_resources(page["/Resources"])
        except ImportError:
            return {"ok": not problems, "fonts": len(fonts), "winansi_fonts": len(winansi),
                    "winansi_vietnamese": [], "skipped_winansi_unicode": "pypdf unavailable",
                    "problems": problems}
    for item in winansi_vietnamese:
        problems.append(f"WinAnsi font maps Vietnamese text: {item['font']} ({item['characters']})")
    return {"ok": not problems, "fonts": len(fonts), "winansi_fonts": len(winansi),
            "winansi_vietnamese": winansi_vietnamese, "problems": problems}


def check_orphans(pdf, source, pages):
    xml = sh(["pdftotext", "-bbox-layout", str(pdf), "-"]).stdout
    parsed = re.findall(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', xml, re.S)
    titles = set()
    if source:
        for h in stages.source_outline(Path(source).read_text(encoding="utf-8")):
            titles.add(norm(plain_title(h["title"])))
    heading_re = re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+\S|(?:Phần mở rộng|Phụ lục|[A-H])\.\s+\S)")
    problems = []
    for page_no, (width, height, body) in enumerate(parsed, 1):
        h = float(height)
        lines = []
        for m in re.finditer(r'<line xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">(.*?)</line>', body, re.S):
            y_min, y_max, inner = float(m.group(1)), float(m.group(2)), m.group(3)
            text = norm(" ".join(re.findall(r"<word[^>]*>([^<]*)</word>", inner)))
            if text and 0.07 * h <= y_min <= 0.93 * h:
                lines.append((y_min, text))
        if not lines:
            continue
        _, last = max(lines, key=lambda item: item[0])
        if re.search(r"(?:\.\s*){4,}\d+\s*$", last):
            continue  # TOC entry with dotted leader, not a body heading
        if last in titles or heading_re.match(last):
            problems.append({"page": page_no, "last_line": last})
    return {"ok": not problems, "problems": problems}


def _source_prose_by_section(md_text):
    source = {}
    order = []
    current = None
    fence = False
    for line in md_text.splitlines():
        stripped = line.strip()
        if re.match(r"^(?:```|~~~)", stripped):
            fence = not fence
            continue
        if fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            title = m.group(2).strip()
            if len(m.group(1)) <= 2 and current is None or len(m.group(1)) <= 2:
                if title not in source:
                    source[title] = 0
                    order.append(title)
                current = title
            continue
        if current is None or not stripped:
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            continue
        if re.match(r"^[-|: ]+$", stripped) or stripped.startswith("!["):
            continue
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", stripped)
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
        text = re.sub(r"`([^`]*)`", r"\1", text)
        text = re.sub(r"^(?:[-*]|\d+\.)\s+", "", text)
        source[current] += len(re.findall(r"\S+", text))
    return source, order


def check_length(pdf, source, blocks, cfg=None, *, source_text=None):
    """Report-only prose ratio metric (never fails the audit)."""
    if (not source and source_text is None) or blocks is None:
        return {"ok": True, "report_only": True, "skipped": "requires --source and --blocks"}
    md_text = source_text if source_text is not None else Path(source).read_text(encoding="utf-8")
    source_words, order = _source_prose_by_section(md_text)
    outline = stages.source_outline(md_text)
    title_to_top, current_top = {}, None
    for node in outline:
        if node["level"] <= 2:
            current_top = node["title"]
        title_to_top[node["title"]] = current_top
    output_words = {title: 0 for title in order}
    current = order[0] if order else None
    for b in blocks:
        if not isinstance(b, dict):
            continue
        title = b.get("title")
        if isinstance(title, str) and title in title_to_top:
            current = title_to_top[title]
        if b.get("type") in ("theory", "note") and isinstance(b.get("text"), str):
            text = re.sub(r"`([^`]*)`", r"\1", b["text"])
            output_words[current] = output_words.get(current, 0) + len(re.findall(r"\S+", text))
    sections = []
    total_src = total_out = 0
    for title in order:
        src = source_words[title]
        out = output_words.get(title, 0)
        if src < 20:
            continue
        ratio = round(out / src, 3)
        total_src += src
        total_out += out
        sections.append({"section": title, "source_words": src, "output_words": out, "ratio": ratio})
    return {"ok": True, "report_only": True,
            "total_ratio": round(total_out / total_src, 3) if total_src else 0,
            "sections": sections, "problems": []}


def check_dangling_lead_ins(pages, blocks, source):
    if blocks is None:
        return {"ok": True, "skipped": "requires --blocks"}
    warnings = schema.lead_in_warnings(blocks)
    return {"ok": not warnings, "problems": warnings[:20]}


def check_contrast(pdf, cfg, pages, n_pages):
    colors = dict(DEFAULT_COLORS)
    colors.update(cfg.get("render", {}).get("colors", {}))
    declared = {}
    problems = []
    for label, fg_key, bg_key in WCAG_PAIRS:
        ratio = contrast(rgb(colors[fg_key]), rgb(colors[bg_key]))
        declared[label] = {"fg": colors[fg_key], "bg": colors[bg_key], "ratio": ratio}
        if ratio < MIN_CONTRAST:
            problems.append(f"{label} declared contrast {ratio} < {MIN_CONTRAST}")
    terminal_bg, code_bg = rgb(colors["terminal_bg"]), rgb(colors["code_bg"])
    fg_by_bg = {"terminal_bg": [rgb(colors["terminal_cmd"]), rgb(colors["terminal_out"])],
                "code_bg": [rgb(colors["text"])]}
    near = lambda a, b: all(abs(x - y) <= 8 for x, y in zip(a, b))
    page_stats, continuation_problems = [], []
    try:
        from PIL import Image
    except ImportError:
        return {"ok": not problems, "declared": declared, "minimum": MIN_CONTRAST,
                "problems": problems, "skipped_sampling": "Pillow unavailable"}
    with tempfile.TemporaryDirectory() as directory:
        prefix = Path(directory) / "page"
        r = sh(["pdftoppm", "-r", "60", "-png", str(pdf), str(prefix)], timeout=180)
        if r.returncode != 0:
            return {"ok": False, "declared": declared, "minimum": MIN_CONTRAST,
                    "problems": [f"pdftoppm failed: {r.stderr.strip()[:120]}"]}
        files = sorted(prefix.parent.glob("page-*.png"), key=lambda p: int(p.stem.rsplit("-", 1)[-1]))
        previous_region = False
        for page_no, path in enumerate(files, 1):
            img = Image.open(path).convert("RGB")
            color_counts = img.getcolors(maxcolors=2_000_000) or []
            counts = {"terminal_bg": 0, "code_bg": 0}
            dominant = {}
            for expected_name, expected_rgb in (("terminal_bg", terminal_bg), ("code_bg", code_bg)):
                best = (0, None)
                for count, color in color_counts:
                    if near(color, expected_rgb):
                        counts[expected_name] += count
                        if count > best[0]:
                            best = (count, color)
                if best[1] is not None:
                    dominant[expected_name] = best[1]
            stats = {"page": page_no, **counts}
            if counts["terminal_bg"] >= 30 or counts["code_bg"] >= 30:
                for bg_name, fgs in fg_by_bg.items():
                    bg_color = dominant.get(bg_name)
                    if not bg_color:
                        continue
                    for fg in fgs:
                        ratio = contrast(fg, bg_color)
                        stats.setdefault("contrast", []).append(ratio)
                        if ratio < MIN_CONTRAST:
                            problems.append(f"page {page_no} {bg_name} contrast {ratio} < {MIN_CONTRAST}")
            page_stats.append(stats)
            has_region = counts["terminal_bg"] >= 30 or counts["code_bg"] >= 30
            if page_no <= len(pages) and re.search(r"\(tiếp theo\)|\(continued\)", pages[page_no - 1] or ""):
                if previous_region and not has_region:
                    continuation_problems.append(page_no)
            previous_region = has_region
    for page_no in continuation_problems:
        problems.append(f"continuation page {page_no} lacks sampled terminal/code region")
    terminal_pages = [s["page"] for s in page_stats if s["terminal_bg"] >= 30]
    code_pages = [s["page"] for s in page_stats if s["code_bg"] >= 30]
    sampled = [r for s in page_stats for r in s.get("contrast", [])]
    return {"ok": not problems, "declared": declared, "minimum": MIN_CONTRAST,
            "terminal_pages": terminal_pages, "code_pages": code_pages,
            "min_sampled_ratio": min(sampled) if sampled else None,
            "continuation_failures": continuation_problems, "problems": problems[:30]}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Deterministic StudyForge PDF quality audit")
    parser.add_argument("pdf")
    parser.add_argument("--blocks")
    parser.add_argument("--source")
    parser.add_argument("--summary", help="summary.json path (default: sibling of --blocks or PDF)")
    parser.add_argument("--lang", choices=("vi", "en"))
    parser.add_argument("--config", default=str(ROOT / "config.toml"))
    args = parser.parse_args(argv)
    pdf = Path(args.pdf)
    blocks = load_json(args.blocks)
    summary_path = Path(args.summary) if args.summary else None
    if summary_path is None:
        candidates = [Path(args.blocks).with_name("summary.json") if args.blocks else None,
                      pdf.with_name("summary.json")]
        summary_path = next((p for p in candidates if p is not None and p.is_file()), None)
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path and summary_path.is_file() else None
    except (OSError, ValueError):
        summary = None
    cfg = tomllib.loads(Path(args.config).read_text(encoding="utf-8"))
    n_pages = pdf_pages(pdf)
    pages = page_texts(pdf, n_pages)
    raw_pages = sh(["pdftotext", "-raw", str(pdf), "-"]).stdout.split("\f")[:n_pages]
    raw_pages += [""] * (n_pages - len(raw_pages))
    full_text = "\n".join(pages)
    lang = args.lang
    if not lang:
        sample = Path(args.source).read_text(encoding="utf-8") if args.source else full_text
        lang = "vi" if len(schema._VI.findall(unicodedata.normalize("NFC", sample))) >= 5 else "en"
    checks = {
        "outline": check_outline(pdf, args.source, n_pages),
        "localization": check_localization(full_text, blocks, lang, args.source),
        "dash_ligatures": check_dashes(full_text, blocks, args.source),
        "identifier_splits": check_identifier_splits(pages, raw_pages, blocks, args.source),
        "prose_identifier_splits": check_prose_identifier_splits(pages, raw_pages, blocks, args.source),
        "placeholders": check_placeholders(pages, blocks),
        "no_output_claims": check_no_output_claims(pages, blocks, lang),
        "no_output_error_context": check_no_output_error_context(pages, lang),
        "orphan_output_labels": check_orphan_output_labels(pdf, lang),
        "missing_glyphs": check_missing_glyphs(full_text),
        "fonts": check_fonts(pdf, lang),
        "orphan_headings": check_orphans(pdf, args.source, pages),
        "dangling_os_prose": check_dangling_os_prose(pages, blocks, args.source),
        "dangling_lead_ins": check_dangling_lead_ins(pages, blocks, args.source),
        "markdown_links": check_markdown_links(pages, blocks, args.source, raw_pages),
        "summary_boxes": check_summary_boxes(pages, blocks, lang, summary),
        "collapsed_lists": check_collapsed_lists(pages, blocks),
        "length": check_length(pdf, args.source, blocks, cfg),
        "contrast": check_contrast(pdf, cfg, pages, n_pages),
    }
    failures = [name for name, result in checks.items() if not result.get("ok")]
    report = {"pdf": str(pdf), "pages": n_pages, "passed": not failures,
              "failures": failures, "checks": checks}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
