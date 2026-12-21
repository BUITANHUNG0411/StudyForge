"""Property-style source-fidelity tests generated from the real sample lessons.

A lesson's own text is the ground truth every fidelity check measures against,
so it must pass those checks itself:
- every technical token the Summary token check extracts from a lesson's source
  must be findable in that source (the `.isr_vector` regression family);
- the scene caption/label token check must accept the lesson's own text
  (the grouped-number regression family);
- quoting an exact source sentence in an AI block or scene caption must never
  be flagged as invented.
Standard library only; lessons are globbed so new sample lessons join
automatically. Offline: no adapter, no network."""
import re
import tomllib
import unittest
import unicodedata
from pathlib import Path

from pipeline import inputs, scenes, schema, stages

ROOT = Path(__file__).resolve().parents[1]


def sample_lessons():
    cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    paths = sorted((ROOT / "samples" / "eval" / "lessons").glob("*.md"))
    paths += sorted((ROOT / "samples" / "eval").glob("embedded-*/BAI_*.md"))
    paths += [ROOT / "samples" / "vi-gpio" / "lesson.md"]
    lessons = []
    for path in paths:
        lesson, = inputs.load(path, cfg["input"])
        lessons.append(lesson)
    return lessons


def prose_lines(md_text, limit=6):
    """First `limit` raw source sentences from plain prose lines (no fences,
    headings, tables, images), split like the caption checker splits lines."""
    picked, fence = [], False
    for raw in md_text.splitlines():
        line = raw.strip()
        if line.startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence or not line or line.startswith(("#", "|", "![")):
            continue
        if len(line.split()) >= 6:
            for part in re.split(r"(?<=[.!?…])\s+", line):
                if len(part.split()) >= 6:
                    picked.append(part)
                    if len(picked) >= limit:
                        return picked
    return picked


class SourceFidelityProperty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lessons = sample_lessons()

    def test_lesson_source_passes_its_own_summary_token_check(self):
        for lesson in self.lessons:
            md = lesson.sources[lesson.path.name]
            sources = lesson.sources
            with self.subTest(lesson=lesson.path.name):
                errors = schema.summary_token_errors(
                    [{"id": "src", "type": "theory", "provenance": "ai-generated",
                      "text": md}], sources)
                self.assertEqual(errors, [])

    def test_lesson_source_passes_its_own_scene_token_check(self):
        for lesson in self.lessons:
            md = lesson.sources[lesson.path.name]
            sources = tuple(unicodedata.normalize("NFC", str(value))
                            for value in lesson.sources.values())
            with self.subTest(lesson=lesson.path.name):
                self.assertEqual(scenes.missing_technical_tokens(md, sources), [])

    def test_quoting_exact_source_sentences_is_never_flagged_as_invented(self):
        for lesson in self.lessons:
            md = lesson.sources[lesson.path.name]
            sources = lesson.sources
            nfc_sources = tuple(unicodedata.normalize("NFC", str(value))
                                 for value in lesson.sources.values())
            profile = stages.load_profile_rules(stages.select_profile(lesson))
            for line in prose_lines(md):
                with self.subTest(lesson=lesson.path.name, line=line[:48]):
                    self.assertEqual(schema.summary_token_errors(
                        [{"id": "q", "type": "theory", "provenance": "ai-generated",
                          "text": line}], sources), [])
                    # scene captions are plain text by contract: markup itself is
                    # rejected separately, so quote the markup-stripped sentence
                    plain = schema._plain_for_match(line)
                    self.assertEqual(scenes.caption_errors(plain, nfc_sources, profile), [])
                    self.assertTrue(schema.exact_source_sentence(line, sources))


if __name__ == "__main__":
    unittest.main()
