"""Deterministic heading-based lesson splitting into generation parts.

Every lesson goes through the splitter. Top-level chapters (the highest heading
level below the lesson title) are grouped into parts within the configured
character limits; oversized chapters are recursively split at their next
heading level, and small chapters merge with neighbours so no part is tiny.
Splitting never edits source text: every part is an exact slice of the lesson.
"""
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt


@dataclass(frozen=True)
class Part:
    index: int  # 1-based part number in source order
    heading: str
    level: int
    start_line: int
    end_line: int
    text: str
    chars: int
    ancestors: list[dict] = field(default_factory=list)
    heading_line: int = 0

    @property
    def validation_md(self) -> str:
        """Source heading chain for validation only; never sent to the provider."""
        prefix = "".join(f"{'#' * int(node['level'])} {node['title']}\n\n" for node in self.ancestors)
        return prefix + self.text


@dataclass(frozen=True)
class SplitPlan:
    title: str
    outline: list[dict]
    parts: list[Part]


def _headings(md_text):
    tokens = MarkdownIt("commonmark").parse(md_text)
    headings = []
    for index, token in enumerate(tokens):
        if token.type != "heading_open" or index + 1 >= len(tokens):
            continue
        title = tokens[index + 1].content.strip()
        if not title:
            continue
        line = token.map[0] if token.map else 0
        headings.append({"line": line, "level": int(token.tag[1:]), "title": title})
    return headings


def _line_slice(lines, start, end):
    return "".join(lines[start:end])


def _ancestors_for_slice(headings, start_line, end_line):
    first = next((i for i, h in enumerate(headings)
                  if start_line <= h["line"] < end_line), None)
    if first is None:
        return []
    stack = []
    for i, heading in enumerate(headings):
        while stack and headings[stack[-1]]["level"] >= heading["level"]:
            stack.pop()
        if i == first:
            return [{"level": headings[j]["level"], "title": headings[j]["title"]}
                    for j in stack]
        stack.append(i)
    return []


def _split_section(headings, lines, start, end, heading, level, heading_line, max_chars):
    text = _line_slice(lines, start, end)
    if len(text) <= max_chars:
        return [(start, end, heading, level, heading_line)]
    descendants = [h for h in headings
                   if heading_line < h["line"] < end and h["line"] >= start
                   and h["level"] > level]
    if not descendants:
        # An indivisible heading-free block may exceed the soft maximum; the
        # per-part context budget check still runs before any provider request.
        return [(start, end, heading, level, heading_line)]
    next_level = min(h["level"] for h in descendants)
    split_points = [h for h in descendants if h["level"] == next_level]
    units = []
    units.extend(_split_section(headings, lines, start, split_points[0]["line"],
                                heading, level, heading_line, max_chars))
    for k, split in enumerate(split_points):
        child_end = split_points[k + 1]["line"] if k + 1 < len(split_points) else end
        units.extend(_split_section(headings, lines, split["line"], child_end,
                                    split["title"], split["level"], split["line"], max_chars))
    return units


def _pack_units(units, lines, min_chars, max_chars):
    sizes = [len(_line_slice(lines, u[0], u[1])) for u in units]
    total = sum(sizes)
    if len(units) == 1 or total <= max_chars:
        return [(0, len(units))]
    n = len(units)
    inf_tiny, inf_parts, inf_sq = 10**9, 10**9, 10**30
    # dp[j] = (tiny_groups, group_count, sum_of_sizes_squared, previous_cut)
    dp = [(inf_tiny, inf_parts, inf_sq, None)] * (n + 1)
    dp[0] = (0, 0, 0, None)
    for j in range(1, n + 1):
        size = 0
        for i in range(j - 1, -1, -1):
            size += sizes[i]
            count = j - i
            if size > max_chars and count > 1:
                break
            # A single unit larger than max_chars is an indivisible section.
            prev = dp[i]
            if prev[0] >= inf_tiny:
                continue
            tiny = prev[0] + (1 if size < min_chars else 0)
            parts = prev[1] + 1
            sq = prev[2] + size * size
            cost = (tiny, parts, sq, i)
            if cost < dp[j]:
                dp[j] = cost
    cuts = []
    j = n
    while j > 0:
        i = dp[j][3]
        if i is None:
            # Fallback should never trigger: a partition of single units always exists.
            return [(0, n)]
        cuts.append((i, j))
        j = i
    return list(reversed(cuts))


def split_lesson(md_text, *, min_chars, max_chars, fallback_title="Lesson") -> SplitPlan:
    """Deterministically split Markdown into ordered parts on heading boundaries."""
    if type(min_chars) is not int or type(max_chars) is not int or min_chars < 1 or max_chars < 1:
        raise ValueError("split_min_chars and split_max_chars must be positive integers")
    if min_chars > max_chars:
        raise ValueError("split_min_chars must not exceed split_max_chars")
    lines = md_text.splitlines(keepends=True)
    if not lines:
        lines = [""]
    headings = _headings(md_text)
    outline = [{"level": h["level"], "title": h["title"]} for h in headings]
    title_node = next((h for h in headings if h["level"] == 1), None)
    title = title_node["title"] if title_node else fallback_title
    title_line = title_node["line"] if title_node else -1
    title_level = 1 if title_node else 0
    candidates = [h for h in headings if h["line"] > title_line and h["level"] > title_level]

    if not candidates:
        start, end = 0, len(lines)
        text = _line_slice(lines, start, end)
        heading = title_node["title"] if title_node else title
        level = title_node["level"] if title_node else 1
        part = Part(1, heading, level, start, end, text, len(text), [],
                    heading_line=title_node["line"] if title_node else 0)
        return SplitPlan(title=title, outline=outline, parts=[part])

    chapter_level = min(h["level"] for h in candidates)
    chapters = [h for h in candidates if h["level"] == chapter_level]
    units = []
    for k, chapter in enumerate(chapters):
        start = 0 if k == 0 else chapter["line"]
        end = chapters[k + 1]["line"] if k + 1 < len(chapters) else len(lines)
        units.extend(_split_section(headings, lines, start, end, chapter["title"],
                                    chapter["level"], chapter["line"], max_chars))

    groups = _pack_units(units, lines, min_chars, max_chars)
    parts = []
    for index, (first, last) in enumerate(groups, start=1):
        start = units[first][0]
        end = units[last - 1][1]
        heading, level = units[first][2], units[first][3]
        heading_line = units[first][4]
        text = _line_slice(lines, start, end)
        ancestors = _ancestors_for_slice(headings, start, end)
        parts.append(Part(index, heading, level, start, end, text, len(text), ancestors,
                          heading_line=heading_line))
    return SplitPlan(title=title, outline=outline, parts=parts)


def outline_with_lines(md_text):
    """Heading occurrences with 0-based source lines, outside fenced code."""
    return [{"line": h["line"], "level": h["level"], "title": h["title"]}
            for h in _headings(md_text)]


def _referenced_locals(part_text):
    """Normalized local image/link reference paths actually used in this part."""
    from pipeline import inputs
    refs = set()
    for _is_image, target in inputs._references(part_text):
        if not isinstance(target, str):
            continue
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue
        local = PurePosixPath(unquote(parsed.path))
        if local.is_absolute() or "\\" in str(local):
            continue
        refs.add(posixpath.normpath(str(local)))
    return refs


def _mentions_source(text, name):
    """Path-boundary mention of a source path or basename (never a substring)."""
    candidates = {posixpath.normpath(str(PurePosixPath(name))), Path(name).name}
    for candidate in candidates:
        if not candidate:
            continue
        pattern = r"(?<![\w./\\-])" + re.escape(candidate) + r"(?![\w./\\-])"
        if re.search(pattern, text):
            return True
    return False


def part_source_texts(part: Part, lesson, *, include_all=False) -> dict:
    """Only this part's Markdown and the code sources it references or names.
    A one-part lesson includes every discovered source because that part is the
    whole lesson."""
    md_name = lesson.path.name
    out = {md_name: part.text}
    refs = None if include_all else _referenced_locals(part.text)
    for name, content in lesson.sources.items():
        if name == md_name:
            continue
        if include_all:
            out[name] = content
            continue
        key = posixpath.normpath(str(PurePosixPath(name)))
        if key in refs or _mentions_source(part.text, name):
            out[name] = content
    return out


def part_manifest(part: Part, lesson, *, include_all=False) -> list:
    """Only manifest entries referenced by this part's Markdown."""
    if include_all:
        return list(lesson.manifest)
    refs = _referenced_locals(part.text)
    out = []
    for line in lesson.manifest:
        local = line.split(": ", 1)[0]
        key = posixpath.normpath(str(PurePosixPath(local)))
        if key in refs:
            out.append(line)
    return out
