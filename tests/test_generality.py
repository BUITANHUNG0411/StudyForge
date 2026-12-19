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

    def test_command_specific_examples_stay_in_coding_profile(self):
        coding = stages.load_profile("coding")
        self.assertIn("mkdir", coding)
        self.assertIn("objcopy", coding)
        self.assertNotIn("mkdir", universal_rules())
        self.assertNotIn("mkdir", stages.TEACHING_PREAMBLE)
        self.assertNotIn("mkdir", schema.SCHEMA_TEXT)
