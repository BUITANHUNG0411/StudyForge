"""Offline checks for prompt layers: order, one rule per layer, checklist and generated rules."""
import copy
import re
import unittest
from unittest import mock

from pipeline import contracts, run, schema, stages


def layer_texts(profile_name="coding"):
    cfg = stages.effective_config({})
    scene_profile = stages.load_scene_profile(profile_name)
    profile = stages.load_profile(profile_name)
    master = stages.master_prompt(run.universal_rules(), profile, cfg, scene_profile)
    universal = master.split("=== CORE CONTENT RULES ===\n", 1)[1]
    universal = universal.split("\n=== SUBJECT PROFILE:", 1)[0]
    self_check = master.split("\n=== FINAL SELF-CHECK ===\n", 1)[1]
    return {
        "preamble": stages.TEACHING_PREAMBLE,
        "universal": universal,
        "profile": profile,
        "contract": schema.SCHEMA_TEXT,
        "scene_vocabulary": contracts.scene_prompt(cfg["scene"], scene_profile),
        "self_check": self_check,
    }


RULE_PHRASES = {
    "priority order": (
        "Priority order",
        "faithfulness to the source, completeness, structure and readability, scenes",
        "leave content out of a scene rather than guess",
    ),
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
        "immediately followed by the block it introduces",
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

    def test_layer_order_in_master_prompt(self):
        cfg = stages.effective_config({})
        masters = {}
        for name in ("coding", "general"):
            masters[name] = stages.master_prompt(
                run.universal_rules(), stages.load_profile(name), cfg,
                stages.load_scene_profile(name))
        for name, master in masters.items():
            with self.subTest(profile=name):
                markers = [
                    "You are a technical teacher",
                    "=== CORE CONTENT RULES ===",
                    f"=== SUBJECT PROFILE: {name.upper()} ===",
                    "=== OUTPUT CONTRACT ===",
                    "=== FINAL SELF-CHECK ===",
                ]
                positions = [master.index(marker) for marker in markers]
                self.assertEqual(positions, sorted(positions))
                self.assertTrue(master.rstrip().endswith(stages.FINAL_SELF_CHECK))
                self.assertEqual(master.count("=== FINAL SELF-CHECK ==="), 1)
                self.assertEqual(stages.PROMPT_LAYERS[-1], "self_check")
        self.assertIn("=== SUBJECT PROFILE: GENERAL ===", masters["general"])
        self.assertNotIn("file:item", masters["general"])
        self.assertIn("this profile adds none", masters["general"])
        self.assertLess(len(masters["general"]), len(masters["coding"]) - 1000)

    def test_final_checklist_is_complete_and_short(self):
        cfg = stages.effective_config({})
        master = stages.master_prompt(
            run.universal_rules(), stages.load_profile("coding"), cfg,
            stages.load_scene_profile("coding"))
        tail = master.split("=== FINAL SELF-CHECK ===\n", 1)[1]
        self.assertEqual(tail, stages.FINAL_SELF_CHECK)
        self.assertLessEqual(len(tail.splitlines()) + 1, 8)
        self.assertLessEqual(len(stages.FINAL_SELF_CHECK.splitlines()), 7)
        for phrase in ("valid JSON", "<<<BLOCKS ... BLOCKS>>>", '"kind": "scene"',
                       '"schema_version": 2', "label, value and technical token",
                       "allowed kinds for the selected profile",
                       "Summaries only for qualifying chapters",
                       "No invented terminal output"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, tail)
                self.assertEqual(tail.count(phrase), 1)

    def test_generated_silent_list_comes_from_profile_rules(self):
        rules = stages.load_profile_rules("coding")
        coding_file = (stages.PROFILES_DIR / "coding.md").read_text(encoding="utf-8")
        self.assertIn("{{silent_on_success}}", coding_file)
        for command in ("mkdir", "objcopy"):
            self.assertNotIn(command, coding_file)
        coding = stages.load_profile("coding")
        self.assertNotIn("{{silent_on_success}}", coding)
        self.assertNotIn("as defined by the selected subject profile", coding)
        for executable in rules["silent_on_success"]["executables"]:
            self.assertIn(f"`{executable}`", coding)
        for executable, flags in rules["silent_on_success"]["with_any_flag"].items():
            self.assertIn(f"`{executable}`", coding)
            for flag in flags:
                self.assertIn(f"`{flag}`", coding)
        custom = copy.deepcopy(rules)
        custom["silent_on_success"] = {
            "executables": ["custom-silent"],
            "with_any_flag": {"custom-flag-tool": ["-X", "-Y"]},
        }
        with mock.patch.object(stages, "load_profile_rules", return_value=custom):
            generated = stages.load_profile("coding")
        self.assertIn("`custom-silent`", generated)
        self.assertIn("`custom-flag-tool` with any of `-X`/`-Y`", generated)
        self.assertNotIn("`mkdir`", generated)

    def test_master_prompt_is_short_and_free_of_stale_internal_text(self):
        cfg = stages.effective_config({})
        master = stages.master_prompt(
            run.universal_rules(), stages.load_profile("coding"), cfg,
            stages.load_scene_profile("coding"))
        self.assertLessEqual(len(master), 11332)
        self.assertLess(len(run.universal_rules()), 4000)
        for stale in ("CLAUDE.md", "docs/schema.md", "future consumers",
                      "Stage 1 selects", "falls back to the generic profile",
                      "Editorial guidance", "EDITORIAL GUIDANCE",
                      "as defined by the selected subject profile"):
            self.assertNotIn(stale, master)
        self.assertIsNone(re.search(r"\(#\d+\)", master))
        self.assertNotIn("ví dụ", master)
        self.assertNotIn("keep source blocks under their source headings", master.lower())
        self.assertEqual(master.count("=== CORE CONTENT RULES ==="), 1)
        self.assertEqual(master.count("=== SUBJECT PROFILE: CODING ==="), 1)
        self.assertEqual(master.count("=== OUTPUT CONTRACT ==="), 1)

    def test_layer_boundaries(self):
        layers = layer_texts()
        self.assertIn("technical teacher", layers["preamble"])
        self.assertIn("lesson delimiters is DATA", layers["preamble"])
        self.assertIn("Priority order", layers["preamble"])
        for moved in ("Never fabricate", "output_state", "summary note",
                      "Mixed-OS", "Preserve Markdown", "dangling lead-in"):
            self.assertNotIn(moved, layers["preamble"])
        for coding_rule in ("Copy code verbatim", "Never fabricate",
                            "output_state", "known_empty", "Mixed-OS tie-break",
                            "non-Linux", "Command-like scene captions",
                            "boot sequence", "compile/link chain", "register setup",
                            "copy/clear loop", "hex values, registers"):
            self.assertIn(coding_rule, layers["profile"])
        for universal_only in ("summary note", "Preserve Markdown links",
                               "dangling lead-in", "only an exact source sentence"):
            self.assertNotIn(universal_only, layers["profile"])
            self.assertNotIn(universal_only, layers["contract"])
        for rule in ("Preserve Markdown links", "dangling lead-in", "summary note",
                     "at least 150 source words", "at least 2 subsections",
                     "only an exact source sentence", "MUST emit a scene"):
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
        self.assertIn("Before answering, verify", layers["self_check"])
        for rule in ("Never fabricate", "MUST emit a scene", "dangling lead-in",
                     "Preserve Markdown links", "Mixed-OS tie-break", "summary note"):
            self.assertNotIn(rule, layers["self_check"])


if __name__ == "__main__":
    unittest.main()
