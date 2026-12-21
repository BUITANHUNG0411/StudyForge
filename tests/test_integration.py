import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from backends import opencode
from pipeline import doctor, run
from tests.hermetic import patch_fixture_models_cache


class DoctorTests(unittest.TestCase):
    def test_silent_import(self):
        result = subprocess.run([sys.executable, "-c", "import pipeline.doctor; print('returned')"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "returned\n")
        self.assertEqual(result.stderr, "")

    def test_missing_executables_cli(self):
        with tempfile.TemporaryDirectory() as empty, tempfile.TemporaryDirectory() as home:
            result = subprocess.run([sys.executable, "-m", "pipeline.doctor"],
                                    env={**os.environ, "PATH": empty, "HOME": home,
                                         "XDG_CONFIG_HOME": home, "XDG_CACHE_HOME": home},
                                    capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[MISSING] opencode", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_timeout_and_missing_login(self):
        with patch.object(opencode.shutil, "which", return_value="/fake/opencode"), \
                patch.object(opencode, "_version", return_value=("9.8.7", None)), \
                patch.object(opencode, "_EXECUTABLE", None):
            with patch.object(opencode, "logged_in", return_value=False):
                rows = {row.label: row for row in doctor.checks()}
            self.assertFalse(rows["OpenCode login"].ok)
            self.assertEqual(rows["OpenCode login"].detail, "run `opencode auth login`")
            with patch.object(opencode, "logged_in",
                              side_effect=subprocess.TimeoutExpired("opencode", 1)):
                rows = {row.label: row for row in doctor.checks()}
            self.assertEqual(rows["OpenCode login"].detail, "check timed out")
            self.assertFalse(rows["OpenCode login"].ok)

    def test_cli_exit_codes(self):
        for ok in (False, True):
            with patch.object(doctor, "checks", return_value=[doctor.Check("sample", ok, True, "")]), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(doctor.main(), int(not ok))


class PipelineTests(unittest.TestCase):
    def setUp(self):
        patch_fixture_models_cache(self)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.lesson = self.root / "bài.md"
        self.lesson.write_text("# Đèn\n![Missing](led.png)\n", encoding="utf-8")
        self.events = []

    def observe(self, event):
        self.assertTrue(event["log_path"].is_file())
        if event["kind"] == "master_prompt":
            self.assertEqual(event["text"], (event["output_dir"] / "master_prompt.txt").read_text())
        self.events.append(event)

    def invoke(self, callback):
        with contextlib.redirect_stdout(io.StringIO()):
            return run.main(self.lesson, callback, output_root=self.root / "runs", mode="full")

    def test_single_generation_blocks_and_repeat(self):
        block = {"id": "a", "type": "theory", "provenance": "source", "text": "Đèn"}
        response = "<<<BLOCKS" + json.dumps({"blocks": [block]}) + "BLOCKS>>>"

        def answer(prompt, *, model, tools, **kwargs):
            self.assertEqual(tools, "")  # Stage 2 is always tool-free
            if self.events:
                self.assertIn("master_prompt", [event["kind"] for event in self.events])
            return dict(text=response, session_id="stage2", context_window=10000, model=model)

        with patch.object(opencode, "run", side_effect=answer):
            blocks_path = self.invoke(self.observe)
            repeated = self.invoke(None)
        self.assertNotEqual(blocks_path.parent, repeated.parent)
        self.assertEqual([e["stage"] for e in self.events if e["kind"] == "stage"],
                         ["input", "stage1", "stage2"])
        # One generation request by default: a single review round, no live retries.
        self.assertEqual([e["attempt"] for e in self.events if e["kind"] == "review_round"], [0])
        self.assertEqual([e["kind"] for e in self.events].count("warning"), 1)
        self.assertEqual([e["kind"] for e in self.events if e["kind"] in ("error", "done")], ["done"])
        self.assertEqual(self.events[-1]["blocks_path"], blocks_path)
        self.assertTrue(blocks_path.is_file())
        self.assertEqual(blocks_path.name, "blocks.json")
        for path in (blocks_path, repeated):
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"schema_version": 2, "blocks": [dict(block, id="b1")]})

    def test_provider_error_is_terminal_and_private(self):
        private = "private-account-diagnostic"
        import stat
        script = self.root / "fake-opencode"
        script.write_text(f"#!/bin/sh\ncat >/dev/null\necho '{private}' >&2\nexit 1\n",
                          encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        with patch.object(opencode, "_executable", return_value=str(script)):
            with self.assertRaisesRegex(RuntimeError, "OpenCode generation failed"):
                self.invoke(self.observe)
        error = self.events[-1]
        self.assertEqual((error["kind"], error["stage"]), ("error", "stage2"))
        self.assertEqual(sum(e["kind"] in ("error", "done") for e in self.events), 1)
        self.assertNotIn(private, str(self.events))
        self.assertNotIn(private, error["log_path"].read_text())
        self.assertIn("ERROR [stage2]", error["log_path"].read_text())

    def test_part_validation_failure_completes_with_errors_and_persists_usage(self):
        calls = []

        def answer(prompt, *, model, tools, **kwargs):
            calls.append(1)
            return dict(text="<<<BLOCKS\n{not json}\nBLOCKS>>>", session_id=f"s{len(calls)}",
                        context_window=10000, model=model,
                        requested_model=model, actual_model="deepseek-v4.1-flash",
                        provider="opencode-go",
                        tokens={"input": 120, "output": 30, "reasoning": 4, "cache_read": 5, "cache_write": 6},
                        cost=0.012, usage_reported=True, cost_reported=True,
                        auxiliary_requests=None, elapsed_s=1.25)
        with patch.object(opencode, "run", side_effect=answer):
            blocks_path = self.invoke(self.observe)
        self.assertEqual(len(calls), 2)
        done = self.events[-1]
        self.assertEqual(done["kind"], "done")
        self.assertEqual(len(done["failed_parts"]), 1)
        summary_path = blocks_path.parent / "summary.json"
        self.assertTrue(summary_path.is_file())
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "done_with_errors")
        self.assertEqual(summary["requested_model"], "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(summary["actual_model"], "deepseek-v4.1-flash")
        self.assertEqual(summary["model"], "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(summary["pipeline_requests"], 2)
        self.assertEqual(summary["ai_requests"], 2)
        self.assertIsNone(summary["auxiliary_requests"])
        self.assertFalse(summary["auxiliary_requests_reported"])
        self.assertEqual(summary["fix_rounds"], 1)
        self.assertEqual(summary["tokens"], {"input": 240, "output": 60, "reasoning": 8,
                                             "cache_read": 10, "cache_write": 12})
        self.assertTrue(summary["tokens_reported"])
        self.assertEqual(summary["reported_cost"], 0.024)
        self.assertTrue(summary["cost_reported"])
        self.assertGreaterEqual(summary["elapsed_s"], 0)
        self.assertEqual(summary["warnings"], [
            "missing or unusable asset: led.png",
            "part 1 (Đèn) failed: parse error: Expecting property name enclosed in double "
            "quotes: line 1 column 2 (char 1); placeholder inserted",
        ])
        self.assertEqual(done["summary"], summary)
        self.assertTrue(blocks_path.is_file())
        blocks = json.loads(blocks_path.read_text(encoding="utf-8"))["blocks"]
        placeholder = next(b for b in blocks if b["id"] == summary["failed_parts"][0]["block_id"])
        self.assertEqual(placeholder["type"], "note")
        self.assertEqual(blocks[0]["type"], "heading")
        self.assertEqual(blocks[0]["title"], "Đèn")
        self.assertIn("parse error", summary["failed_parts"][0]["cause"])

    def test_cancelled_run_persists_partial_summary(self):
        with patch.object(opencode, "run", side_effect=RuntimeError("Run cancelled")):
            with self.assertRaises(RuntimeError):
                self.invoke(self.observe)
        error = self.events[-1]
        self.assertEqual(error["stage"], "stage2")
        summary = json.loads((error["output_dir"] / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "cancelled")
        self.assertEqual(summary["pipeline_requests"], 1)
        self.assertEqual(summary["requested_model"], "opencode-go/deepseek-v4.1-flash")
        self.assertIsNone(summary["actual_model"])
        self.assertFalse(summary["tokens_reported"])
        self.assertIsNone(summary["auxiliary_requests"])

    def test_missing_input_closes_log(self):
        self.lesson.unlink()
        with patch.object(Path, "open", autospec=True, side_effect=Path.open) as opened:
            with self.assertRaises(FileNotFoundError):
                self.invoke(self.observe)
        self.assertTrue(opened.called)
        self.assertEqual(self.events[-1]["kind"], "error")
        fds = Path("/proc/self/fd")
        if fds.exists():
            self.assertFalse(any(fd.resolve() == self.events[-1]["log_path"] for fd in fds.iterdir()))
