"""Isolate rejected visuals; never salvage their drawing payload or unsafe fields."""
import re
import unicodedata
from pathlib import Path
from typing import Any

from pipeline import contracts, inputs, schema, headings


# Unambiguous Markdown/HTML markup. Double underscores are checked separately
# because C/linker/dunder identifiers such as __data_start__ contain them.
MARKUP = re.compile(
    r'<\s*/?\s*[A-Za-z!]|```|`|\[[^\]]*\]\([^)]*\)|(?:^|\n)\s*(?:#{1,6}\s|[-*]\s)|\*\*'
)
_CODE_FENCE = re.compile(r'^\s*(`{3,}|~{3,})')
_INLINE_CODE = re.compile(r'(`+)(.+?)\1')


def _source_pairs(sources) -> list[tuple[str, str]]:
    if isinstance(sources, dict):
        return [(str(name), unicodedata.normalize('NFC', value))
                for name, value in sources.items() if isinstance(value, str)]
    if isinstance(sources, str):
        return [('lesson.md', unicodedata.normalize('NFC', sources))]
    if sources:
        return [('lesson.md', unicodedata.normalize('NFC', value))
                for value in sources if isinstance(value, str)]
    return []


def _has_word(text: str, token: str) -> bool:
    return re.search(r'(?<!\w)' + re.escape(token) + r'(?!\w)', text) is not None


def _code_context_sources(pairs: list[tuple[str, str]]) -> str:
    """Extract literal code context (fenced/inline code or non-Markdown sources)
    where a double-underscore token is a technical identifier, not Markdown emphasis."""
    fragments = []
    for name, text in pairs:
        if not name.lower().endswith(('.md', '.markdown')):
            fragments.append(text)
            continue
        fence = None
        for line in text.splitlines():
            match = _CODE_FENCE.match(line)
            if match:
                marker = match.group(1)
                if fence is None:
                    fence = marker
                elif marker[0] == fence[0] and len(marker) >= len(fence):
                    fence = None
                continue
            if fence is not None:
                fragments.append(line)
                continue
            if line.startswith(('    ', '\t')):
                fragments.append(line)
                continue
            fragments.extend(match.group(2) for match in _INLINE_CODE.finditer(line))
    return '\n'.join(fragments)


def _dunder_identifier_ok(token: str, pairs: list[tuple[str, str]], code_text: str) -> bool:
    """Accept source-grounded __identifiers__ while rejecting Markdown emphasis.
    Names with an inner separator/digit are unambiguous identifiers; a simple
    __word__ needs literal code context so __bold__ prose stays rejected."""
    if not re.search(r'[^\W_]', token, re.UNICODE):
        return False
    if not any(_has_word(text, token) for _, text in pairs):
        return False
    starts, ends = token.startswith('__'), token.endswith('__')
    if starts and ends and len(token) > 4:
        inner = token[2:-2]
        if '_' in inner or any(ch.isdigit() for ch in inner):
            return True
        return _has_word(code_text, token)
    if starts or ends:
        return _has_word(code_text, token)
    return True


def plain_text(value: Any, sources=None) -> bool:
    """Reject markup and control characters in scene/diagram text. `sources`
    (a filename->text mapping is preferred so non-Markdown files count as code
    context; a string/iterable is treated as Markdown) are required to
    recognize source-grounded __dunder__ identifiers while rejecting emphasis."""
    if not isinstance(value, str) or not value.strip():
        return False
    if any(ord(c) < 32 and c not in '\n\t' for c in value):
        return False
    if MARKUP.search(value):
        return False
    if '__' not in value:
        return True
    pairs = _source_pairs(sources)
    if not pairs:
        return False
    code_text = _code_context_sources(pairs)
    normalized = unicodedata.normalize('NFC', value)
    for token in re.findall(r'\w+', normalized, re.UNICODE):
        if '__' in token and not _dunder_identifier_ok(token, pairs, code_text):
            return False
    return True


def stable_id(prefix: str, occurrence: int, used: set[str]) -> str:
    """Occurrence-based IDs do not depend on run paths, timestamps or hash salts."""
    base = f'sf-{prefix}-{occurrence}'
    candidate, suffix = base, 1
    while candidate in used:
        candidate = f'{base}-{suffix}'
        suffix += 1
    used.add(candidate)
    return candidate


def fallback_caption(md_text: str) -> str:
    return 'Không thể hiển thị hình minh họa.' if schema._VI.search(md_text) else 'Illustration unavailable.'


def diagram_errors(block: dict, lesson_dir: Path, source_texts: dict, cfg: dict, md_text: str) -> list[str]:
    errors = contracts.block_errors(block, 2)
    if errors:
        return ['diagram schema rejected']
    if schema.check_heading_order([block], md_text):
        return ['diagram heading metadata does not match source']
    if not plain_text(block['caption'], source_texts):
        return ['diagram caption is not plain text']
    if block['kind'] == 'embedded':
        # Enumerate independently of model strings, then use only the matched key.
        try:
            files = inputs._inventory(Path(lesson_dir).absolute(), cfg['input'], None)
            known = {p.as_posix(): p for p in files if p.suffix.lower() in inputs.IMAGES}
            matched = known.get(block['asset_path'])
            if matched is None or not inputs._usable_image(matched, files[matched], cfg['input']):
                return ['diagram asset is not a known usable image']
        except (OSError, ValueError):
            return ['diagram asset failed security or usability check']
    return schema.validate([block], lesson_dir, source_texts)


def degrade_diagrams(blocks: list, md_text: str, lesson_dir: Path, source_texts: dict,
                     cfg: dict, *, max_embedded: int | None = None) -> tuple[list, list[str]]:
    used = {b['id'] for b in blocks if isinstance(b, dict) and isinstance(b.get('id'), str)}
    out, warnings = [], []
    embedded_kept = 0
    for index, block in enumerate(blocks):
        if not isinstance(block, dict) or block.get('type') != 'diagram':
            out.append(block)
            continue
        errors = diagram_errors(block, lesson_dir, source_texts, cfg, md_text)
        if not errors and block.get('kind') == 'embedded' and max_embedded is not None \
                and embedded_kept >= max_embedded:
            errors = ['summary image limit exceeded']
        if not errors:
            if block.get('kind') == 'embedded':
                embedded_kept += 1
            out.append(block)
            continue
        replacement = {'id': block.get('id') if isinstance(block.get('id'), str) and block['id'].strip() else
                       stable_id('diagram-placeholder', index, used),
                       'type': 'diagram', 'kind': 'reference', 'provenance': 'ai-generated',
                       'caption': fallback_caption(md_text)}
        # Copy only independently matched source heading metadata, not bad fields.
        title = block.get('title')
        match = next((node for node in headings.source_outline(md_text)
                      if node['title'] == title and ('level' not in block or
                         type(block['level']) is int and node['level'] == block['level'])), None)
        if match is not None:
            replacement['title'] = match['title']
            if 'level' in block:
                replacement['level'] = match['level']
        out.append(replacement)
        warnings.append(f'diagram[{index}] dropped: {errors[0]}; captioned placeholder inserted')
    return out, warnings


def degrade_scenes(items: list, blocks: list, md_text: str, *, validate=None,
                   source_texts=None) -> tuple[list, list[str]]:
    caption_sources = source_texts if source_texts is not None else {'lesson.md': md_text}
    block_ids = {b['id'] for b in blocks if isinstance(b, dict) and isinstance(b.get('id'), str)}
    used = {s['id'] for s in items if isinstance(s, dict) and isinstance(s.get('id'), str)}
    seen, out, warnings = set(), [], []
    drawable_count = 0
    for index, item in enumerate(items):
        item, fill_warnings = contracts.normalize_scene_constants(item, index)
        warnings.extend(fill_warnings)
        errors = contracts.scene_errors(item, index)
        normalized = contracts.upgrade_scene(item)
        if not errors:
            if normalized['id'] in seen:
                errors = ['duplicate scene ID']
            seen.add(normalized['id'])
            if any(ref not in block_ids for ref in normalized['block_ids']):
                errors.append('unknown illustrated block ID')
            if not plain_text(normalized['caption'], caption_sources):
                errors.append('caption is not plain text')
        if not errors and validate is not None:
            errors = validate(normalized, drawable_count)
        if not errors:
            drawable_count += normalized["kind"] == "scene"
            out.append(normalized)
            continue
        refs = item.get('block_ids', []) if isinstance(item, dict) else []
        refs = list(dict.fromkeys(r for r in refs if isinstance(r, str) and r in block_ids)) if isinstance(refs, list) else []
        out.append({'schema_version': 2, 'id': stable_id('scene-placeholder', index, used),
                    'kind': 'placeholder', 'caption': fallback_caption(md_text),
                    'block_ids': refs, 'provenance': 'ai-generated'})
        detail = '; '.join(errors)
        warnings.append(f'scene[{index}] dropped: {detail}; captioned placeholder inserted')
    return out, warnings
