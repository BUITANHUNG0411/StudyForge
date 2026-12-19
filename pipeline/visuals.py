"""Isolate rejected visuals; never salvage their drawing payload or unsafe fields."""
import re
from pathlib import Path
from typing import Any

from pipeline import contracts, inputs, schema


MARKUP = re.compile(r'<\s*/?\s*[A-Za-z!]|```|`|\[[^\]]*\]\([^)]*\)|(?:^|\n)\s*(?:#{1,6}\s|[-*]\s)|\*\*|__')


def plain_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and not MARKUP.search(value) and not any(
        ord(c) < 32 and c not in '\n\t' for c in value)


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


def diagram_errors(block: dict, lesson_dir: Path, source_texts: dict, cfg: dict, version: int) -> list[str]:
    errors = contracts.block_errors(block, version)
    if errors:
        return ['diagram schema rejected']
    if not plain_text(block['caption']):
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
                     cfg: dict, version: int) -> tuple[list, list[str]]:
    used = {b['id'] for b in blocks if isinstance(b, dict) and isinstance(b.get('id'), str)}
    out, warnings = [], []
    for index, block in enumerate(blocks):
        if not isinstance(block, dict) or block.get('type') != 'diagram':
            out.append(block)
            continue
        errors = diagram_errors(block, lesson_dir, source_texts, cfg, version)
        if not errors:
            out.append(block)
            continue
        replacement = {'id': block.get('id') if isinstance(block.get('id'), str) and block['id'] else
                       stable_id('diagram-placeholder', index, used),
                       'type': 'diagram', 'kind': 'reference', 'provenance': 'ai-generated',
                       'caption': fallback_caption(md_text)}
        # Heading identity is independently checked by the mandatory block gate.
        for key in ('title', 'level'):
            if key in block:
                replacement[key] = block[key]
        out.append(replacement)
        warnings.append(f'diagram[{index}] dropped: {errors[0]}; captioned placeholder inserted')
    return out, warnings


def degrade_scenes(items: list, blocks: list, md_text: str, *, validate=None) -> tuple[list, list[str]]:
    block_ids = {b['id'] for b in blocks if isinstance(b, dict) and isinstance(b.get('id'), str)}
    used = {s['id'] for s in items if isinstance(s, dict) and isinstance(s.get('id'), str)}
    seen, out, warnings = set(), [], []
    for index, item in enumerate(items):
        errors = contracts.errors(item, 'scene.v1.schema.json')
        if errors:
            errors = ['scene schema rejected']
        if not errors:
            if item['id'] in seen:
                errors = ['duplicate scene ID']
            seen.add(item['id'])
            if any(ref not in block_ids for ref in item['block_ids']):
                errors.append('unknown illustrated block ID')
            if not plain_text(item['caption']):
                errors.append('caption is not plain text')
        if not errors and validate is not None:
            errors = validate(item, index)
        if not errors:
            out.append(item)
            continue
        refs = item.get('block_ids', []) if isinstance(item, dict) else []
        refs = list(dict.fromkeys(r for r in refs if isinstance(r, str) and r in block_ids)) if isinstance(refs, list) else []
        out.append({'schema_version': 1, 'id': stable_id('scene-placeholder', index, used),
                    'kind': 'placeholder', 'caption': fallback_caption(md_text),
                    'block_ids': refs, 'provenance': 'ai-generated'})
        # Schema errors can contain the rejected payload: never echo it in warnings.
        warnings.append(f'scene[{index}] dropped: {errors[0]}; captioned placeholder inserted')
    return out, warnings
