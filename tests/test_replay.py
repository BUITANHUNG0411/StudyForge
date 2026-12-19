"""Captured C-to-ELF structured-output failure and offline recovery replay."""
import json
import tempfile
import tomllib
import unittest
from pathlib import Path

from pipeline import inputs, run, schema, stages

CODING_RULES = stages.load_profile_rules("coding")

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "c_to_elf"


class ReplayCToElf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(FIXTURE / "lesson" / "BAI_02_C_TO_ELF.md", cfg["input"])
        cls.cfg = cfg

    def test_captured_original_fails_strict_parse_at_documented_location(self):
        raw = (FIXTURE / "attempt0.raw.txt").read_text(encoding="utf-8")
        with self.assertRaises(ValueError) as ctx:
            schema.parse_blocks(raw)
        self.assertEqual(str(ctx.exception),
                         "Expecting ',' delimiter: line 59 column 553 (char 25427)")
        err = (FIXTURE / "last_errors.txt").read_text(encoding="utf-8").strip()
        self.assertEqual(err, f"parse error: {ctx.exception}")

    def test_prompt_contract_requires_literal_json_and_example(self):
        self.assertEqual(stages.PROMPT_VERSION, "16")
        text = schema.SCHEMA_TEXT
        for phrase in ("strict, literal JSON", ".map()", "JavaScript expressions",
                       "trailing comma", "functions", "comments", "literal strings"):
            self.assertIn(phrase, text)
        example = '{"id":"t1","type":"table","provenance":"source","header":["Cách viết","Cách hiểu"],"rows":[["r2, r3","Thanh ghi"],["[r3]","Bộ nhớ"]]}'
        self.assertIn(example, text)
        self.assertEqual(schema.parse_blocks("<<<BLOCKS\n" + '{"blocks":[' + example + ']}\nBLOCKS>>>')[0]["id"], "t1")

    def test_recovered_artifact_passes_validators_and_writes_blocks(self):
        raw = (FIXTURE / "attempt0.recovered.raw.txt").read_text(encoding="utf-8")
        parsed = schema.parse_blocks(raw)
        self.assertEqual(len(parsed), 176)
        self.assertTrue(any(schema.is_non_linux_terminal(b) for b in parsed
                            if b.get("type") == "terminal" and b.get("id") == "b005"))
        blocks = schema.sanitize_blocks(parsed, self.lesson.sources, CODING_RULES)
        blocks, _warnings = schema.normalize_lesson_blocks(
            blocks, self.lesson.sources[self.lesson.path.name], self.lesson.sources)
        # Deterministic fixes: 1 non-Linux variant dropped; 8 source parents restored; placeholder-only lines removed.
        self.assertEqual(len(blocks), 183)
        restored = [b for b in blocks if b['id'].startswith('sf-heading-')]
        self.assertEqual([b['id'] for b in restored],
                         ['sf-heading-1', 'sf-heading-12', 'sf-heading-17', 'sf-heading-23',
                          'sf-heading-27', 'sf-heading-36', 'sf-heading-43', 'sf-heading-46'])
        self.assertFalse(any(b.get("id") == "b005" for b in blocks))
        self.assertFalse(any(schema.has_placeholder_lines(b.get("output", "")) for b in blocks
                             if b.get("type") == "terminal" and b.get("provenance") != "source"))
        known_empty = [b for b in blocks if b.get("type") == "terminal" and b.get("output_state") == "known_empty"]
        unknown = [b for b in blocks if b.get("type") == "terminal" and b.get("output_state") == "unknown"]
        self.assertEqual(len(known_empty), 9)
        self.assertEqual(len(unknown), 27)
        self.assertTrue(all(schema.is_silent_on_success(b["input"], CODING_RULES) for b in known_empty))
        self.assertTrue(any("pwd" in b["input"] for b in unknown))
        by_id = {b["id"]: b for b in blocks}
        self.assertEqual(by_id["b139"].get("output_state"), "unknown")
        self.assertEqual(by_id["b149"].get("output_state"), "unknown")
        self.assertEqual(by_id["b151"].get("output_state"), "unknown")
        self.assertEqual(schema.validate(blocks, FIXTURE / "lesson", self.lesson.sources, profile_rules=CODING_RULES), [])
        self.assertEqual(schema.check_heading_order(blocks, self.lesson.sources[self.lesson.path.name]), [])
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory).resolve()
            blocks_path = run._write_validated_blocks(out, lambda _m: None, blocks)
            self.assertEqual(blocks_path, out / "blocks.json")
            self.assertTrue(blocks_path.is_file())
            saved = json.loads(blocks_path.read_text(encoding="utf-8"))["blocks"]
            self.assertEqual(saved, blocks)  # Exact order, provenance and verbatim content.
            self.assertEqual(len(saved), 183)
            for original, written in zip(blocks, saved, strict=True):
                if original["type"] == "code":
                    self.assertEqual(written["text"], original["text"])
            self.assertEqual(schema.validate(saved, FIXTURE / "lesson", self.lesson.sources, profile_rules=CODING_RULES), [])
            self.assertEqual(schema.check_heading_order(saved, self.lesson.sources[self.lesson.path.name]), [])


class ReplayV7LiveFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = ROOT
        cls.fixture = ROOT / "tests" / "fixtures" / "c_to_elf_v7_live"
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(cls.fixture / "lesson" / "BAI_02_C_TO_ELF.md", cls.cfg["input"])

    def test_v7_live_fixture_normalizes_links_lists_references_and_warnings(self):
        raw = (self.fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        blocks = schema.parse_blocks(raw)
        self.assertEqual(len(blocks), 302)
        md = self.lesson.sources[self.lesson.path.name]
        blocks = schema.sanitize_blocks(blocks, self.lesson.sources, CODING_RULES)
        blocks, warnings = schema.normalize_lesson_blocks(blocks, md, self.lesson.sources)
        self.assertEqual(schema.validate(blocks, self.fixture / "lesson", self.lesson.sources, profile_rules=CODING_RULES), [])
        self.assertEqual(schema.check_heading_order(blocks, md), [])
        self.assertEqual(len(blocks), 302)  # all 9 source URLs already present; no summary notes in v7
        # Live v7 dangling lead-ins are caught deterministically (5.2 b50 and A.3 b114).
        lead_warnings = schema.lead_in_warnings(blocks)
        self.assertTrue(any("'b50'" in w for w in lead_warnings))
        self.assertTrue(any("'b114'" in w for w in lead_warnings))
        with tempfile.TemporaryDirectory() as directory:
            blocks_path = run._write_validated_blocks(Path(directory), lambda _m: None, blocks)
            self.assertTrue(blocks_path.is_file())
            self.assertEqual(json.loads(blocks_path.read_text(encoding="utf-8")), {"schema_version": 2, "blocks": blocks})


class ReplayV9StartupFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = ROOT / "tests" / "fixtures" / "startup_v9_live"
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(cls.fixture / "lesson" / "BAI_04_STARTUP.md", cls.cfg["input"])

    def test_v9_startup_fixture_passes_validation_with_skip_warning(self):
        raw = (self.fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        blocks = schema.parse_blocks(raw)
        self.assertEqual(len(blocks), 198)
        md = self.lesson.sources[self.lesson.path.name]
        blocks = schema.sanitize_blocks(blocks, self.lesson.sources, CODING_RULES)
        flow = self.cfg["flow"]
        blocks, warnings = schema.normalize_lesson_blocks(
            blocks, md, self.lesson.sources,
            min_summary_words=flow["summary_min_source_words"],
            summary_copy_overlap=flow["summary_copy_overlap"])
        self.assertEqual(len(blocks), 196)
        self.assertEqual(sum(1 for b in blocks if b.get("role") == "summary"), 12)
        self.assertEqual(len(warnings), 4)
        language_warnings = []
        errs = schema.validate(blocks, self.fixture / "lesson", self.lesson.sources,
                               warnings=language_warnings, profile_rules=CODING_RULES)
        self.assertEqual(errs, [])
        self.assertEqual(schema.check_heading_order(blocks, md), [])
        self.assertTrue(any("'b46'" in w and "language check skipped" in w for w in language_warnings))


class ReplayV8ViGpioFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = ROOT / "tests" / "fixtures" / "vi_gpio_v8_live"
        cls.cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
        cls.lesson, = inputs.load(cls.fixture / "lesson" / "lesson.md", cls.cfg["input"])

    def test_v8_vi_gpio_fixture_drops_all_short_chapter_summaries(self):
        raw = (self.fixture / "attempt0.raw.txt").read_text(encoding="utf-8")
        blocks = schema.parse_blocks(raw)
        self.assertEqual(len(blocks), 22)
        md = self.lesson.sources[self.lesson.path.name]
        blocks = schema.sanitize_blocks(blocks, self.lesson.sources, CODING_RULES)
        flow = self.cfg["flow"]
        blocks, warnings = schema.normalize_lesson_blocks(
            blocks, md, self.lesson.sources,
            min_summary_words=flow["summary_min_source_words"],
            summary_copy_overlap=flow["summary_copy_overlap"],
            lesson_dir=self.fixture / "lesson", cfg=self.cfg)
        self.assertEqual([b["id"] for b in blocks if b.get("role") == "summary"], [])
        self.assertEqual(len(blocks), 16)
        self.assertEqual(len(warnings), 8)
        self.assertIn("diagram block 'tikz-sodotrinhtu': legacy tikz converted to reference placeholder",
                      warnings)
        self.assertTrue(any("img-board" in w and "source diagram caption must be an exact source sentence" in w
                            for w in warnings))
        self.assertEqual(next(b for b in blocks if b["id"] == "img-board")["caption"],
                         "Không thể hiển thị hình minh họa.")
        summary_warnings = [w for w in warnings if "summary block" in w]
        self.assertEqual(len(summary_warnings), 6)
        self.assertTrue(all("dropped" in w for w in summary_warnings))
        self.assertTrue(any("sum-chaychuongtrinh" in w and "3-5 bullets" in w for w in warnings))
        self.assertTrue(any("sum-khainiem" in w and "source words" in w for w in warnings))
        self.assertEqual(schema.validate(blocks, self.fixture / "lesson", self.lesson.sources, profile_rules=CODING_RULES), [])
        self.assertEqual(schema.check_heading_order(blocks, md), [])
        self.assertEqual(len(stages.source_outline(md)), 7)

    def test_bai02_chapter_summary_kept_when_chapter_has_enough_content(self):
        fixture = ROOT / "tests" / "fixtures" / "c_to_elf_v7_live"
        md = (fixture / "lesson" / "BAI_02_C_TO_ELF.md").read_text(encoding="utf-8")
        chapter = "1. Chuẩn bị Terminal và thư mục"
        summary = {"id": "bai02-sum", "type": "note", "provenance": "ai-generated",
                   "role": "summary", "title": f"Tóm tắt: {chapter}",
                   "text": "- Cần nắm công cụ và thư mục làm việc.\n"
                           "- Quy trình chuẩn bị gồm nhiều bước thực hành.\n"
                           "- Kết quả đúng phụ thuộc cấu hình ban đầu."}
        blocks = [
            {"id": "h", "type": "heading", "provenance": "source", "title": chapter, "level": 2},
            summary,
        ]
        flow = self.cfg["flow"]
        kept, warnings = schema.sanitize_summaries(
            blocks, md, {"BAI_02_C_TO_ELF.md": md},
            min_source_words=flow["summary_min_source_words"],
            copy_overlap=flow["summary_copy_overlap"])
        self.assertEqual([b["id"] for b in kept if b.get("role") == "summary"], ["bai02-sum"])
        self.assertEqual(warnings, [])
