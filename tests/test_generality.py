"""Offline checks that subject-agnostic prompt layers stay subject-agnostic."""
import re
import unittest
from pathlib import Path

from pipeline import schema, stages

ROOT = Path(__file__).resolve().parents[1]
SUBJECT_TERMS = (
    "mkdir", "cp", "gcc", "arm-none-eabi-gcc", "ld", "objcopy", "objdump",
    "readelf", "nm", "gdb", "openocd", "linker", "firmware", "STM32", "GPIO",
)


def universal_rules():
    text = (ROOT / "profiles" / "universal.md").read_text(encoding="utf-8")
    match = re.search(r"^## Universal content rules \(all subjects\)\n(.*?)(?=^## |\Z)",
                      text, re.M | re.S)
    if match is None:
        raise AssertionError("universal content rules section not found")
    return match.group(1).strip()


class SubjectAgnosticPrompt(unittest.TestCase):
    def test_subject_agnostic_layers_contain_no_subject_specific_terms(self):
        layers = {
            "teaching_preamble": stages.TEACHING_PREAMBLE,
            "universal_rules": universal_rules(),
            "output_contract": schema.SCHEMA_TEXT,
        }
        for layer, text in layers.items():
            for term in SUBJECT_TERMS:
                with self.subTest(layer=layer, term=term):
                    self.assertIsNone(
                        re.search(r"(?i)(?<![A-Za-z0-9_-])" + re.escape(term) +
                                  r"(?![A-Za-z0-9_-])", text),
                        f"{term!r} appears in subject-agnostic layer {layer}",)

    def test_subject_agnostic_layers_have_no_language_specific_lead_in(self):
        layers = {
            "teaching_preamble": stages.TEACHING_PREAMBLE,
            "universal_rules": universal_rules(),
            "output_contract": schema.SCHEMA_TEXT,
        }
        for layer, text in layers.items():
            with self.subTest(layer=layer):
                self.assertNotIn("ví dụ", text.lower())
                self.assertNotIn("ví dụ", text)
        self.assertIn("dangling lead-in", universal_rules())

    def test_command_specific_examples_stay_in_subject_profiles(self):
        coding = stages.load_profile("coding")
        embedded = stages.load_profile("embedded")
        self.assertIn("mkdir", coding)
        self.assertIn("gcc", coding)
        self.assertNotIn("objcopy", coding)
        self.assertNotIn("pinout", coding)
        self.assertIn("objcopy", embedded)
        self.assertIn("pinout", embedded)
        self.assertIn("register", embedded)
        self.assertNotIn("register", coding)
        for term in ("mkdir", "objcopy", "arm-none-eabi-gcc", "pinout"):
            self.assertNotIn(term, universal_rules())
            self.assertNotIn(term, stages.TEACHING_PREAMBLE)
            self.assertNotIn(term, schema.SCHEMA_TEXT)

    def test_general_profile_is_minimal_core_only_and_no_commands(self):
        profile_file = (ROOT / "profiles" / "general.md").read_text(encoding="utf-8")
        scene = stages.load_scene_profile("general")
        rules = stages.load_profile_rules("general")
        self.assertEqual(scene["profile"], "general")
        self.assertEqual(scene["entity_kinds"], {})
        self.assertEqual(scene["relation_kinds"], {})
        self.assertEqual(rules["profile"], "general")
        self.assertEqual(rules["command_words"], [])
        self.assertEqual(rules["scene_command_words"], [])
        self.assertEqual(rules["silent_on_success"], {"executables": [], "with_any_flag": {}})
        self.assertLessEqual(len(profile_file.splitlines()), 4)
        cfg = stages.effective_config({})
        coding_master = stages.master_prompt(
            universal_rules(), stages.load_profile("coding"), cfg,
            stages.load_scene_profile("coding"))
        general_master = stages.master_prompt(
            universal_rules(), stages.load_profile("general"), cfg, scene)
        self.assertIn("=== SUBJECT PROFILE: GENERAL ===", general_master)
        self.assertNotIn("file:item", general_master)
        self.assertNotIn("file -> item", general_master)
        self.assertLess(len(general_master), len(coding_master) - 1000)
