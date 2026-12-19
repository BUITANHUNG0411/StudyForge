"""Offline tests for explicit subject profile selection and recorded-profile revalidation."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backends import opencode
from pipeline import run, stages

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
            "schema_version": 1, "id": "science-scene", "kind": "scene",
            "caption": "Science lesson", "block_ids": ["b"], "provenance": "ai-inferred",
            "entities": [
                {"id": "e0", "kind": "molecule", "label": "light", "provenance": "source"},
                {"id": "e1", "kind": "molecule", "label": "glucose", "provenance": "source"},
            ],
            "relations": [{"id": "r0", "kind": "converts", "from": "e0", "to": "e1",
                           "provenance": "ai-inferred"}],
            "steps": [{"caption": "Science lesson", "provenance": "ai-inferred",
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

    def test_selector_returns_coding_and_missing_profile_fails_clearly(self):
        self.assertEqual(stages.select_profile(object()), "coding")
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
                                       {"flow": {"stage2_timeout_s": 1}}, "s0", Path(directory), print)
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
                                       {"flow": {"stage2_timeout_s": 1}}, "s0", Path(directory), print,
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
            blocks_path = run.main(lesson, events.append, output_root=root / "runs")
        return blocks_path, events

    def test_fake_second_profile_is_selected_for_prompt_and_scene_vocabulary(self):
        blocks_path, _ = self.run_lesson(science_document())
        out = json.loads(blocks_path.read_text(encoding="utf-8"))
        self.assertEqual(out["blocks"], science_document()["blocks"])
        self.assertEqual(out["scenes"], science_document()["scenes"])
        summary = json.loads((blocks_path.parent / "summary.json").read_text(encoding="utf-8"))
        prompt_event = {event["step"]: event for event in summary["events"]}["prompt"]
        self.assertEqual(prompt_event["layers"],
                         ["teaching", "editorial", "core_rules", "profile:science",
                          "contract", "scene_vocabulary:science"])
        master = (blocks_path.parent / "master_prompt.txt").read_text(encoding="utf-8")
        self.assertIn("=== SUBJECT PROFILE: SCIENCE ===", master)
        self.assertIn("keep equations and units verbatim", master)
        self.assertIn("molecule:item", master)
        self.assertIn("converts:transforms", master)
        self.assertNotIn("file:item", master)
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
