"""Summary mode: golden reference, prompt contract, validator settings and one-request pipeline."""
import contextlib
import hashlib
import io
import json
import re
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

from backends import opencode
from pipeline import inputs, run, schema, stages
from tests.hermetic import patch_fixture_models_cache

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "samples" / "eval"
STARTUP = EVAL / "embedded-startup"
EXPECTED = STARTUP / "EXPECTED_SUMMARY.md"
STARTUP_LESSON = STARTUP / "BAI_04_STARTUP.md"
C_ELF_LESSON = EVAL / "embedded-c-to-elf" / "BAI_02_C_TO_ELF.md"

FULL_PROMPT_SHA256 = {
    "coding": "032c8df3e447d9bb6f785107ebeb6267565929b23db215c17899dcd9268802c7",
    "embedded": "39bb2a73d886db2ad9ae06727b3f3a0796ceb19b3a85e8798f034120bb47e0a2",
    "general": "e422da5326e7b306b2d9128e1528d696218539e9a9e9ec1d3d49df02feaf5292",
}


def expected_blocks():
    """Convert the approved EXPECTED_SUMMARY.md reference into v2 blocks."""
    text = EXPECTED.read_text(encoding="utf-8")
    lines = text.splitlines()
    blocks = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("# "):
            blocks.append({"id": f"b{len(blocks)+1}", "type": "heading",
                           "provenance": "ai-generated", "title": line[2:].strip(), "level": 1})
            index += 1
            continue
        if line.startswith("## "):
            blocks.append({"id": f"b{len(blocks)+1}", "type": "heading",
                           "provenance": "ai-generated", "title": line[3:].strip(), "level": 2})
            index += 1
            continue
        if line.startswith("|") and index + 1 < len(lines) \
                and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[index + 1]):
            def cells(row):
                return [cell.strip() for cell in row.strip().strip("|").split("|")]
            header = cells(line)
            rows = []
            index += 2
            while index < len(lines) and lines[index].startswith("|"):
                rows.append(cells(lines[index]))
                index += 1
            blocks.append({"id": f"b{len(blocks)+1}", "type": "table",
                           "provenance": "ai-generated", "header": header, "rows": rows})
            continue
        if not line.strip():
            index += 1
            continue
        chunk = []
        while index < len(lines):
            current = lines[index]
            if options_start(current):
                break
            chunk.append(current)
            index += 1
        text_chunk = "\n".join(chunk).strip()
        if text_chunk:
            blocks.append({"id": f"b{len(blocks)+1}", "type": "theory",
                           "provenance": "ai-generated", "text": text_chunk})
    return blocks


def options_start(line):
    return line.startswith("# ") or line.startswith("## ") or (
        line.startswith("|") and False)


def startup_scene(block_id):
    return {
        "schema_version": 2, "id": "s1", "kind": "scene",
        "caption": "Reset_Handler reaches main.",
        "block_ids": [block_id],
        "entities": [
            {"id": "a", "kind": "container", "label": "Reset_Handler", "provenance": "source"},
            {"id": "b", "kind": "container", "label": "main", "provenance": "source"},
        ],
        "relations": [{"id": "r", "kind": "flows_to", "from": "a", "to": "b"}],
        "steps": [
            {"caption": "Reset_Handler starts.", "actions": [{"action": "introduce", "target": "a"}]},
            {"caption": "main is reached.", "actions": [
                {"action": "introduce", "target": "b"},
                {"action": "introduce", "target": "r"}]},
        ],
    }


def golden_document(with_scene=True):
    blocks = expected_blocks()
    document = {"schema_version": 2, "blocks": blocks}
    if with_scene:
        document["scenes"] = [startup_scene(blocks[-1]["id"])]
    return document


def wrap(document):
    return "<<<BLOCKS\n" + json.dumps(document, ensure_ascii=False) + "\nBLOCKS>>>"


def load_lesson(path):
    cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    lesson, = inputs.load(path, cfg["input"])
    return lesson, cfg


class GoldenSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lesson, cls.cfg = load_lesson(STARTUP_LESSON)
        cls.md_text = cls.lesson.sources[cls.lesson.path.name]
        cls.expected_text = EXPECTED.read_text(encoding="utf-8")

    def test_expected_summary_shape_and_length_against_source(self):
        source_words = schema.source_word_count(self.md_text)
        summary_words = schema.source_word_count(self.expected_text)
        ratio = summary_words / source_words
        self.assertGreaterEqual(ratio, 0.15)
        self.assertLessEqual(ratio, 0.20)
        for heading in ("Bức tranh tổng thể", "Quá trình chính", "Ý cốt lõi",
                        "Bảng tra nhanh", "Lỗi hay gặp", "Tự kiểm tra"):
            self.assertIn(heading, self.expected_text)
        self.assertIn("| Symbol |", self.expected_text)
        self.assertRegex(self.expected_text, r"(?m)^1\. \*\*")

    def test_expected_summary_blocks_pass_summary_validator(self):
        raw = wrap(golden_document())
        blocks, errors, warnings, facts = stages.validate_response(
            raw, self.md_text, STARTUP, self.lesson.sources, self.cfg,
            scene_profile=stages.load_scene_profile("embedded"),
            profile_rules=stages.load_profile_rules("embedded"), mode="summary")
        self.assertEqual(errors, [])
        self.assertFalse(any("summary length" in warning for warning in warnings))
        self.assertGreaterEqual(facts["summary_words"], facts["target_words_min"])
        self.assertLessEqual(facts["summary_words"], facts["target_words_max"])
        self.assertEqual(facts["scenes_kept"], 1)
        self.assertEqual(facts["scenes_dropped"], 0)
        self.assertEqual(facts["images_used"], 0)
        self.assertIn("summary_fraction", facts)

    def test_expected_summary_is_never_runtime_prompt_content(self):
        cfg = stages.effective_config({})
        docs = {
            "summary_rules": run.summary_rules(),
            "summary_profile": stages.load_summary_profile("embedded"),
            "scene_vocabulary": stages.load_scene_profile("embedded"),
        }
        master, facts = stages.stage1(
            self.md_text, STARTUP, self.lesson.sources, cfg, docs,
            lambda *_: None, adapter=type("A", (), {
                "context_window": lambda self, model, log: 1000})(), mode="summary")
        self.assertEqual(facts["prompt_version"], "21")
        self.assertEqual(facts["layers"], [
            "teaching", "summary_rules", "profile:embedded", "summary_profile:embedded",
            "contract", "scene_vocabulary:embedded"])
        for leaked in ("Bức tranh tổng thể", "0x20005000", "0xDEADBEEF",
                       "Reset_Handler đọc word 0"):
            self.assertNotIn(leaked, master)
        stages.leak_check(master, self.lesson.sources, cfg["flow"]["leak_ngram_words"])
        # No long phrase from the approved summary is embedded in the runtime prompt.
        expected_words = re.findall(r"[^\W_]+", self.expected_text.lower())
        master_words = set(re.findall(r"[^\W_]+", master.lower()))
        for start in range(0, max(0, len(expected_words) - 8), 20):
            phrase = expected_words[start:start + 8]
            if len(phrase) == 8:
                self.assertFalse(all(word in master_words for word in phrase), phrase)

    def test_full_mode_master_prompt_bytes_stay_v20_identical(self):
        cfg = stages.effective_config({})
        for name, expected_hash in FULL_PROMPT_SHA256.items():
            master = stages.master_prompt(
                run.universal_rules(), stages.load_profile(name), cfg,
                stages.load_scene_profile(name))
            self.assertEqual(hashlib.sha256(master.encode("utf-8")).hexdigest(),
                             expected_hash, name)

    def test_summary_master_prompt_contains_required_content_rules(self):
        cfg = stages.effective_config({})
        master = stages.master_prompt_summary(
            run.summary_rules(), stages.load_summary_profile("embedded"), cfg,
            stages.load_scene_profile("embedded"))
        self.assertNotIn('"type":"table","provenance":"source"', master)
        self.assertIn('"type":"table","provenance":"ai-generated"', master)
        self.assertIn('"type":"table","provenance":"source"', stages.schema.SCHEMA_TEXT)
        for phrase in ("big picture in 2–4 sentences", "ordered steps", "grouped by theme",
                       "quick-reference tables", "common mistakes",
                       "self-check questions with short answers",
                       "Visuals are required", "at least one valid semantic scene",
                       "15–20%", "at most 2 per summary",
                       "every command, address, number, hex value, register, symbol, file name and code token",
                       "ai-generated", "Do not emit per-chapter"):
            self.assertIn(phrase, master, phrase)
        for name in ("coding", "embedded", "general"):
            self.assertTrue(stages.load_summary_profile(name).strip())

    def test_summary_prompt_leak_check_passes_for_all_eval_lessons(self):
        cfg = stages.effective_config({})
        cfg["backend"]["model"] = None
        lessons = [lesson for lesson in inputs.load(EVAL, cfg["input"])
                   if lesson.path.name != "EXPECTED_SUMMARY.md"]
        for lesson in lessons:
            profile = stages.select_profile(lesson)
            docs = {
                "summary_rules": run.summary_rules(),
                "summary_profile": stages.load_summary_profile(profile),
                "scene_vocabulary": stages.load_scene_profile(profile),
            }
            master = stages.master_prompt_summary(
                docs["summary_rules"], docs["summary_profile"], cfg, docs["scene_vocabulary"])
            with self.subTest(lesson=lesson.path.name):
                stages.leak_check(master, lesson.sources, cfg["flow"]["leak_ngram_words"])


class SummaryValidator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lesson, cls.cfg = load_lesson(STARTUP_LESSON)
        cls.md_text = cls.lesson.sources[cls.lesson.path.name]
        cls.scene_profile = stages.load_scene_profile("embedded")
        cls.profile_rules = stages.load_profile_rules("embedded")

    def validate(self, document, md_text=None, source_texts=None, cfg=None, mode="summary"):
        return stages.validate_response(
            wrap(document), md_text or self.md_text, STARTUP,
            source_texts or self.lesson.sources, cfg or self.cfg,
            scene_profile=self.scene_profile, profile_rules=self.profile_rules, mode=mode)

    def test_summary_rejects_invented_token_and_source_provenance_wording(self):
        document = golden_document()
        document["blocks"].append({
            "id": "bx", "type": "theory", "provenance": "ai-generated",
            "text": "Thanh ghi `R99` ghi `0xDEADC0DE` và chạy `never_run --fast`."})
        blocks, errors, warnings, facts = self.validate(document)
        joined = "\n".join(errors)
        self.assertIn("R99", joined)
        self.assertIn("0xDEADC0DE", joined)
        self.assertIn("never_run", joined)

        doc2 = golden_document()
        doc2["blocks"][0]["provenance"] = "source"
        _, errors2, _, _ = self.validate(doc2)
        self.assertTrue(any("summary mode heading wording must use ai-generated" in e for e in errors2))

        doc3 = golden_document()
        doc3["blocks"].append({"id": "bt", "type": "theory", "provenance": "source",
                               "text": "Some copied text."})
        _, errors3, _, _ = self.validate(doc3)
        self.assertTrue(any("summary mode theory wording must use ai-generated" in e for e in errors3))

    def test_summary_scans_visible_titles_commands_and_ignores_prose_acronyms(self):
        rules = stages.load_profile_rules("coding")
        lesson_md = "# Note\nUse `clang` and register `0x12` in the build.\n"
        sources = {"lesson.md": lesson_md}
        errors = schema.summary_token_errors([
            {"id": "h", "type": "heading", "provenance": "ai-generated", "title": "Tóm tắt", "level": 1},
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "title": "Register 0xDEADBEEF", "text": "This is a TL;DR overview. OK, FAQ later."},
            {"id": "t2", "type": "theory", "provenance": "ai-generated",
             "text": "Then run make to finish."},
            {"id": "tab", "type": "table", "provenance": "ai-generated",
             "header": ["Command", "Use"], "rows": [["clang", "compiles"], ["99", "magic"]]},
        ], sources, profile_rules=rules)
        joined = "\n".join(errors)
        self.assertIn("0xDEADBEEF", joined)
        self.assertIn("make", joined)
        self.assertIn("99", joined)
        self.assertNotIn("TL", joined)
        self.assertNotIn("DR", joined)
        self.assertNotIn("FAQ", joined)
        # Only the TL;DR phrase is exempt; an invented register-like acronym is rejected.
        self.assertIn("DR", "\n".join(schema.summary_token_errors([
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "text": "Write the DR register."},
        ], sources, profile_rules=rules)))
        # A command present in the source is accepted.
        self.assertEqual(schema.summary_token_errors([
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "title": "Use clang", "text": "Run `clang` on this source."},
        ], sources, profile_rules=rules), [])

    def test_summary_keeps_leading_dot_tokens_and_does_not_slice_diacritics(self):
        # Regression from live BAI_02_C_TO_ELF: `.isr_vector` copied verbatim from the source was
        # rejected because the leading dot was stripped before searching, and Vietnamese slash
        # phrases were sliced at diacritics into fake tokens (m/bi, u/c, /ph, vector/m).
        rules = stages.load_profile_rules("embedded")
        sources = {
            "lesson.md": (
                "Bảng section:\n\n| `.isr_vector` | Giữ bảng vector |\n\n"
                "```ld\n    .isr_vector :\n        KEEP(*(.isr_vector))\n```\n"
            ),
            "stm32.ld": "SECTIONS { .isr_vector { KEEP(*(.isr_vector)) } }\n",
        }
        self.assertEqual(schema.summary_technical_tokens(".isr_vector"), {".isr_vector"})
        self.assertEqual(schema.summary_technical_tokens("vào/ra hàm/biến Ký hiệu/cột"), set())
        self.assertIn("FLASH/RAM", schema.summary_technical_tokens("map FLASH/RAM"))
        self.assertEqual(schema.summary_token_errors([
            {"id": "mem", "type": "table", "provenance": "ai-generated",
             "header": ["Section"], "rows": [[".isr_vector"]]},
            {"id": "nat", "type": "theory", "provenance": "ai-generated",
             "text": "Nạp vector vào/ra và đọc giá trị/offset của hàm/biến, mã/phần đầu tiên."},
        ], sources, profile_rules=rules), [])
        # Invented tokens are still rejected under the same rules, including the live OPT case.
        joined = "\n".join(schema.summary_token_errors([
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "text": "Kiểm tra lại OPT và đọc .made_up trước khi chạy."},
        ], sources, profile_rules=rules))
        self.assertIn("OPT", joined)
        self.assertIn(".made_up", joined)

    def test_summary_accepts_tokens_the_source_shows_with_trailing_punctuation(self):
        # Regression from the source-fidelity property hunt: gdb addresses and ld
        # comments appear in the source as "80000ec:" / "STM32F103C8:"; trimming
        # the punctuation made the verbatim token unfindable by its boundaries.
        rules = stages.load_profile_rules("embedded")
        sources = {
            "lesson.md": (
                "```text\n080000ec <main>:\n 80000ec: b580       push {r7, lr}\n```\n"
                "/* STM32F103C8: Flash 64 KiB. */\nDòng tương ứng nằm quanh dòng 17–23:\n"
            ),
        }
        self.assertEqual(schema.summary_token_errors([
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "text": "Quan sát 80000ec của STM32F103C8 trong dòng 17–23."},
        ], sources, profile_rules=rules), [])
        joined = "\n".join(schema.summary_token_errors([
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "text": "Nhảy tới 80000ff của STM32F103Z."},
        ], sources, profile_rules=rules))
        self.assertIn("80000ff", joined)
        self.assertIn("STM32F103Z", joined)
        # Number-grouping boundaries are untouched.
        self.assertFalse(schema._summary_appears("436", ["tạo 436,000 chu kỳ"]))

    def test_summary_does_not_require_or_restore_source_headings_or_trim_near_copy(self):
        document = golden_document()
        # A near-copy of a source sentence is allowed in summary wording, and the
        # thematic heading tree need not match source headings.
        document["blocks"].append({
            "id": "bn", "type": "theory", "provenance": "ai-generated",
            "text": "Sau reset, CPU đọc word 0 của bảng vector làm MSP và word 1 làm điểm vào Reset_Handler."})
        blocks, errors, warnings, facts = self.validate(document)
        self.assertEqual(errors, [])
        self.assertTrue(all(block["type"] != "heading" or block["provenance"] != "source"
                            for block in blocks))
        self.assertTrue(any(block["id"] == "bn" for block in blocks))

    def test_summary_requires_valid_scene_when_lesson_describes_process(self):
        document = golden_document(with_scene=False)
        _, errors, _, _ = self.validate(document)
        self.assertTrue(any("summary mode requires at least one valid scene" in e for e in errors))

        document = golden_document()
        document["scenes"][0]["caption"] = "Caption with <markup>"
        _, errors, _, _ = self.validate(document)
        self.assertTrue(any("summary mode requires at least one valid scene" in e for e in errors))
        self.assertTrue(any("markup" in e or "plain text" in e for e in errors))

        # Short general notes with no described process may omit scenes.
        lesson_md = "# Notes\n\nHôm nay học ba cách ghi nhớ.\n"
        blocks, errors, _, _ = self.validate(
            {"schema_version": 2, "blocks": [
                {"id": "h", "type": "heading", "provenance": "ai-generated", "title": "Tóm tắt", "level": 1},
                {"id": "t", "type": "theory", "provenance": "ai-generated",
                 "text": "Hôm nay học ba cách ghi nhớ."}]},
            md_text=lesson_md, source_texts={"lesson.md": lesson_md})
        self.assertEqual(errors, [])

    def test_summary_image_limit_degrades_extra_embedded_diagrams(self):
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            svg = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'
            for name in ("a.svg", "b.svg", "c.svg"):
                (directory / name).write_text(svg, encoding="utf-8")
            lesson_md = "# T\n\n![A](a.svg) ![B](b.svg) ![C](c.svg)\n"
            source_texts = {"lesson.md": lesson_md}
            cfg = dict(self.cfg)
            cfg["input"] = {**self.cfg["input"], "max_image_pixels": 20000000}
            blocks = [
                {"id": "h", "type": "heading", "provenance": "ai-generated", "title": "Tóm tắt", "level": 1},
                {"id": "t", "type": "theory", "provenance": "ai-generated", "text": "Học ba hình minh họa."},
            ]
            for name in ("a.svg", "b.svg", "c.svg"):
                blocks.append({"id": f"d{name[0]}", "type": "diagram", "provenance": "ai-generated",
                               "kind": "embedded", "asset_path": name, "caption": f"Hình {name[0]}"})
            raw_doc = wrap({"schema_version": 2, "blocks": blocks})
            result, errors, warnings, facts = stages.validate_response(
                raw_doc, lesson_md, directory, source_texts, cfg,
                scene_profile=stages.load_scene_profile("general"),
                profile_rules=stages.load_profile_rules("general"), mode="summary")
            self.assertEqual(errors, [])
            self.assertEqual(facts["images_used"], 2)
            self.assertEqual(facts["images_dropped"], 1)
            self.assertTrue(any("summary image limit exceeded" in w for w in warnings))
            self.assertEqual(sum(1 for b in result if b["type"] == "diagram" and b["kind"] == "embedded"), 2)
            self.assertEqual(sum(1 for b in result if b["type"] == "diagram" and b["kind"] == "reference"), 1)

    def test_summary_length_target_warns_but_records_facts(self):
        doc = {"schema_version": 2, "blocks": [
            {"id": "h", "type": "heading", "provenance": "ai-generated", "title": "Tóm tắt", "level": 1},
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "text": "Quá ngắn để đạt mục tiêu độ dài."}]}
        lesson_md = "# T\n\n" + " ".join(f"từ{i}" for i in range(200)) + "\n"
        source_texts = {"lesson.md": lesson_md}
        result, errors, warnings, facts = stages.validate_response(
            wrap(doc), lesson_md, STARTUP, source_texts, self.cfg,
            scene_profile=stages.load_scene_profile("general"),
            profile_rules=stages.load_profile_rules("general"), mode="summary")
        # Tokens invented (Quá/ngắn/...) are prose; the technical token check ignores them.
        self.assertEqual(errors, [])
        self.assertLess(facts["summary_fraction"], 0.15)
        self.assertTrue(any("summary length" in w for w in warnings))

    def test_full_mode_behaviour_unchanged_for_source_headings(self):
        # Full mode still rejects AI headings and missing source headings.
        document = {"schema_version": 2, "blocks": [
            {"id": "h", "type": "heading", "provenance": "ai-generated", "title": "Tóm tắt", "level": 1},
            {"id": "t", "type": "theory", "provenance": "source", "text": "Reset"}]}
        blocks, errors, _, _ = self.validate(document, mode="full")
        self.assertTrue(errors)
        self.assertTrue(any("provenance" in e or "heading" in e for e in errors))


class SummaryPipeline(unittest.TestCase):
    def setUp(self):
        patch_fixture_models_cache(self)

    def run_summary(self, lesson_path, replies):
        calls = []

        def answer(prompt, **kwargs):
            calls.append(prompt)
            on_start = kwargs.get("on_start")
            if on_start is not None:
                on_start()
            reply = replies.pop(0) if len(replies) > 1 else replies[0]
            if isinstance(reply, Exception):
                raise reply
            return {"text": reply, "session_id": f"summary-{len(calls)}",
                    "context_window": 1000000, "model": "test-model"}

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        events = []
        with patch("pipeline.stages.backend.run", side_effect=answer), \
                contextlib.redirect_stdout(io.StringIO()):
            path = run.main(lesson_path, events.append, output_root=Path(temp.name),
                            mode="summary")
        summary = json.loads((path.parent / "summary.json").read_text(encoding="utf-8"))
        return path, summary, events, calls

    def test_summary_pipeline_single_whole_lesson_request_and_records_facts(self):
        path, summary, events, calls = self.run_summary(STARTUP_LESSON, [wrap(golden_document())])
        self.assertEqual(len(calls), 1)
        self.assertNotIn("Bức tranh tổng thể", calls[0])
        self.assertIn("0x20005000", calls[0])
        self.assertIn("<lesson_context", calls[0])
        self.assertIn('"mode":"summary"', calls[0])
        self.assertIn('"source_words":6162', calls[0])
        self.assertEqual(summary["mode"], "summary")
        self.assertEqual(summary["status"], "done")
        self.assertFalse(summary["split"])
        self.assertEqual(summary["prompt_version"], "21")
        self.assertEqual(summary["pipeline_requests"], 1)
        self.assertEqual(len(summary["parts"]), 1)
        prompt_event = {event["step"]: event for event in summary["events"]}["prompt"]
        self.assertEqual(prompt_event["layers"], [
            "teaching", "summary_rules", "profile:embedded", "summary_profile:embedded",
            "contract", "scene_vocabulary:embedded"])
        self.assertEqual(prompt_event["mode"], "summary")
        validate = {event["step"]: event for event in summary["events"]}["validate"]
        self.assertEqual(validate["scenes_kept"], 1)
        self.assertEqual(validate["scenes_dropped"], 0)
        self.assertEqual(validate["images_used"], 0)
        self.assertGreater(validate["summary_words"], 0)
        self.assertEqual(validate["source_words"], 6162)
        document = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(document["blocks"][0]["id"], "b1")
        self.assertEqual(document["blocks"][0]["type"], "heading")
        self.assertEqual(document["scenes"][0]["id"], "s1")
        self.assertTrue((path.parent / "master_prompt.txt").is_file())

    def test_summary_placeholder_cause_with_invented_token_still_completes_with_errors(self):
        bad = wrap({"schema_version": 2, "blocks": [
            {"id": "t", "type": "theory", "provenance": "ai-generated",
             "text": "Thêm `R99` vào đây."}]})
        path, summary, events, calls = self.run_summary(STARTUP_LESSON, [bad])
        self.assertEqual(len(calls), 2)
        self.assertEqual(summary["status"], "done_with_errors")
        self.assertEqual(summary["mode"], "summary")
        self.assertEqual(len(summary["failed_parts"]), 1)
        self.assertIn("R99", summary["failed_parts"][0]["cause"])
        document = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(document["blocks"][0]["type"], "note")

    def test_summary_failed_placeholder_on_english_general_lesson_completes_with_errors(self):
        with tempfile.TemporaryDirectory() as raw:
            lesson = Path(raw) / "notes.md"
            lesson.write_text("# Lesson\nSource text.\n", encoding="utf-8")
            reply = {"text": "<<<BLOCKS\n{not json}\nBLOCKS>>>", "session_id": "s",
                     "context_window": 100000}
            events = []
            with patch("pipeline.stages.backend.run", return_value=reply), \
                    contextlib.redirect_stdout(io.StringIO()):
                path = run.main(lesson, events.append, output_root=Path(raw) / "out", mode="summary")
            summary = json.loads((path.parent / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "done_with_errors")
            document = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(document["blocks"][0]["type"], "note")
            self.assertIn("Section not generated", document["blocks"][0]["text"])

    def test_summary_retries_once_with_scene_errors_then_succeeds(self):
        missing_scene = wrap(golden_document(with_scene=False))
        good = wrap(golden_document())
        path, summary, events, calls = self.run_summary(STARTUP_LESSON, [missing_scene, good])
        self.assertEqual(len(calls), 2)
        self.assertIn("Your previous answer was rejected by validation", calls[1])
        self.assertIn("summary mode requires at least one valid scene", calls[1])
        self.assertEqual(summary["status"], "done")
        self.assertEqual(summary["pipeline_requests"], 2)
        self.assertEqual(summary["fix_rounds"], 1)

    def test_summary_failing_twice_becomes_re_runnable_placeholder(self):
        path, summary, events, calls = self.run_summary(
            C_ELF_LESSON, ["<<<BLOCKS\n{not json}\nBLOCKS>>>"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(summary["status"], "done_with_errors")
        self.assertEqual(summary["mode"], "summary")
        self.assertEqual(len(summary["failed_parts"]), 1)
        self.assertEqual(summary["failed_parts"][0]["heading"],
                         "Bài 02. Từ mã C đến ELF và BIN")
        document = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(document["blocks"]), 1)
        self.assertEqual(document["blocks"][0]["type"], "note")
        self.assertEqual(document["blocks"][0]["provenance"], "ai-generated")

    def test_summary_oversized_lesson_stops_at_context_budget_before_generation(self):
        # The pre-generation budget stop had no test: an oversized lesson must
        # fail before any provider request is made (no chaining, no retry).
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        tiny = Path(temp.name) / "models.json"
        tiny.write_text(json.dumps(
            {"opencode-go": {"models": {"deepseek-v4.1-flash": {"limit": {"context": 200}}}}}),
            encoding="utf-8")
        lesson = Path(temp.name) / "lesson.md"
        lesson.write_text("# Bài\n\n" + " ".join(f"từ{i}" for i in range(200)) + "\n",
                          encoding="utf-8")
        calls = []

        def answer(prompt, **kwargs):
            calls.append(prompt)
            return {"text": wrap(golden_document()), "session_id": "x",
                    "context_window": 200, "model": "m"}

        with patch("pipeline.stages.backend.run", side_effect=answer), \
                patch.object(opencode, "_MODELS_CACHE", tiny), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(RuntimeError) as raised:
                run.main(lesson, lambda *_: None, output_root=Path(temp.name),
                         mode="summary")
        self.assertIn("exceeds context budget", str(raised.exception))
        self.assertIn("window 200", str(raised.exception))
        self.assertEqual(calls, [])

    def test_summary_revalidation_reuses_saved_response_with_zero_requests(self):
        path, summary, events, calls = self.run_summary(STARTUP_LESSON, [wrap(golden_document())])
        with patch("pipeline.stages.backend.run", side_effect=AssertionError("no provider")), \
                contextlib.redirect_stdout(io.StringIO()):
            replay = run.revalidate(path.parent, path.parent.parent / "replay")
        self.assertEqual(json.loads(replay.read_text(encoding="utf-8"))["blocks"],
                         json.loads(path.read_text(encoding="utf-8"))["blocks"])
        replay_summary = json.loads((replay.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(replay_summary["mode"], "summary")
        self.assertEqual(replay_summary["pipeline_requests"], 0)


if __name__ == "__main__":
    unittest.main()
