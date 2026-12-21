"""Offline tests for explicit subject profile selection and recorded-profile revalidation."""
import contextlib
import io
import json
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from backends import opencode
from pipeline import run, stages
from tests.hermetic import patch_fixture_models_cache

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ROOT / "tests" / "fixtures" / "profiles"
SOURCE = "# Science lesson\n\nA molecule converts light into glucose.\n"


def response(doc):
    return "<<<BLOCKS" + json.dumps(doc) + "BLOCKS>>>"


def science_document():
    return {
        "schema_version": 2,
        "blocks": [{"id": "b", "type": "theory", "provenance": "source",
                    "text": "A molecule converts light into glucose."}],
        "scenes": [{
            "schema_version": 2, "id": "science-scene", "kind": "scene",
            "caption": "Science lesson", "block_ids": ["b"],
            "entities": [
                {"id": "e0", "kind": "molecule", "label": "light", "provenance": "source"},
                {"id": "e1", "kind": "molecule", "label": "glucose", "provenance": "source"},
            ],
            "relations": [{"id": "r0", "kind": "converts", "from": "e0", "to": "e1"}],
            "steps": [{"caption": "Science lesson",
                       "actions": [{"action": "introduce", "target": "e0"},
                                   {"action": "introduce", "target": "e1"},
                                   {"action": "introduce", "target": "r0"}]}],
        }],
    }


class ProfileSelection(unittest.TestCase):
    def setUp(self):
        self.coding = stages.load_scene_profile("coding")
        self.rules = stages.load_profile_rules("coding")
        self.cfg = stages.effective_config({})
        self.cfg["backend"]["model"] = None

    def test_selector_signals_general_and_coding_profiles(self):
        def lesson(text, extra=None):
            sources = {"lesson.md": text}
            sources.update(extra or {})
            return types.SimpleNamespace(path=Path("lesson.md"), sources=sources)

        cases = [
            (lesson("# Notes\n\nPlain prose with `x = 1`.\n"), "general",
             "no code fences, shell commands or source files"),
            (lesson("# Code\n\n```python\nx = 1\n```\n"), "coding", "code fences"),
            (lesson("# Commands\n\nRun `ls -la` in the folder.\n"), "coding", "shell commands"),
            (lesson("# Commands\n\n$ git status\n"), "coding", "shell commands"),
            (lesson("# Code\n\nA program.\n", {"main.c": "int main(void){return 0;}\n"}),
             "coding", "source files"),
            (lesson("# Embedded\n\nRun `arm-none-eabi-gcc -c main.c`.\n"), "embedded",
             "embedded toolchain"),
            (lesson("# Low level\n\n| GPFSEL1 | 0x04 |\n| GPSET0 | 0x1C |\n\nGPIO của vi điều khiển.\n"),
             "embedded", "embedded low-level signals"),
            (lesson("# Low level\n\nStartup linker script places .data and .bss in SRAM and Flash; register RCC is at 0x40021000.\n"),
             "embedded", "embedded low-level signals"),
            (lesson("# C program\n\nRun `gcc main.c -o app` and link with `ld` when needed.\n"),
             "coding", "shell commands"),
            (lesson("# C program\n\n$ gcc main.c -o app\n"), "coding", "shell commands"),
        ]
        for item, expected, reason in cases:
            with self.subTest(expected=expected, reason=reason):
                self.assertEqual(stages.select_profile(item), expected)
                self.assertEqual(stages.profile_reason(item), reason)
        self.assertEqual(stages.select_profile(object()), "general")
        self.assertEqual(stages.profile_reason(object()), "no code fences, shell commands or source files")
        gpio, = __import__("pipeline.inputs", fromlist=["load"]).load(
            ROOT / "samples" / "vi-gpio" / "lesson.md", self.cfg["input"])
        self.assertEqual(stages.select_profile(gpio), "embedded")
        self.assertEqual(stages.profile_reason(gpio), "embedded low-level signals")
        self.assertEqual(stages.profile_reason_code(gpio), "embedded_signals")

    def test_general_profile_loads_core_only_and_no_command_rules(self):
        self.assertEqual(stages.load_profile("general"),
                         (ROOT / "profiles" / "general.md").read_text(encoding="utf-8"))
        scene = stages.load_scene_profile("general")
        rules = stages.load_profile_rules("general")
        self.assertEqual(scene["profile"], "general")
        self.assertEqual(scene["entity_kinds"], {})
        self.assertEqual(scene["relation_kinds"], {})
        self.assertEqual(rules["profile"], "general")
        self.assertEqual(rules["command_words"], [])
        self.assertEqual(rules["scene_command_words"], [])
        self.assertEqual(rules["silent_on_success"], {"executables": [], "with_any_flag": {}})

    def test_embedded_and_coding_profiles_split_vocabulary_and_rules(self):
        coding_scene = stages.load_scene_profile("coding")
        embedded_scene = stages.load_scene_profile("embedded")
        self.assertEqual(set(coding_scene["entity_kinds"]), {"file", "tool", "process"})
        for kind in ("memory_region", "register", "device", "signal", "section", "symbol"):
            self.assertNotIn(kind, coding_scene["entity_kinds"])
            self.assertIn(kind, embedded_scene["entity_kinds"])
        self.assertEqual(embedded_scene["entity_kinds"]["register"], "data")
        self.assertEqual(embedded_scene["entity_kinds"]["memory_region"], "location")
        self.assertEqual(embedded_scene["relation_kinds"]["copies_to"], "transforms")
        coding_rules = stages.load_profile_rules("coding")
        embedded_rules = stages.load_profile_rules("embedded")
        for word in ("arm-none-eabi-gcc", "arm-none-eabi-objcopy", "openocd", "objcopy", "readelf"):
            self.assertIn(word, embedded_rules["command_words"])
            self.assertNotIn(word, coding_rules["command_words"])
        self.assertIn("mkdir", coding_rules["command_words"])
        self.assertIn("gcc", coding_rules["command_words"])
        self.assertIn("ld", coding_rules["command_words"])
        self.assertNotIn("gcc", embedded_rules["command_words"])
        self.assertNotIn("ld", embedded_rules["command_words"])
        self.assertIn("gcc", embedded_rules["scene_command_words"])
        self.assertIn("-E", embedded_rules["silent_on_success"]["with_any_flag"]["arm-none-eabi-gcc"])
        self.assertNotIn("arm-none-eabi-gcc", coding_rules["silent_on_success"]["with_any_flag"])
        self.assertIn("pinout", stages.load_profile("embedded"))
        self.assertNotIn("pinout", stages.load_profile("coding"))
        cfg = stages.effective_config({})
        cfg["backend"]["model"] = None
        docs = {"universal": "U", "profile": stages.load_profile("embedded"),
                "scene_vocabulary": embedded_scene}
        master, facts = stages.stage1("lesson", Path("."), {"lesson.md": "lesson"}, cfg,
                                      docs, lambda *_: None)
        self.assertIn("=== SUBJECT PROFILE: EMBEDDED ===", master)
        self.assertIn("register -> data", master)
        self.assertIn("memory_region -> location", master)
        self.assertNotIn("register:data", master)
        self.assertNotIn("memory_region:location", master)
        self.assertEqual(facts["layers"][2:], ["profile:embedded", "contract", "scene_vocabulary:embedded"])
        self.assertEqual(stages.profile_reason_code(types.SimpleNamespace(
            path=Path("lesson.md"), sources={"lesson.md": "# X\n\nRun `arm-none-eabi-gcc -c main.c`.\n"})),
            "embedded_toolchain")

    def test_selector_missing_profile_fails_clearly(self):
        with self.assertRaisesRegex(ValueError, "scene vocabulary profile is required"):
            stages.master_prompt("U", "P")
        with self.assertRaisesRegex(ValueError, "subject profile is required"):
            stages.master_prompt("U", None, self.cfg, self.coding)
        with self.assertRaisesRegex(ValueError, "scene vocabulary profile is required"):
            stages.stage1("lesson", Path("."), {"lesson.md": "lesson"}, self.cfg,
                          {"universal": "U", "profile": "P"}, lambda *_: None)
        with self.assertRaisesRegex(ValueError, "scene vocabulary profile is required"):
            stages.validate_response("<<<BLOCKS{}BLOCKS>>>", "lesson", ".", {"lesson.md": "lesson"}, {},
                                     profile_rules=stages.load_profile_rules("coding"))
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(stages.backend, "run", side_effect=AssertionError("provider called")):
            with self.assertRaisesRegex(ValueError, "scene vocabulary profile is required"):
                stages.stage2_and_gate("M", "lesson", "", Path(directory), {"lesson.md": "lesson"},
                                       {"flow": {"stage2_part_timeout_s": 5}}, "s0", Path(directory), print)
        with self.assertRaisesRegex(FileNotFoundError, "missing profile"):
            stages.load_scene_profile("absent")
        with self.assertRaisesRegex(ValueError, "invalid profile name"):
            stages.load_scene_profile("../coding")
        with self.assertRaisesRegex(ValueError, "profile rules are required"):
            stages.validate_response("<<<BLOCKS{}BLOCKS>>>", "lesson", ".", {"lesson.md": "lesson"}, {},
                                     scene_profile=self.coding)
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(stages.backend, "run", side_effect=AssertionError("provider called")):
            with self.assertRaisesRegex(ValueError, "profile rules are required"):
                stages.stage2_and_gate("M", "lesson", "", Path(directory), {"lesson.md": "lesson"},
                                       {"flow": {"stage2_part_timeout_s": 5}}, "s0", Path(directory), print,
                                       scene_profile=self.coding)

    def test_profile_rules_load_for_selected_profile_and_fail_clearly(self):
        self.assertEqual(self.rules["profile"], "coding")
        self.assertIn("mkdir", self.rules["silent_on_success"]["executables"])
        self.assertIn("-E", self.rules["silent_on_success"]["with_any_flag"]["gcc"])
        with patch.object(stages, "PROFILES_DIR", PROFILES):
            science = stages.load_profile_rules("science")
            self.assertEqual(science["profile"], "science")
            self.assertEqual(science["silent_on_success"]["executables"], [])
        with self.assertRaisesRegex(FileNotFoundError, "missing profile"):
            stages.load_profile_rules("absent")
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "bad.rules.v1.json").write_text(
                '{"schema_version": 1, "profile": "other", "command_words": [], '
                '"scene_command_words": [], "silent_on_success": {"executables": [], "with_any_flag": {}}}',
                encoding="utf-8")
            with patch.object(stages, "PROFILES_DIR", Path(directory)):
                with self.assertRaisesRegex(ValueError, "profile rules"):
                    stages.load_profile_rules("bad")


class SecondProfileEndToEnd(unittest.TestCase):
    def setUp(self):
        patch_fixture_models_cache(self)

    def run_lesson(self, document):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        lesson = root / "lesson.md"
        lesson.write_text(SOURCE, encoding="utf-8")
        events = []

        def answer(prompt, *, model, tools, **kwargs):
            self.assertEqual(tools, "")
            return {"text": response(document), "session_id": "science-stage2",
                    "context_window": 10000, "model": model}

        with patch.object(stages, "select_profile", return_value="science"), \
                patch.object(stages, "PROFILES_DIR", PROFILES), \
                patch.object(opencode, "run", side_effect=answer), \
                contextlib.redirect_stdout(io.StringIO()):
            blocks_path = run.main(lesson, events.append, output_root=root / "runs", mode="full")
        return blocks_path, events

    def test_fake_second_profile_is_selected_for_prompt_and_scene_vocabulary(self):
        blocks_path, _ = self.run_lesson(science_document())
        out = json.loads(blocks_path.read_text(encoding="utf-8"))
        expected = science_document()
        self.assertEqual([b["id"] for b in out["blocks"]], ["b1"])
        self.assertEqual([{k: v for k, v in b.items() if k != "id"} for b in out["blocks"]],
                         [{k: v for k, v in b.items() if k != "id"} for b in expected["blocks"]])
        self.assertEqual(out["scenes"][0]["id"], "s1")
        self.assertEqual(out["scenes"][0]["block_ids"], ["b1"])
        self.assertEqual({k: v for k, v in out["scenes"][0].items() if k not in ("id", "block_ids")},
                         {k: v for k, v in expected["scenes"][0].items() if k not in ("id", "block_ids")})
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        prompt_event = {event["step"]: event for event in summary["events"]}["prompt"]
        self.assertEqual(prompt_event["layers"],
                         ["teaching", "core_rules", "profile:science",
                          "contract", "scene_vocabulary:science"])
        self.assertEqual(prompt_event["profile"], "science")
        self.assertEqual(prompt_event["profile_reason"], "selected profile science")
        self.assertEqual(summary["profile"], "science")
        self.assertEqual(summary["profile_reason"], "selected profile science")
        master = (blocks_path.parent / "master_prompt.txt").read_text(encoding="utf-8")
        self.assertIn("=== SUBJECT PROFILE: SCIENCE ===", master)
        self.assertIn("keep equations and units verbatim", master)
        self.assertIn("molecule -> item", master)
        self.assertIn("converts -> transforms", master)
        self.assertNotIn("molecule:item", master)
        self.assertNotIn("converts:transforms", master)
        self.assertNotIn("file -> item", master)
        self.assertFalse(any("scene[0] dropped" in warning for warning in summary["warnings"]))

    def test_unselected_coding_kind_is_rejected_under_science_profile(self):
        doc = science_document()
        doc["scenes"][0]["entities"][0]["kind"] = "file"
        blocks_path, _ = self.run_lesson(doc)
        out = json.loads(blocks_path.read_text(encoding="utf-8"))
        self.assertEqual(out["scenes"][0]["kind"], "placeholder")
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertTrue(any("kind is not available to the selected profile" in warning
                            for warning in summary["warnings"]))

    def test_general_lesson_run_records_profile_and_reason(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        lesson = root / "notes.md"
        lesson.write_text("# Notes\n\nPlain prose only.\n", encoding="utf-8")
        document = {"schema_version": 2, "blocks": [
            {"id": "b", "type": "theory", "provenance": "source", "text": "Plain prose only."}]}
        events = []
        with patch.object(opencode, "run", return_value={
                "text": response(document), "session_id": "general-stage2",
                "context_window": 10000}), \
                contextlib.redirect_stdout(io.StringIO()):
            blocks_path = run.main(lesson, events.append, output_root=root / "runs", mode="full")
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        prompt_event = {event["step"]: event for event in summary["events"]}["prompt"]
        self.assertEqual(summary["profile"], "general")
        self.assertEqual(summary["profile_reason"], "no code fences, shell commands or source files")
        self.assertEqual(prompt_event["profile"], "general")
        self.assertEqual(prompt_event["layers"][2], "profile:general")
        self.assertEqual(prompt_event["layers"][4], "scene_vocabulary:general")
        master = (blocks_path.parent / "master_prompt.txt").read_text(encoding="utf-8")
        self.assertIn("=== SUBJECT PROFILE: GENERAL ===", master)
        self.assertNotIn("file:item", master)
        self.assertNotIn("file -> item", master)

    def test_revalidation_uses_recorded_second_profile(self):
        blocks_path, _ = self.run_lesson(science_document())
        before = blocks_path.read_bytes()
        with patch.object(stages, "PROFILES_DIR", PROFILES), \
                patch.object(stages, "select_profile", side_effect=AssertionError("reselect")), \
                patch.object(opencode, "run", side_effect=AssertionError("provider called")), \
                contextlib.redirect_stdout(io.StringIO()):
            replay = run.revalidate(blocks_path.parent, blocks_path.parent.parent / "replays")
        self.assertEqual(replay.read_bytes(), before)
        summary = json.loads((replay.parent / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["pipeline_requests"], 0)
        self.assertEqual(summary["ai_requests"], 0)
        self.assertFalse(any("no recorded scene profile" in warning
                             for warning in summary["warnings"]))
        self.assertEqual(json.loads(replay.read_text(encoding="utf-8"))["scenes"][0]["kind"], "scene")


if __name__ == "__main__":
    unittest.main()
