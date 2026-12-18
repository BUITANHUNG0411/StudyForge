"""Compact Read-view quality report (Qt-free), reusing pipeline.pdf_audit logic.

The report is written as quality.json next to the PDF after a render and cached
for earlier PDFs that have no report yet. The UI reads it off the UI thread.
"""
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path

from pipeline import pdf_audit, schema
from render.latex import LABELS

QUALITY_FILE = "quality.json"
QUALITY_VERSION = 2
MARKERS = tuple(dict.fromkeys(label["marker"] for label in LABELS.values()))


def _read_json(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data


def _read_blocks(pdf):
    data = _read_json(pdf.with_name("blocks.json"))
    if isinstance(data, dict):
        blocks = data.get("blocks")
        return blocks if isinstance(blocks, list) else None
    return data if isinstance(data, list) else None


def _summary_warnings(summary):
    if not isinstance(summary, dict):
        return []
    out = []
    for key in ("warnings", "lead_in_warnings"):
        values = summary.get(key)
        if not isinstance(values, list):
            continue
        for value in values:
            text = str(value).strip()
            if text and text not in out:
                out.append(text)
    return out


def _latex_errors(pdf, summary):
    if isinstance(summary, dict):
        value = summary.get("latex_errors")
        if isinstance(value, list):
            return len(value)
        if isinstance(value, int) and not isinstance(value, bool):
            return max(0, value)
        value = summary.get("latex_error_count")
        if isinstance(value, int) and not isinstance(value, bool):
            return max(0, value)
    log = pdf.with_name("logs") / "latexmk.log"
    try:
        if log.is_file():
            return sum(1 for line in log.read_text(encoding="utf-8", errors="ignore").splitlines()
                       if line.lstrip().startswith("!"))
    except OSError:
        pass
    return 0


def _outline_from_blocks(blocks):
    nodes, stack = [], []
    for block in blocks or []:
        if not isinstance(block, dict) or block.get("type") != "heading":
            continue
        title = block.get("title")
        level = block.get("level")
        if not isinstance(title, str) or not title.strip():
            continue
        if not isinstance(level, int) or isinstance(level, bool) or not 1 <= level <= 6:
            return None
        while stack and nodes[stack[-1]]["level"] >= level:
            stack.pop()
        index = len(nodes)
        nodes.append({"index": index, "key": f"h{index}", "title": title.strip(),
                      "level": level, "parent": stack[-1] if stack else None})
        stack.append(index)
    return nodes or None


def _ai_markers(pages):
    total, found = 0, []
    for page_no, text in enumerate(pages, 1):
        text = unicodedata.normalize("NFKC", text or "")
        count = sum(text.count(marker) for marker in MARKERS)
        if count:
            total += count
            found.append(page_no)
    return total, found


def _language(source_text, pages):
    sample = source_text if isinstance(source_text, str) and source_text else "\n".join(pages)
    return "vi" if len(schema._VI.findall(unicodedata.normalize("NFC", sample))) >= 5 else "en"


def _diagram_caption(caption):
    text = " ".join(str(caption or "").split())
    return re.sub(r"\s*\([^()]*\)\s*$", "", text).strip()


def _diagram_contexts(blocks):
    """Map block ids and renderer blockNNNN ids to diagram caption/chapter."""
    contexts = {}
    chapter = ""
    for index, block in enumerate(blocks or []):
        if not isinstance(block, dict):
            continue
        if block.get("type") == "heading":
            title = block.get("title")
            if isinstance(title, str) and title.strip():
                chapter = title.strip()
        elif (isinstance(block.get("title"), str) and block.get("title").strip()
              and block.get("level") and not (block.get("type") == "note"
                                              and block.get("role") == "summary")):
            chapter = block["title"].strip()
        if block.get("type") != "diagram":
            continue
        context = {
            "caption": _diagram_caption(block.get("caption")),
            "chapter": chapter,
            "key": f"block{index:04d}",
        }
        block_id = block.get("id")
        if isinstance(block_id, str) and block_id:
            contexts[block_id] = context
        contexts[f"block{index:04d}"] = context
    return contexts


def _classify_items(warnings, blocks, latex_errors, toc_match, prose_ratio):
    """Split render warnings into reader-facing attention items and normal info."""
    contexts = _diagram_contexts(blocks)
    attention, info = [], []
    seen_diagrams = set()
    summary_dropped = 0
    summary_trimmed = 0
    for raw in warnings or []:
        text = str(raw or "").strip()
        if text.startswith("WARNING: "):
            text = text.removeprefix("WARNING: ")
        if not text:
            continue
        if text.startswith("missing or unusable asset:"):
            attention.append({"code": "asset_missing",
                              "path": text.split(":", 1)[1].strip()})
        elif text.startswith("summary block "):
            if " trimmed:" in text:
                summary_trimmed += 1
            elif " dropped:" in text:
                summary_dropped += 1
            else:
                attention.append({"code": "other_warning"})
        elif "diagram degraded to placeholder" in text:
            block_id = text.split(":", 1)[0].strip()
            context = contexts.get(block_id, {})
            key = context.get("key") or (
                f"caption:{context.get('caption')}|chapter:{context.get('chapter')}"
                if context.get("caption") or context.get("chapter") else "__diagram__")
            if key in seen_diagrams:
                continue
            seen_diagrams.add(key)
            attention.append({"code": "diagram_placeholder",
                              "caption": context.get("caption", ""),
                              "chapter": context.get("chapter", "")})
        elif "multiple lead-in clauses" in text:
            attention.append({"code": "lead_in_multiple"})
        elif "lead-in ends with" in text:
            attention.append({"code": "lead_in"})
        elif text.startswith("missing source URLs"):
            attention.append({"code": "missing_urls"})
        elif "converted" in text and "to UTF-8" in text:
            info.append({"code": "encoding_converted",
                         "file": text.split(":", 1)[0].strip()})
        elif "could not determine context window" in text:
            info.append({"code": "context_window"})
        elif "language check skipped" in text:
            info.append({"code": "language_check_skipped"})
        elif "restored from source (whitespace)" in text:
            info.append({"code": "code_restored"})
        elif "source could not be verified as unchanged" in text:
            info.append({"code": "source_unverified"})
        else:
            attention.append({"code": "other_warning"})
    if summary_dropped:
        info.insert(0, {"code": "summaries_skipped", "count": summary_dropped})
    if summary_trimmed:
        info.insert(1 if summary_dropped else 0,
                    {"code": "summaries_trimmed", "count": summary_trimmed})
    if toc_match is False:
        attention.append({"code": "outline_mismatch"})
    if latex_errors > 0:
        attention.append({"code": "latex_errors", "count": latex_errors})
    info.append({"code": "prose_ratio", "ratio": prose_ratio})
    return attention, info


def build_quality_report(pdf_path, *, source_text=None, blocks=None, summary=None,
                         warnings=None, latex_errors=None, lang=None):
    pdf = Path(pdf_path)
    if summary is None:
        summary = _read_json(pdf.with_name("summary.json"))
    if blocks is None:
        blocks = _read_blocks(pdf)
    if warnings is None:
        warnings = _summary_warnings(summary)
    elif isinstance(warnings, list):
        warnings = [str(item).strip() for item in warnings if str(item).strip()]
    else:
        warnings = []
    n_pages = pdf_audit.pdf_pages(pdf)
    pages = pdf_audit.page_texts(pdf, n_pages) if n_pages > 0 else []
    if lang is None:
        lang = _language(source_text, pages)

    basis = None
    expected = None
    if isinstance(source_text, str) and source_text.strip():
        basis = "source"
    else:
        derived = _outline_from_blocks(blocks)
        if derived is not None:
            basis = "blocks"
            expected = derived
    outline = pdf_audit.check_outline(
        pdf, None, n_pages,
        source_text=source_text if basis == "source" else None,
        expected=expected if basis == "blocks" else None)
    raw_entries = outline.get("bookmarks")
    toc_entries = raw_entries if isinstance(raw_entries, int) and not isinstance(raw_entries, bool) else None
    if basis is not None and not outline.get("skipped"):
        toc_match = bool(outline.get("ok"))
        toc_expected = outline.get("outline")
    else:
        toc_match, toc_expected, basis = None, None, None
    if outline.get("skipped") == "pypdf unavailable":
        toc_entries = None

    prose_ratio = None
    if blocks is not None and isinstance(source_text, str) and source_text.strip():
        length = pdf_audit.check_length(str(pdf), None, blocks, source_text=source_text)
        if isinstance(length.get("total_ratio"), (int, float)) and not isinstance(length.get("total_ratio"), bool):
            prose_ratio = float(length["total_ratio"])

    ai_parts, ai_pages = _ai_markers(pages)
    if latex_errors is None:
        latex_errors = _latex_errors(pdf, summary)
    try:
        latex_errors = max(0, int(latex_errors))
    except (TypeError, ValueError):
        latex_errors = 0
    attention, info = _classify_items(warnings, blocks, latex_errors, toc_match, prose_ratio)
    return {
        "version": QUALITY_VERSION,
        "available": True,
        "pages": n_pages,
        "toc_entries": toc_entries,
        "toc_expected": toc_expected,
        "toc_match": toc_match,
        "toc_basis": basis,
        "latex_errors": latex_errors,
        "ai_parts": ai_parts,
        "ai_pages": ai_pages,
        "attention": attention,
        "attention_count": len(attention),
        "info": info,
        "info_count": len(info),
        "warnings": list(warnings),
        "prose_ratio": prose_ratio,
        "prose_ratio_report_only": True,
        "language": lang,
    }


def _stamp(pdf, report):
    stat = Path(pdf).stat()
    stamped = dict(report)
    stamped.setdefault("version", QUALITY_VERSION)
    stamped["pdf"] = str(Path(pdf).resolve())
    stamped["pdf_size"] = stat.st_size
    stamped["pdf_mtime_ns"] = stat.st_mtime_ns
    return stamped


def write_quality_report(pdf_path, report=None, **kwargs):
    """Write quality.json next to the PDF atomically; returns the stamped report."""
    pdf = Path(pdf_path)
    if report is None:
        report = build_quality_report(pdf, **kwargs)
    stamped = _stamp(pdf, report)
    target = pdf.with_name(QUALITY_FILE)
    handle, temp_name = tempfile.mkstemp(prefix=".quality.", suffix=".tmp", dir=str(pdf.parent))
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(json.dumps(stamped, ensure_ascii=False, indent=1))
        os.replace(temp_name, target)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return stamped


def read_cached_quality(pdf_path):
    pdf = Path(pdf_path)
    report = _read_json(pdf.with_name(QUALITY_FILE))
    if not isinstance(report, dict) or report.get("version") != QUALITY_VERSION:
        return None
    if report.get("available") is not True:
        return None
    try:
        stat = pdf.stat()
    except OSError:
        return None
    if report.get("pdf_size") != stat.st_size or report.get("pdf_mtime_ns") != stat.st_mtime_ns:
        return None
    return report


def load_or_compute_quality(pdf_path):
    """Reuse a valid sibling quality.json or compute it once and cache it."""
    pdf = Path(pdf_path)
    cached = read_cached_quality(pdf)
    if cached is not None:
        return cached
    summary = _read_json(pdf.with_name("summary.json"))
    report = build_quality_report(pdf, blocks=_read_blocks(pdf),
                                  summary=summary if isinstance(summary, dict) else None)
    try:
        report = write_quality_report(pdf, report=report)
    except OSError:
        pass
    return report
