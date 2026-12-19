"""Canonical Markdown outline, source-order matching and missing ancestor insertion."""
from markdown_it import MarkdownIt


def source_outline(md_text: str) -> list[dict]:
    tokens = MarkdownIt('commonmark').parse(md_text)
    outline, stack = [], []
    for index, token in enumerate(tokens):
        if token.type != 'heading_open' or index + 1 >= len(tokens):
            continue
        title = tokens[index + 1].content.strip()
        if not title:
            continue
        level = int(token.tag[1:])
        while stack and outline[stack[-1]]['level'] >= level:
            stack.pop()
        node = {'index': len(outline), 'key': f'h{len(outline)}', 'title': title,
                'level': level, 'parent': stack[-1] if stack else None}
        outline.append(node)
        stack.append(node['index'])
    return outline


def match(blocks: list, outline: list[dict]) -> tuple[dict[int, int], list[str]]:
    """Match source heading occurrences in order; legacy repeated section titles stay valid."""
    bindings, cursor = {}, 0
    previous = None
    for index, block in enumerate(blocks):
        if not isinstance(block, dict) or block.get('provenance') != 'source' \
                or not isinstance(block.get('title'), str) or not block['title'] \
                or str(block.get('id', '')).startswith('sf-references-'):
            continue
        candidates = [n['index'] for n in outline if n['title'] == block['title']
                      and ('level' not in block or n['level'] == block['level'])]
        if not candidates:
            return {}, ['block titles/levels do not match any source heading']
        # An explicit heading after an already represented occurrence starts a new
        # occurrence. Repeated metadata on content blocks may describe the same section.
        lower = cursor + int(previous == cursor and block.get('type') == 'heading')
        chosen = next((n for n in candidates if n >= lower), None)
        if chosen is None:
            return {}, ['block titles are out of source heading order']
        bindings[index] = chosen
        cursor, previous = chosen, chosen
    return bindings, []


def restore(blocks: list, md_text: str) -> tuple[list, list[str]]:
    from pipeline.visuals import stable_id

    outline = source_outline(md_text)
    bindings, errors = match(blocks, outline)
    if errors:
        return blocks, []  # mandatory order validation reports the error; never reorder
    used = {b['id'] for b in blocks if isinstance(b, dict) and isinstance(b.get('id'), str)}
    represented, out, warnings = set(), [], []
    last_bound_index = -1

    def is_chapter_summary(block, node):
        return (isinstance(block, dict) and block.get('type') == 'note'
                and block.get('role') == 'summary'
                and block.get('title') == node['title']
                and ('level' not in block or block.get('level') == node['level']))

    for index, block in enumerate(blocks):
        node_index = bindings.get(index)
        if node_index is not None:
            ancestors = []
            parent = outline[node_index]['parent']
            while parent is not None:
                ancestors.append(parent)
                parent = outline[parent]['parent']
            missing = [parent for parent in reversed(ancestors) if parent not in represented]
            if missing:
                anchor = None
                for parent in missing:
                    node = outline[parent]
                    for j in range(index - 1, last_bound_index, -1):
                        if is_chapter_summary(blocks[j], node):
                            anchor = j if anchor is None else min(anchor, j)
                            break
                headings = []
                for parent in missing:
                    node = outline[parent]
                    headings.append({'id': stable_id('heading', parent, used), 'type': 'heading',
                                     'title': node['title'], 'level': node['level'], 'provenance': 'source'})
                    represented.add(parent)
                    warnings.append(f'source heading {node["key"]} restored from source (missing parent)')
                if anchor is not None:
                    position = next((pos for pos, item in enumerate(out) if item is blocks[anchor]), len(out))
                    out[position:position] = headings
                else:
                    out.extend(headings)
            represented.add(node_index)
            last_bound_index = index
        out.append(block)
    return out, warnings
