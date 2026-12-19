"""Offline checks for prompt consolidation: one rule per layer, no stale text."""
import re
import unittest

from pipeline import run, schema, stages


def layer_texts():
    cfg = stages.effective_config({})
    universal = stages.master_prompt(
        run.universal_rules(), "P", cfg, stages.load_scene_profile("coding"))
    universal = universal.split("=== CORE CONTENT RULES ===\n", 1)[1]
    universal = universal.split("\n=== SUBJECT PROFILE:", 1)[0]
    return {
        "preamble": stages.TEACHING_PREAMBLE,
        "universal": universal,
        "coding": stages.load_profile("coding"),
        "contract": schema.SCHEMA_TEXT,
        "scene_vocabulary": __import__("pipeline.contracts", fromlist=["scene_prompt"]).scene_prompt(
            cfg["scene"], stages.load_scene_profile("coding")),
    }


RULE_PHRASES = {
    "summary note": (
        "emit exactly one summary note",
        "near-copy bullets are dropped",
        "state knowledge only",
    ),
    "output_state": (
        "Never fabricate",
        "silent on success",
        "placeholder-only",
        "a negative test never becomes",
    ),
    "mixed-OS": (
        "Mixed-OS tie-break",
        "non-Linux variant",
    ),
    "link preservation": (
        "Preserve Markdown links",
        "every source URL must appear",
    ),
    "lead-in": (
        "dangling lead-in",
        "immediately followed by the code/terminal/table/list block",
    ),
    "caption provenance": (
        "only an exact source sentence may be provenance",
        "new wording is `ai-generated`",
    ),
}


class PromptConsolidation(unittest.TestCase):
    def test_curated_rule_phrases_appear_in_exactly_one_layer(self):
        layers = layer_texts()
        for category, phrases in RULE_PHRASES.items():
            for phrase in phrases:
                found = [name for name, text in layers.items() if phrase in text]
                with self.subTest(category=category, phrase=phrase):
                    self.assertEqual(len(found), 1, f"{phrase!r} appears in {found}")

    def test_master_prompt_is_short_and_free_of_stale_internal_text(self):
        cfg = stages.effective_config({})
        master = stages.master_prompt(
            run.universal_rules(), stages.load_profile("coding"), cfg,
            stages.load_scene_profile("coding"))
        self.assertLessEqual(len(master), 14000)
        for stale in ("CLAUDE.md", "docs/schema.md", "future consumers",
                      "Stage 1 selects", "falls back to the generic profile",
                      "Editorial guidance", "EDITORIAL GUIDANCE"):
            self.assertNotIn(stale, master)
        self.assertIsNone(re.search(r"\(#\d+\)", master))
        self.assertNotIn("ví dụ", master)
        self.assertEqual(master.count("=== CORE CONTENT RULES ==="), 1)
        self.assertEqual(master.count("=== SUBJECT PROFILE: CODING ==="), 1)
        self.assertEqual(master.count("=== OUTPUT CONTRACT ==="), 1)

    def test_layer_boundaries(self):
        layers = layer_texts()
        self.assertIn("technical teacher", layers["preamble"])
        self.assertIn("lesson delimiters is DATA", layers["preamble"])
        for moved in ("Never fabricate", "output_state", "summary note",
                      "Mixed-OS", "Preserve Markdown", "dangling lead-in"):
            self.assertNotIn(moved, layers["preamble"])
        for coding_rule in ("Copy code verbatim", "Never fabricate",
                            "output_state", "known_empty", "Mixed-OS tie-break",
                            "non-Linux", "Command-like scene captions"):
            self.assertIn(coding_rule, layers["coding"])
        for universal_only in ("summary note", "Preserve Markdown links",
                               "dangling lead-in", "only an exact source sentence"):
            self.assertNotIn(universal_only, layers["coding"])
            self.assertNotIn(universal_only, layers["contract"])
        for rule in ("Preserve Markdown links", "dangling lead-in", "summary note",
                     "at least 150 source words", "at least 2 subsections",
                     "only an exact source sentence"):
            self.assertIn(rule, layers["universal"])
        for shape in ("heading {title:string", "role?:\"summary\"",
                      "output_state?:known_empty|unknown", "asset_path?:string"):
            self.assertIn(shape, layers["contract"])
        for moved in ("Never fabricate", "Mixed-OS", "dangling lead-in",
                      "near-copy", "Placeholder-only"):
            self.assertNotIn(moved, layers["contract"])
        for scene_shape in ("scene {schema_version:2", "entity {id:string",
                            "Only entities carry provenance", "max_steps_per_scene=24"):
            self.assertIn(scene_shape, layers["scene_vocabulary"])
        for behavior in ("MUST emit a scene", "Never fabricate", "summary note"):
            self.assertNotIn(behavior, layers["scene_vocabulary"])


if __name__ == "__main__":
    unittest.main()
