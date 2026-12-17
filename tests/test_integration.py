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

from backends import claude_code
from pipeline import doctor, run


class DoctorTests(unittest.TestCase):
    def test_silent_import(self):
        result = subprocess.run([sys.executable, "-c", "import pipeline.doctor; print('returned')"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "returned\n")
        self.assertEqual(result.stderr, "")

    def test_missing_executables_cli(self):
        with tempfile.TemporaryDirectory() as empty:
            result = subprocess.run([sys.executable, "-m", "pipeline.doctor"],
                                    env={**os.environ, "PATH": empty}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("[MISSING] claude", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_timeout_and_missing_login(self):
        with patch.object(claude_code, "logged_in", return_value=False), \
             patch.object(doctor, "trial_compile", side_effect=subprocess.TimeoutExpired("xelatex", 1)), \
             patch.object(doctor, "font_ok", return_value=True), \
             patch.object(doctor.F, "static", return_value=True):
            rows = {row.label: row for row in doctor.checks()}
        self.assertFalse(rows["Claude login"].ok)
        self.assertEqual(rows["xelatex trial"].detail, "check timed out")
        self.assertFalse(rows["xelatex trial"].ok)

    def test_static_fallback_is_an_advisory(self):
        with patch.object(doctor.F, "static", side_effect=lambda name: name.startswith("DejaVu")), \
             patch.object(doctor, "font_ok", return_value=True), \
             patch.object(claude_code, "logged_in", return_value=True), \
             patch.object(doctor, "trial_compile", return_value=(True, "")):
            rows = list(doctor.checks())
        warning = next(row for row in rows if row.label == "text preferred static font")
        self.assertFalse(warning.ok)
        self.assertFalse(warning.required)
        output = io.StringIO()
        with patch.object(doctor, "checks", return_value=[warning]), contextlib.redirect_stdout(output):
            self.assertEqual(doctor.main(), 0)
        for term in ("warn", "Noto Serif", "using fallback", "DejaVu Serif"):
            self.assertIn(term, output.getvalue())

    def test_cli_exit_codes(self):
        for ok in (False, True):
            with patch.object(doctor, "checks", return_value=[doctor.Check("sample", ok, True, "")]), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(doctor.main(), int(not ok))


class PipelineTests(unittest.TestCase):
    def setUp(self):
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
            return run.main(self.lesson, callback, output_root=self.root / "runs")

    def test_prompt_retry_render_and_repeat(self):
        block = {"id": "a", "type": "theory", "provenance": "source", "text": "Đèn"}
        response = "<<<BLOCKS" + json.dumps({"blocks": [block]}) + "BLOCKS>>>"

        def answer(prompt, *, tools, **kwargs):
            if tools == "Skill":
                text = "```\nSummarize.\n```"
            else:
                if self.events:
                    self.assertIn("master_prompt", [event["kind"] for event in self.events])
                text = response if "previous answer" in prompt else "invalid"
            return dict(text=text, session_id=tools or "stage2", context_window=10000)

        def render(renderer, title):
            renderer.manifest = [dict(id="a", provenance="source", badged=False)]
            pdf = renderer.out / "lesson.pdf"
            pdf.touch()
            return pdf

        with patch.object(claude_code, "run", side_effect=answer), patch.object(run.Renderer, "build", render):
            pdf = self.invoke(self.observe)
            repeated = self.invoke(None)
        self.assertNotEqual(pdf.parent, repeated.parent)
        self.assertEqual([e["stage"] for e in self.events if e["kind"] == "stage"],
                         ["input", "stage1", "stage2", "render"])
        self.assertEqual([e["attempt"] for e in self.events if e["kind"] == "review_round"], [0, 1])
        self.assertEqual([e["kind"] for e in self.events].count("warning"), 1)
        self.assertEqual([e["kind"] for e in self.events if e["kind"] in ("error", "done")], ["done"])
        self.assertEqual(self.events[-1]["pdf_path"], pdf)
        self.assertTrue(pdf.is_file())

    def test_provider_error_is_terminal_and_private(self):
        private = "private-account-diagnostic"
        from unittest.mock import Mock
        result = Mock(returncode=1)
        result.communicate.return_value = (private, private)
        with patch.object(claude_code.subprocess, "Popen", return_value=result):
            with self.assertRaisesRegex(RuntimeError, "Claude generation failed"):
                self.invoke(self.observe)
        error = self.events[-1]
        self.assertEqual((error["kind"], error["stage"]), ("error", "stage1"))
        self.assertEqual(sum(e["kind"] in ("error", "done") for e in self.events), 1)
        self.assertNotIn(private, str(self.events))
        self.assertNotIn(private, error["log_path"].read_text())
        self.assertIn("ERROR [stage1]", error["log_path"].read_text())

    def test_placeholder_warning_survives_build_failure(self):
        blocks = [dict(id="d", type="diagram", kind="reference", caption="Ảnh", provenance="source")]
        with patch.object(run.stages, "stage1", return_value=("prompt", dict(context_window=1000, session_id="a"))), \
             patch.object(run.stages, "stage2_and_gate", return_value=(blocks, 0, {})), \
             patch("render.latex.fonts.static", return_value=("font.ttf", "")), \
             patch("render.latex.run", return_value=subprocess.CompletedProcess([], 1, "! build failure", "")):
            with self.assertRaisesRegex(RuntimeError, "build failure"):
                self.invoke(self.observe)
        warning, error = self.events[-2:]
        self.assertEqual(warning["kind"], "warning")
        self.assertIn("diagram degraded", warning["message"])
        self.assertEqual(error["kind"], "error")
        self.assertIn(warning["message"], error["log_path"].read_text())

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
