"""Recorded eval-run regressions for schema errors, headings, command captions and prompt contract."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import contracts, scenes, schema, stages

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "eval_v16_live"
V18_FIXTURES = ROOT / "tests" / "fixtures" / "eval_v18_live"
PROFILES = ROOT / "tests" / "fixtures" / "profiles"
SCENE_SOURCE = (ROOT / "tests" / "fixtures" / "scenes" / "lesson.md").read_text(encoding="utf-8")
CODING_RULES = stages.load_profile_rules("coding")
GENERAL_RULES = stages.load_profile_rules("general")


def recorded(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def recorded_v18(name):
    return (V18_FIXTURES / name).read_text(encoding="utf-8")


class RecordedEvalRegressions(unittest.TestCase):
    def validate_recorded(self, raw, lesson_name, profile_name="coding"):
        lesson_dir = ROOT / "samples" / "eval"
        md = (lesson_dir / lesson_name).read_text(encoding="utf-8")
        out = {}
        blocks, errors, warnings, facts = stages.validate_response(
            raw, md, lesson_dir, {lesson_name: md}, {}, document_out=out,
            scene_profile=stages.load_scene_profile(profile_name),
            profile_rules=stages.load_profile_rules(profile_name))
        self.assertEqual(errors, [])
        return out, warnings, blocks

    def test_recorded_04_math_scene_validates_and_is_kept(self):
        out, warnings, _blocks = self.validate_recorded(
            recorded("04-maths-formulas.attempt0.raw.txt"), "04-maths-formulas.md")
        self.assertEqual(out["scenes"][0]["kind"], "scene")
        self.assertEqual(out["scenes"][0]["id"], "scene_quadratic")
        self.assertEqual(out["scenes"][0]["schema_version"], 2)
        self.assertNotIn("provenance", out["scenes"][0])
        self.assertFalse(any("scene[0] dropped" in warning for warning in warnings))

    def test_recorded_03_schema_errors_log_every_error_with_path(self):
        raw = recorded("03-git-linux.attempt0.raw.txt")
        out, warnings, blocks = self.validate_recorded(raw, "03-git-linux.md")
        self.assertEqual(out["scenes"][0]["kind"], "placeholder")
        self.assertIn('scene[0] filled missing kind with "scene"', warnings)
        self.assertTrue(any("scene[0] dropped" in warning and
                            "command-like caption must be verbatim from source" in warning
                            for warning in warnings))
        self.assertFalse(any("'kind' is a required property" in warning for warning in warnings))
        cp = next(b for b in blocks if b.get("id") == "t-cp-missing")
        self.assertEqual(cp["output"], "cp: cannot stat 'missing.txt': No such file or directory")
        self.assertNotIn("output_state", cp)
        doc = schema.parse_document(raw)
        scene = doc["scenes"][0]
        scene.pop("kind", None)
        scene.pop("caption", None)
        broken = "<<<BLOCKS" + json.dumps(doc, ensure_ascii=False) + "BLOCKS>>>"
        _out, warnings, _blocks = self.validate_recorded(broken, "03-git-linux.md")
        warning = next(w for w in warnings if "scene[0] dropped" in w)
        self.assertNotIn("'kind' is a required property at scenes[0]", warning)
        self.assertIn("'caption' is a required property at scenes[0]", warning)

    def test_recorded_v18_03_missing_kind_is_filled_but_other_errors_still_drop(self):
        raw = recorded_v18("03-git-linux.attempt0.raw.txt")
        doc = schema.parse_document(raw)
        self.assertNotIn("kind", doc["scenes"][0])
        out, warnings, _blocks = self.validate_recorded(raw, "03-git-linux.md", "coding")
        self.assertEqual(out["scenes"][0]["kind"], "placeholder")
        self.assertIn('scene[0] filled missing kind with "scene"', warnings)
        drop = next(w for w in warnings if "scene[0] dropped" in w)
        self.assertIn("kind is not available to the selected profile", drop)
        self.assertNotIn("'kind' is a required property", drop)

    def test_recorded_06_command_like_caption_validates_under_general_profile(self):
        raw = recorded_v18("06-long-lab.attempt0.raw.txt")
        out, warnings, _blocks = self.validate_recorded(raw, "06-long-lab.md", "general")
        self.assertEqual(out["scenes"][0]["kind"], "scene")
        self.assertEqual(out["scenes"][0]["id"], "s_procedure")
        self.assertFalse(any("scene[0] dropped" in warning for warning in warnings))
        out_coding, warnings_coding, _blocks = self.validate_recorded(raw, "06-long-lab.md", "coding")
        self.assertEqual(out_coding["scenes"][0]["kind"], "placeholder")
        self.assertTrue(any("command-like caption must be verbatim from source" in warning
                            for warning in warnings_coding))

    def test_constant_fields_filled_only_when_missing_and_nothing_else_repaired(self):
        # Legacy v1 scene with explicit schema_version 1: filling kind still validates.
        legacy_doc = schema.parse_document(recorded("04-maths-formulas.attempt0.raw.txt"))
        legacy_doc["scenes"][0].pop("kind")
        raw = "<<<BLOCKS" + json.dumps(legacy_doc, ensure_ascii=False) + "BLOCKS>>>"
        out, warnings, _blocks = self.validate_recorded(raw, "04-maths-formulas.md")
        self.assertEqual(out["scenes"][0]["kind"], "scene")
        self.assertEqual(out["scenes"][0]["schema_version"], 2)
        self.assertIn('scene[0] filled missing kind with "scene"', warnings)
        # An otherwise valid v2 scene missing both constant fields is kept.
        doc = schema.parse_document(recorded_v18("06-long-lab.attempt0.raw.txt"))
        scene = doc["scenes"][0]
        scene.pop("kind")
        scene.pop("schema_version")
        raw = "<<<BLOCKS" + json.dumps(doc, ensure_ascii=False) + "BLOCKS>>>"
        out, warnings, _blocks = self.validate_recorded(raw, "06-long-lab.md", "general")
        self.assertEqual(out["scenes"][0]["kind"], "scene")
        self.assertEqual(out["scenes"][0]["schema_version"], 2)
        self.assertIn('scene[0] filled missing kind with "scene"', warnings)
        self.assertIn("scene[0] filled missing schema_version with 2", warnings)
        # Legacy-provenance payload with no version is ambiguous and stays unfilled.
        legacy = schema.parse_document(recorded("04-maths-formulas.attempt0.raw.txt"))
        legacy["scenes"][0].pop("schema_version")
        legacy["scenes"][0]["provenance"] = "ai-inferred"
        raw_legacy = "<<<BLOCKS" + json.dumps(legacy, ensure_ascii=False) + "BLOCKS>>>"
        out, warnings, _blocks = self.validate_recorded(raw_legacy, "04-maths-formulas.md")
        self.assertEqual(out["scenes"][0]["kind"], "placeholder")
        self.assertNotIn("scene[0] filled missing schema_version with 2", warnings)
        self.assertTrue(any("'schema_version' is a required property at scenes[0]" in warning
                            for warning in warnings))
        # Missing caption is not repaired even when kind is filled.
        broken = schema.parse_document(recorded("04-maths-formulas.attempt0.raw.txt"))
        broken["scenes"][0].pop("kind")
        broken["scenes"][0].pop("caption")
        raw_broken = "<<<BLOCKS" + json.dumps(broken, ensure_ascii=False) + "BLOCKS>>>"
        out, warnings, _blocks = self.validate_recorded(raw_broken, "04-maths-formulas.md")
        self.assertEqual(out["scenes"][0]["kind"], "placeholder")
        self.assertIn('scene[0] filled missing kind with "scene"', warnings)
        self.assertTrue(any("'caption' is a required property at scenes[0]" in warning
                            for warning in warnings))

    def test_schema_unknown_property_key_is_not_echoed_in_warning(self):
        doc = schema.parse_document(recorded("03-git-linux.attempt0.raw.txt"))
        secret_key = "<svg onload=alert(1)> C:\\Users\\Alice\\notes.txt"
        doc["scenes"][0][secret_key] = "leak"
        broken = "<<<BLOCKS" + json.dumps(doc, ensure_ascii=False) + "BLOCKS>>>"
        _out, warnings, _blocks = self.validate_recorded(broken, "03-git-linux.md")
        warning = next(w for w in warnings if "scene[0] dropped" in w)
        self.assertIn("Additional properties are not allowed at scenes[0]", warning)
        self.assertNotIn(secret_key, warning)
        self.assertNotIn("svg onload", warning)

    def test_recorded_06_restored_chapter_heading_precedes_summary(self):
        out, warnings, _blocks = self.validate_recorded(
            recorded("06-long-lab.attempt0.raw.txt"), "06-long-lab.md")
        self.assertTrue(any("source heading h2 restored from source (missing parent)" in warning
                            for warning in warnings))
        blocks = out["blocks"]
        summary_index = next(i for i, b in enumerate(blocks)
                             if b.get("type") == "note" and b.get("role") == "summary"
                             and b.get("title") == "Procedure")
        heading = blocks[summary_index - 1]
        self.assertEqual(heading.get("type"), "heading")
        self.assertEqual(heading.get("title"), "Procedure")
        self.assertEqual(heading.get("level"), 2)
        self.assertEqual(out["scenes"][0]["kind"], "scene")
        self.assertEqual(out["scenes"][0]["id"], "scene-procedure")

    def test_recorded_06_rerun_scene_with_legacy_provenance_is_kept(self):
        raw = recorded("06-long-lab-rerun.attempt0.raw.txt")
        legacy_scene = schema.parse_document(raw)["scenes"][0]
        self.assertEqual(legacy_scene["schema_version"], 1)
        self.assertTrue(all(r["provenance"] == "source" for r in legacy_scene["relations"]))
        self.assertEqual(legacy_scene["steps"][-1]["provenance"], "source")
        out, warnings, _blocks = self.validate_recorded(raw, "06-long-lab.md")
        scene = out["scenes"][0]
        self.assertEqual(scene["kind"], "scene")
        self.assertEqual(scene["id"], "scene_procedure")
        self.assertEqual(scene["schema_version"], 2)
        self.assertNotIn("provenance", scene)
        self.assertTrue(all("provenance" not in relation for relation in scene["relations"]))
        self.assertTrue(all("provenance" not in step for step in scene["steps"]))
        self.assertTrue(all(entity.get("provenance") == "source" for entity in scene["entities"]))
        self.assertFalse(any("scene[0] dropped" in warning for warning in warnings))


class CaptionAndContractRegressions(unittest.TestCase):
    def test_coding_caption_with_absent_command_and_flags_is_dropped(self):
        scene = json.loads((ROOT / "tests" / "fixtures" / "scenes" / "vocabulary.json").read_text())
        scene["steps"][0]["caption"] = "Run gcc --bogus-flag now."
        errors = scenes.validate(scene, {"lesson.md": SCENE_SOURCE},
                                 stages.effective_config({})["scene"],
                                 profile=stages.load_scene_profile("coding"),
                                 profile_rules=CODING_RULES)
        self.assertTrue(any("command-like caption must be verbatim from source" in e for e in errors))

    def test_science_profile_is_unaffected_by_coding_command_words(self):
        scene = {
            "schema_version": 2, "id": "science-scene", "kind": "scene",
            "caption": "gcc reads main.c", "block_ids": ["b"],
            "entities": [{"id": "e", "kind": "item", "label": "main.c", "provenance": "source"}],
            "relations": [],
            "steps": [{"caption": "gcc reads main.c",
                       "actions": [{"action": "introduce", "target": "e"}]}],
        }
        with patch.object(stages, "PROFILES_DIR", PROFILES):
            science_rules = stages.load_profile_rules("science")
            science_profile = stages.load_scene_profile("science")
        limits = stages.effective_config({})["scene"]
        self.assertEqual(scenes.validate(scene, {"lesson.md": SCENE_SOURCE}, limits,
                                         profile=science_profile, profile_rules=science_rules), [])
        coding_errors = scenes.validate(scene, {"lesson.md": SCENE_SOURCE}, limits,
                                        profile=stages.load_scene_profile("coding"),
                                        profile_rules=CODING_RULES)
        self.assertTrue(any("command-like caption must be verbatim from source" in e
                            for e in coding_errors))

    def test_prompt_scene_contract_and_example_show_all_required_fields(self):
        prompt = contracts.scene_prompt(stages.effective_config({})["scene"],
                                        stages.load_scene_profile("coding"))
        self.assertIn('schema_version:2', prompt)
        self.assertIn('kind:"scene"', prompt)
        self.assertIn('Only entities carry provenance', prompt)
        example = json.loads(contracts.SCENE_EXAMPLE)
        required = contracts.load("scene.v2.schema.json")["$defs"]["scene"]["required"]
        for field in required:
            self.assertIn(field, example)
        self.assertEqual(example["kind"], "scene")
        self.assertNotIn("provenance", example)
        self.assertTrue(all("provenance" not in relation for relation in example["relations"]))
        self.assertTrue(all("provenance" not in step for step in example["steps"]))
        self.assertEqual(contracts.scene_errors(example), [])
        self.assertEqual(len(example["steps"]), 2)
        self.assertEqual([a["action"] for a in example["steps"][0]["actions"]],
                         ["introduce", "introduce"])
        self.assertEqual(example["steps"][1]["actions"],
                         [{"action": "introduce", "target": "r"}])
        self.assertLessEqual({e["kind"] for e in example["entities"]}, contracts.CORE_ENTITY_KINDS)
        self.assertLessEqual({r["kind"] for r in example["relations"]}, contracts.CORE_RELATION_KINDS)
        self.assertEqual(stages.PROMPT_VERSION, "19")
