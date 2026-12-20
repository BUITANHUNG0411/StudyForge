"""Offline adapter interface, detection and selection tests."""
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import threading
import unittest
from unittest import mock

import backends
from backends import opencode
from backends.base import Adapter, CONTEXT_FLOOR
from pipeline import run
from tests.hermetic import fixture_models_cache


class InterfaceConformance(unittest.TestCase):
    def test_opencode_implements_adapter_interface(self):
        self.assertIsInstance(opencode, Adapter)
        for name in ("detect", "list_models", "available_models", "context_window", "run"):
            self.assertTrue(callable(getattr(opencode, name)))
        self.assertEqual(opencode.NAME, "opencode")

    def test_registry_rejects_unknown_adapter(self):
        with self.assertRaisesRegex(ValueError, "unknown adapter 'absent'"):
            backends.get_adapter("absent")

    def test_run_accepts_lesson_files_and_cancel_and_returns_events_raw(self):
        import stat, tempfile
        with tempfile.TemporaryDirectory() as directory:
            raw = json.dumps({"type": "text", "sessionID": "ses_1",
                              "part": {"type": "text", "text": "ok"}})
            script = Path(directory) / "opencode"
            script.write_text("#!/bin/sh\ncat >/dev/null\nprintf '%s' '" + raw + "'\n", encoding="utf-8")
            script.chmod(script.stat().st_mode | stat.S_IXUSR)
            cancel = threading.Event()
            with fixture_models_cache(), \
                    mock.patch.object(opencode, "_executable", return_value=str(script)):
                result = opencode.run("prompt", {"lesson.md": "source"}, cancel,
                                      model="provider/model", idle_timeout=5, max_timeout=5)
        self.assertEqual(result["text"], "ok")
        self.assertEqual(result["raw_response"], raw)
        self.assertEqual(result["events"], [json.loads(raw)])
        self.assertEqual(result["session_id"], "ses_1")

    def test_cancel_event_reaps_process_tree(self):
        import stat, tempfile
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "opencode"
            script.write_text("#!/bin/sh\ncat >/dev/null\nsleep 60\n", encoding="utf-8")
            script.chmod(script.stat().st_mode | stat.S_IXUSR)
            cancel = threading.Event()
            cancel.set()
            with mock.patch.object(opencode, "_executable", return_value=str(script)):
                with self.assertRaisesRegex(RuntimeError, "Run cancelled"):
                    opencode.run("prompt", cancel=cancel, model="provider/model",
                                 idle_timeout=5, max_timeout=5)


class Detection(unittest.TestCase):
    def fake_executable(self, directory, body):
        path = Path(directory) / "opencode"
        path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return path

    def test_found_reports_version_login_and_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.fake_executable(directory, '''if [ "$1" = "--version" ]; then
  echo "opencode v9.8.7"
  exit 0
fi
if [ "$1" = "auth" ]; then
  echo "credential stored"
  exit 0
fi
exit 1
''')
            with mock.patch.dict(os.environ, {"PATH": directory}):
                status = opencode.detect()
                rows = backends.detect_adapters()
        self.assertTrue(status["installed"])
        self.assertEqual(status["version"], "9.8.7")
        self.assertTrue(status["logged_in"])
        self.assertEqual(status["executable"], str(path))
        self.assertIsNone(status["error"])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["adapter"], "opencode")
        self.assertTrue(rows[0]["installed"])

    def test_missing_executable_is_reported_without_raising(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.dict(os.environ, {"PATH": directory}):
                status = opencode.detect()
        self.assertFalse(status["installed"])
        self.assertIsNone(status["version"])
        self.assertIsNone(status["executable"])
        self.assertIsNone(status["logged_in"])

    def test_version_failure_is_reported_without_raising(self):
        with tempfile.TemporaryDirectory() as directory:
            self.fake_executable(directory, '''if [ "$1" = "--version" ]; then
  echo "broken" >&2
  exit 2
fi
exit 0
''')
            with mock.patch.dict(os.environ, {"PATH": directory}):
                status = opencode.detect()
        self.assertTrue(status["installed"])
        self.assertIsNone(status["version"])
        self.assertIn("version check failed", status["error"])

    def test_list_models_and_context_window_use_local_cache_only(self):
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "models.json"
            cache.write_text(json.dumps({
                "prov": {"models": {"m1": {"limit": {"context": 64000}}, "m2": {}}}
            }), encoding="utf-8")
            with mock.patch.object(opencode, "_MODELS_CACHE", cache), \
                    mock.patch.object(opencode, "_MODELS_LIST_CACHE", {}):
                self.assertEqual(opencode.list_models(), ["prov/m1", "prov/m2"])
                self.assertEqual(opencode.context_window("prov/m1"), 64000)
                self.assertEqual(opencode.context_window("prov/m2", log=lambda _m: None), CONTEXT_FLOOR)
            missing = Path(directory) / "missing.json"
            with mock.patch.object(opencode, "_MODELS_CACHE", missing), \
                    mock.patch.object(opencode, "_MODELS_LIST_CACHE", {}):
                self.assertIsNone(opencode.list_models())

    def test_available_models_uses_documented_command_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.fake_executable(directory, '''if [ "$1" = "--standalone" ] && [ "$2" = "models" ]; then
  printf 'z/prov-b\\nopencode-go/deepseek-v4.1-flash\\nz/prov-b\\n'
  exit 0
fi
exit 2
''')
            with mock.patch.object(opencode, "_AVAILABLE_MODELS_CACHE", {}):
                self.assertEqual(opencode.available_models(str(path)),
                                 ["opencode-go/deepseek-v4.1-flash", "z/prov-b"])
            with mock.patch.object(opencode, "_AVAILABLE_MODELS_CACHE", {}):
                self.assertEqual(opencode.available_models(str(path)),
                                 ["opencode-go/deepseek-v4.1-flash", "z/prov-b"])
            failing = self.fake_executable(directory, "exit 3\n")
            with mock.patch.object(opencode, "_AVAILABLE_MODELS_CACHE", {}):
                self.assertIsNone(opencode.available_models(str(failing)))


class Selection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.lesson = self.root / "lesson.md"
        self.lesson.write_text("# Lesson\nSource text.\n", encoding="utf-8")
        self.output_root = self.root / "runs"

    def invoke(self, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return run.main(self.lesson, output_root=self.output_root, **kwargs)

    def test_unknown_adapter_model_and_empty_model_are_rejected(self):
        with mock.patch.object(opencode, "run", side_effect=AssertionError("provider called")):
            with self.assertRaisesRegex(ValueError, "unknown adapter 'absent'"):
                self.invoke(adapter="absent")
            with mock.patch.object(opencode, "list_models", return_value=["provider/known"]):
                with self.assertRaisesRegex(ValueError, "unknown model 'provider/unknown'"):
                    self.invoke(model="provider/unknown")
                with self.assertRaisesRegex(ValueError, "invalid model"):
                    self.invoke(model="")
        self.assertFalse(self.output_root.exists())

    def test_explicit_adapter_and_model_are_passed_without_fallback(self):
        calls = []

        class FakeAdapter:
            NAME = "fake"
            EXECUTABLE = "fake-cli"
            DISPLAY_NAME = "Fake"
            CONTEXT_FLOOR = 1000

            def detect(self):
                return {"installed": True, "version": "1", "logged_in": True,
                        "executable": "/fake", "error": None}

            def list_models(self):
                return ["model-x"]

            def context_window(self, model, log=print):
                return 1000

            def run(self, prompt, lesson_files=None, cancel=None, *, model, tools="",
                    idle_timeout, max_timeout, log=print, on_start=None, on_progress=None):
                calls.append((prompt, lesson_files, model, tools, cancel))
                raise RuntimeError("fake adapter failed")

        fake = FakeAdapter()
        with mock.patch.dict(backends.ADAPTERS, {"fake": fake}), \
                mock.patch.object(opencode, "run", side_effect=AssertionError("fallback called")):
            with self.assertRaisesRegex(RuntimeError, "fake adapter failed"):
                self.invoke(adapter="fake", model="model-x")
        self.assertEqual(len(calls), 1)
        prompt, lesson_files, model, tools, cancel = calls[0]
        self.assertEqual(lesson_files, {"lesson.md": "# Lesson\nSource text.\n"})
        self.assertEqual((model, tools, cancel), ("model-x", "", None))
        self.assertIsNone(cancel)

    def test_validate_model_accepts_custom_model_from_signed_in_providers(self):
        with mock.patch.object(opencode, "list_models", return_value=["provider/known"]), \
                mock.patch.object(opencode, "available_models", return_value=["custom/model"]):
            self.assertEqual(backends.validate_model("opencode", "custom/model"), "custom/model")
        with mock.patch.object(opencode, "list_models", return_value=["provider/known"]), \
                mock.patch.object(opencode, "available_models", return_value=[]):
            with self.assertRaisesRegex(ValueError, "unknown model 'custom/model'"):
                backends.validate_model("opencode", "custom/model")


if __name__ == "__main__":
    unittest.main()
