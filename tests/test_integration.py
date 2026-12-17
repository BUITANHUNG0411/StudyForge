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
        self.assertIn("[MISSING] opencode", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_timeout_and_missing_login(self):
        with patch.object(opencode, "logged_in", return_value=False), \
             patch.object(doctor, "trial_compile", side_effect=subprocess.TimeoutExpired("xelatex", 1)), \
             patch.object(doctor, "font_ok", return_value=True), \
             patch.object(doctor.F, "static", return_value=True):
            rows = {row.label: row for row in doctor.checks()}
        self.assertFalse(rows["OpenCode login"].ok)
        self.assertEqual(rows["xelatex trial"].detail, "check timed out")
        self.assertFalse(rows["xelatex trial"].ok)

    def test_missing_render_packages_are_required_failure(self):
        with patch.object(doctor, "missing_packages", return_value=["tcolorbox.sty"]), \
             patch.object(doctor, "font_ok", return_value=True), \
             patch.object(doctor.F, "static", return_value=True), \
             patch.object(opencode, "logged_in", return_value=True), \
             patch.object(doctor, "trial_compile", return_value=(True, "")):
            rows = {row.label: row for row in doctor.checks()}
        row = rows["LaTeX renderer packages"]
        self.assertFalse(row.ok)
        self.assertTrue(row.required)
        self.assertIn("tcolorbox.sty", row.detail)

    def test_static_fallback_is_an_advisory(self):
        with patch.object(doctor.F, "static", side_effect=lambda name: name.startswith("DejaVu")), \
             patch.object(doctor, "font_ok", return_value=True), \
             patch.object(opencode, "logged_in", return_value=True), \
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

    def test_single_generation_render_and_repeat(self):
        block = {"id": "a", "type": "theory", "provenance": "source", "text": "Đèn"}
        response = "<<<BLOCKS" + json.dumps({"blocks": [block]}) + "BLOCKS>>>"

        def answer(prompt, *, model, tools, **kwargs):
            self.assertEqual(tools, "")  # Stage 2 is always tool-free
            if self.events:
                self.assertIn("master_prompt", [event["kind"] for event in self.events])
            return dict(text=response, session_id="stage2", context_window=10000, model=model)

        def render(renderer, title):
            renderer.manifest = [dict(id="a", provenance="source", badged=False)]
            pdf = renderer.out / "lesson.pdf"
            pdf.touch()
            return pdf

        with patch.object(opencode, "run", side_effect=answer), patch.object(run.Renderer, "build", render):
            pdf = self.invoke(self.observe)
            repeated = self.invoke(None)
        self.assertNotEqual(pdf.parent, repeated.parent)
        self.assertEqual([e["stage"] for e in self.events if e["kind"] == "stage"],
                         ["input", "stage1", "stage2", "render"])
        # One generation request by default: a single review round, no live retries.
        self.assertEqual([e["attempt"] for e in self.events if e["kind"] == "review_round"], [0])
        self.assertEqual([e["kind"] for e in self.events].count("warning"), 1)
        self.assertEqual([e["kind"] for e in self.events if e["kind"] in ("error", "done")], ["done"])
        self.assertEqual(self.events[-1]["pdf_path"], pdf)
        self.assertTrue(pdf.is_file())

    def test_provider_error_is_terminal_and_private(self):
        private = "private-account-diagnostic"
        from unittest.mock import Mock
        result = Mock(returncode=1)
        result.communicate.return_value = (private, private)
        with patch.object(opencode.subprocess, "Popen", return_value=result):
            with self.assertRaisesRegex(RuntimeError, "OpenCode generation failed"):
                self.invoke(self.observe)
        error = self.events[-1]
        self.assertEqual((error["kind"], error["stage"]), ("error", "stage2"))
        self.assertEqual(sum(e["kind"] in ("error", "done") for e in self.events), 1)
        self.assertNotIn(private, str(self.events))
        self.assertNotIn(private, error["log_path"].read_text())
        self.assertIn("ERROR [stage2]", error["log_path"].read_text())

    def test_placeholder_warning_survives_build_failure(self):
        blocks = [dict(id="d", type="diagram", kind="reference", caption="Ảnh", provenance="source")]
        with patch.object(run.stages, "stage1", return_value=("prompt", dict(context_window=1000, session_id="a"))), \
             patch.object(run.stages, "stage2_and_gate", return_value=(blocks, 0, {})), \
             patch("render.latex.fonts.static", return_value=("font.ttf", "")), \
             patch("render.latex.run", return_value=subprocess.CompletedProcess([], 1, "! build failure", "")):
            with self.assertRaisesRegex(RuntimeError, "build failure"):
                self.invoke(self.observe)
        warning = next(e for e in self.events if e["kind"] == "warning"
                       and "diagram degraded" in e.get("message", ""))
        error = self.events[-1]
        self.assertEqual(warning["kind"], "warning")
        self.assertIn("diagram degraded", warning["message"])
        self.assertEqual(error["kind"], "error")
        self.assertIn(warning["message"], error["log_path"].read_text())
        render_step = next(e for e in reversed(self.events) if e.get("kind") == "step")
        self.assertEqual((render_step["step"], render_step["status"]), ("render", "failed"))
        self.assertIn("build failure", render_step["message"])

    def test_failed_run_persists_partial_summary_usage_and_validation_errors(self):
        def answer(prompt, *, model, tools, **kwargs):
            return dict(text="<<<BLOCKS\n{not json}\nBLOCKS>>>", session_id="s1",
                        context_window=10000, model=model,
                        requested_model=model, actual_model="deepseek-v4.1-flash",
                        provider="opencode-go",
                        tokens={"input": 120, "output": 30, "reasoning": 4, "cache_read": 5, "cache_write": 6},
                        cost=0.012, usage_reported=True, cost_reported=True,
                        auxiliary_requests=None, elapsed_s=1.25)
        with patch.object(opencode, "run", side_effect=answer):
            with self.assertRaises(RuntimeError):
                self.invoke(self.observe)
        error = self.events[-1]
        self.assertEqual(error["kind"], "error")
        self.assertTrue(error["validation_errors"])
        summary_path = error["output_dir"] / "summary.json"
        self.assertTrue(summary_path.is_file())
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], "failed")
        self.assertEqual(summary["stage"], "stage2")
        self.assertEqual(summary["requested_model"], "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(summary["actual_model"], "deepseek-v4.1-flash")
        self.assertEqual(summary["model"], "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(summary["pipeline_requests"], 1)
        self.assertEqual(summary["ai_requests"], 1)
        self.assertIsNone(summary["auxiliary_requests"])
        self.assertFalse(summary["auxiliary_requests_reported"])
        self.assertEqual(summary["fix_rounds"], 0)
        self.assertEqual(summary["tokens"], {"input": 120, "output": 30, "reasoning": 4,
                                             "cache_read": 5, "cache_write": 6})
        self.assertTrue(summary["tokens_reported"])
        self.assertEqual(summary["reported_cost"], 0.012)
        self.assertTrue(summary["cost_reported"])
        self.assertGreaterEqual(summary["elapsed_s"], 0)
        self.assertEqual(summary["validation_errors"], error["validation_errors"])
        self.assertEqual(summary["warnings"], ["missing or unusable asset: led.png"])
        self.assertEqual(error["summary"], summary)
        self.assertFalse((error["output_dir"] / "lesson.pdf").exists())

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
