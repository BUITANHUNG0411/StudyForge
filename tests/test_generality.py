"""Offline checks that subject-agnostic prompt layers stay subject-agnostic."""
import re
import unittest
from pathlib import Path

from pipeline import contracts, schema, stages

ROOT = Path(__file__).resolve().parents[1]
SUBJECT_TERMS = (
    "mkdir", "cp", "gcc", "arm-none-eabi-gcc", "ld", "objcopy", "objdump",
    "readelf", "nm", "gdb", "openocd", "linker", "firmware", "STM32", "GPIO",
    "register", "hex",
)
SUBJECT_PHRASES = (
    "boot sequence", "compile/link chain", "compile/link", "register setup",
    "copy/clear loop", "register values", "illustrative terminal output",
    "terminal output",
)


def universal_rules():
    text = (ROOT / "profiles" / "universal.md").read_text(encoding="utf-8")
    match = re.search(r"^## Universal content rules \(all subjects\)\n(.*?)(?=^## |\Z)",
                      text, re.M | re.S)
    if match is None:
        raise AssertionError("universal content rules section not found")
    return match.group(1).strip()


def subject_agnostic_layers():
    cfg = stages.effective_config({})
    general_scene = contracts.scene_prompt(cfg["scene"], stages.load_scene_profile("general"))
    return {
        "teaching_preamble": stages.TEACHING_PREAMBLE,
        "universal_rules": universal_rules(),
        "output_contract": schema.SCHEMA_TEXT,
        "general_scene_vocabulary": general_scene,
        "general_profile": stages.load_profile("general"),
    }


class SubjectAgnosticPrompt(unittest.TestCase):
    def test_subject_agnostic_layers_contain_no_subject_specific_terms(self):
        for layer, text in subject_agnostic_layers().items():
            for term in SUBJECT_TERMS:
                with self.subTest(layer=layer, term=term):
                    self.assertIsNone(
                        re.search(r"(?i)(?<![A-Za-z0-9_-])" + re.escape(term) +
                                  r"(?![A-Za-z0-9_-])", text),
                        f"{term!r} appears in subject-agnostic layer {layer}",)

    def test_subject_agnostic_layers_have_no_coding_examples(self):
        for layer, text in subject_agnostic_layers().items():
            for phrase in SUBJECT_PHRASES:
                with self.subTest(layer=layer, phrase=phrase):
                    self.assertNotIn(phrase, text.lower())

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

    def test_command_specific_examples_stay_in_coding_profile(self):
        coding = stages.load_profile("coding")
        self.assertIn("mkdir", coding)
        self.assertIn("objcopy", coding)
        self.assertIn("boot sequence", coding)
        self.assertIn("compile/link chain", coding)
        self.assertIn("register setup", coding)
        self.assertIn("copy/clear loop", coding)
        self.assertIn("hex values, registers", coding)
        for phrase in SUBJECT_PHRASES:
            self.assertNotIn(phrase, universal_rules())
            self.assertNotIn(phrase, stages.TEACHING_PREAMBLE)
            self.assertNotIn(phrase, schema.SCHEMA_TEXT)
        self.assertNotIn("mkdir", universal_rules())
        self.assertNotIn("mkdir", stages.TEACHING_PREAMBLE)
        self.assertNotIn("mkdir", schema.SCHEMA_TEXT)

    def test_general_profile_is_minimal_core_only_with_no_commands(self):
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
        self.assertIn("Use only the core kinds; this profile adds none.", general_master)
        self.assertNotIn("profile_entity.kind", general_master)
        self.assertNotIn("file:item", general_master)
        self.assertNotIn("boot sequence", general_master)
        self.assertNotIn("register setup", general_master)
        self.assertLess(len(general_master), len(coding_master) - 1000)
