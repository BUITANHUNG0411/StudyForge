"""Offline checks for agent-entry docs and generation instruction isolation."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from backends import opencode
from pipeline import doctor, run, stages

ROOT = Path(__file__).resolve().parents[1]


class AgentInstructions(unittest.TestCase):
    def test_universal_rules_moved_byte_for_byte_and_master_prompt_unchanged(self):
        universal = (ROOT / "profiles" / "universal.md").read_bytes()
        self.assertEqual(
            hashlib.sha256(universal).hexdigest(),
            "d681946c084cd21eebfaf15cbd88b8c0ab7f8e6bef945d24d0ac76c84a659c70",
        )
        rules = run.universal_rules()
        self.assertEqual(
            hashlib.sha256(rules.encode("utf-8")).hexdigest(),
            "4c0742e6c38a102a23640eb101a69f67892daaafe936087f84d30784adc246d2",
        )
        self.assertNotIn("## Universal content rules (all subjects)",
                         (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))

        cfg = stages.effective_config({})
        master = stages.master_prompt(
            rules, stages.load_profile("coding"), cfg,
            stages.load_scene_profile("coding"))
        encoded = master.encode("utf-8")
        self.assertEqual(len(encoded), 26214)
        self.assertEqual(
            hashlib.sha256(encoded).hexdigest(),
            "330de2c089636e7b442e95450c3a890cd90133905b78cafab8e5db97c14c3793",
        )
        self.assertEqual(stages.PROMPT_VERSION, "17")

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
        captured = {}
        process = mock.Mock(pid=4, returncode=0)
        process.communicate.return_value = ('{"text": "ok"}', "")

        def fake_popen(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["env"] = kwargs.get("env")
            return process

        with mock.patch.object(opencode.subprocess, "Popen", side_effect=fake_popen):
            opencode.run("prompt", model="provider/model", timeout=5, log=lambda _m: None)
        self.assertEqual(captured["env"].get("OPENCODE_DISABLE_CLAUDE_CODE_PROMPT"), "1")
        self.assertEqual(captured["env"].get("OPENCODE_DISABLE_CLAUDE_CODE"), "1")
        self.assertIn("--standalone", captured["cmd"])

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
