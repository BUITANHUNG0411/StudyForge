"""Isolate rejected visuals; never salvage their drawing payload or unsafe fields."""
import re
from pathlib import Path
from typing import Any

from pipeline import contracts, inputs, schema, headings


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


def diagram_errors(block: dict, lesson_dir: Path, source_texts: dict, cfg: dict, md_text: str) -> list[str]:
    errors = contracts.block_errors(block, 2)
    if errors:
        return ['diagram schema rejected']
    if schema.check_heading_order([block], md_text):
        return ['diagram heading metadata does not match source']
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


def degrade_scenes(items: list, blocks: list, md_text: str, *, validate=None) -> tuple[list, list[str]]:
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
            if not plain_text(normalized['caption']):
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
