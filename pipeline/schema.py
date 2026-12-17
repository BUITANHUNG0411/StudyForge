"""Block schema: defined once. Prompt text, validator, and renderers derive from here."""
import re
from pathlib import Path

TYPES = {"theory", "code", "terminal", "diagram", "table", "note"}
PROVENANCE = {"source", "ai-inferred", "ai-generated"}
KINDS = {"embedded", "tikz", "reference"}

SCHEMA_TEXT = """Return ONE JSON object between the delimiters <<<BLOCKS and BLOCKS>>> and nothing else outside them:
<<<BLOCKS
{"blocks": [ ... ]}
BLOCKS>>>
Every block has: "id" (unique string), "type", "provenance" ("source" | "ai-inferred" | "ai-generated"). Optional on any block: "title" (a section heading copied from the source heading it belongs to; put it on the first block of that section).
Types and extra fields:
- theory / note: "text" (inline Markdown subset only: `code`, **bold**, *italic*)
- code: "lang", "source_file" (e.g. "lesson.md"), "text" (verbatim)
- terminal: "shell", "input" (command, verbatim), "output" (string). If the source omitted an output the command would really print, generate a plausible one with provenance "ai-generated". If the command prints nothing by nature (e.g. a GPIO write), use "output": "" with provenance "source": never describe or invent output for it.
- table: "header" (list of strings), "rows" (list of lists of strings)
- diagram: "kind" + "caption". kind "embedded": "asset_path" (an asset that exists, relative to the lesson). kind "tikz": "tikz" (a complete tikzpicture, no preamble) and provenance MUST be "ai-generated". kind "reference": for an image that is missing or unusable: caption only, no asset_path.
Provenance: "source" for content taken from the lesson; "ai-generated" for terminal output you generate, TikZ, or other generated material; "ai-inferred" only for trivial restructuring wording. Never add facts, notes, or explanations that are not in the lesson: the only allowed non-source content is a generated terminal output (genuinely omitted) and a TikZ recreation of a text-described diagram."""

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

def validate(blocks, lesson_dir, source_texts):
    """Return a list of error strings (empty = valid). source_texts: {filename: text}."""
    errs, ids = [], set()
    src_all = {k: _norm(v) for k, v in source_texts.items()}
    for i, b in enumerate(blocks):
        w = f"block[{i}] id={b.get('id')!r}"
        if not isinstance(b, dict):
            errs.append(f"{w}: not an object"); continue
        if not b.get("id") or b["id"] in ids: errs.append(f"{w}: id missing or duplicate")
        ids.add(b.get("id"))
        t = b.get("type")
        if t not in TYPES: errs.append(f"{w}: invalid type {t!r}"); continue
        if b.get("provenance") not in PROVENANCE: errs.append(f"{w}: invalid provenance {b.get('provenance')!r}")
        need = {"theory": ["text"], "note": ["text"], "code": ["lang", "text", "source_file"],
                "terminal": ["shell", "input"], "table": ["header", "rows"], "diagram": ["kind", "caption"]}[t]
        for f in need:
            if not b.get(f): errs.append(f"{w}: missing or empty field {f!r}")
        if t == "terminal" and not isinstance(b.get("output"), str):
            errs.append(f"{w}: terminal needs an 'output' string (empty string if the command prints nothing)")
        if t == "terminal" and b.get("provenance") != "source" and not (b.get("output") or "").strip():
            errs.append(f"{w}: empty output needs provenance 'source' (nothing was generated)")
        if t == "code" and b.get("text"):
            sf = src_all.get(b.get("source_file"))
            if sf is None: errs.append(f"{w}: source_file {b.get('source_file')!r} is not a lesson file")
            elif _norm(b["text"]) not in sf: errs.append(f"{w}: code is not verbatim from {b.get('source_file')}")
        if t == "terminal" and b.get("provenance") == "source":
            for f in ("input", "output"):
                if b.get(f) and not any(_norm(b[f]) in s for s in src_all.values()):
                    errs.append(f"{w}: terminal {f} is not verbatim from source but provenance is 'source'")
        if t == "terminal" and b.get("input") and not any(_norm(b["input"]) in s for s in src_all.values()):
            errs.append(f"{w}: terminal input is not verbatim from source")
        if t == "table" and b.get("header") and b.get("rows"):
            n = len(b["header"])
            if any(len(r) != n for r in b["rows"]): errs.append(f"{w}: row length differs from header length")
        if t == "diagram":
            k = b.get("kind")
            if k not in KINDS: errs.append(f"{w}: invalid diagram kind {k!r}")
            elif k == "embedded":
                ap = b.get("asset_path")
                if not ap: errs.append(f"{w}: embedded diagram needs asset_path")
                elif not isinstance(ap, str) or Path(ap).is_absolute() or ".." in Path(ap).parts or "\\" in ap:
                    errs.append(f"{w}: invalid asset path")
                elif not (Path(lesson_dir) / ap).is_file(): errs.append(f"{w}: asset_path {ap!r} does not exist")
            elif k == "tikz":
                if not b.get("tikz"): errs.append(f"{w}: tikz diagram needs tikz source")
                if b.get("provenance") != "ai-generated": errs.append(f"{w}: tikz diagram must be ai-generated")
    return errs

def check_heading_order(blocks, md_text):
    heads = [re.sub(r"^#+\s*", "", l).strip() for l in md_text.splitlines() if re.match(r"^#{1,6}\s", l)]
    titles = [b["title"] for b in blocks if isinstance(b, dict) and b.get("title")]
    pos = [heads.index(t) for t in titles if t in heads]
    return [] if pos == sorted(pos) else [f"block titles are out of source heading order: {titles}"]
