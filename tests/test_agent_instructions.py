"""Offline checks for agent-entry docs and generation instruction isolation."""
import json
import os
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from backends import opencode
from pipeline import doctor, run, stages
from tests.hermetic import fixture_models_cache

ROOT = Path(__file__).resolve().parents[1]


class AgentInstructions(unittest.TestCase):
    def test_universal_rules_live_in_profile_and_master_prompt_is_deterministic(self):
        text = (ROOT / "profiles" / "universal.md").read_text(encoding="utf-8")
        rules = run.universal_rules()
        self.assertEqual(rules, run.section(text, "Universal content rules (all subjects)"))
        self.assertNotIn("## Universal content rules (all subjects)",
                         (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))
        cfg = stages.effective_config({})
        master = stages.master_prompt(
            rules, stages.load_profile("coding"), cfg,
            stages.load_scene_profile("coding"))
        self.assertEqual(master, stages.master_prompt(
            rules, stages.load_profile("coding"), cfg,
            stages.load_scene_profile("coding")))
        self.assertIn("=== CORE CONTENT RULES ===", master)
        self.assertNotIn("EDITORIAL GUIDANCE", master)
        self.assertEqual(stages.PROMPT_VERSION, "20")

    def test_agents_is_single_entry_with_required_content_and_line_limit(self):
        lines = (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 80)
        text = "\n".join(lines)
        for phrase in (
            "Start every session",
            "Hard limits",
            "| Tier |",
            "`autonomous`",
            "docs/rules/workflow.md",
            "Product invariants",
            "## Commands",
            "Prerequisites:",
            "## Layout",
            "## Rule map",
            "profiles/universal.md",
        ):
            self.assertIn(phrase, text)

    def test_claude_is_pointer_and_opencode_config_skips_claude_and_rules(self):
        claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("AGENTS.md", claude)
        self.assertNotIn("Universal content rules", claude)
        self.assertLessEqual(len(claude.splitlines()), 5)

        raw = (ROOT / "opencode.json").read_text(encoding="utf-8")
        cfg = json.loads(raw)
        self.assertEqual(cfg.get("$schema"), "https://opencode.ai/config.json")
        self.assertNotIn("CLAUDE.md", raw)
        self.assertNotIn("docs/rules", raw)
        self.assertFalse(cfg.get("instructions"))

    def test_generation_environment_disables_claude_instructions_and_uses_private_server(self):
        import stat, tempfile
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "opencode"
            script.write_text(
                "#!/bin/sh\ncat >/dev/null\n"
                "printf '%s' \"$OPENCODE_DISABLE_CLAUDE_CODE_PROMPT|$OPENCODE_DISABLE_CLAUDE_CODE\" > \"$(dirname \"$0\")/env.txt\"\n"
                "printf '%s\\n' \"$@\" > \"$(dirname \"$0\")/args.txt\"\n"
                "printf '{\"text\":\"ok\"}'\n",
                encoding="utf-8")
            script.chmod(script.stat().st_mode | stat.S_IXUSR)
            with fixture_models_cache(), \
                    mock.patch.object(opencode, "_executable", return_value=str(script)):
                opencode.run("prompt", model="provider/model", idle_timeout=5, max_timeout=5,
                             log=lambda _m: None)
            env_values = (Path(directory) / "env.txt").read_text(encoding="utf-8").split("|")
            args = (Path(directory) / "args.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(env_values, ["1", "1"])
        self.assertIn("--standalone", args)

    def test_doctor_warns_when_opencode_global_instructions_or_config_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory) / ".config" / "opencode"
            base.mkdir(parents=True)
            (base / "AGENTS.md").write_text("global instructions", encoding="utf-8")
            (base / "opencode.json").write_text("{}", encoding="utf-8")
            with mock.patch.dict(os.environ, {"HOME": directory}), \
                    mock.patch.object(opencode, "detect", return_value={
                        "installed": True, "version": "1", "logged_in": True,
                        "executable": "/fake/opencode", "error": None}):
                rows = {row.label: row for row in doctor.checks()}
            warning = rows["OpenCode global instructions/config"]
            self.assertFalse(warning.ok)
            self.assertFalse(warning.required)
            self.assertIn("AGENTS.md", warning.detail)
            self.assertIn("opencode.json", warning.detail)
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.dict(os.environ, {"HOME": directory}), \
                mock.patch.object(opencode, "detect", return_value={
                    "installed": True, "version": "1", "logged_in": True,
                    "executable": "/fake/opencode", "error": None}):
            rows = {row.label: row for row in doctor.checks()}
        self.assertTrue(rows["OpenCode global instructions/config"].ok)


if __name__ == "__main__":
    unittest.main()
