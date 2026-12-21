"""Provider lifecycle tests without provider credentials or network access."""
import json
import os
import stat
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from backends import opencode
from pipeline import cancellation
from tests.hermetic import fixture_models_cache


def fake_executable(directory, body):
    path = Path(directory) / "opencode"
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def process_alive(pid):
    try:
        state = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").split()[2]
        return state != "Z"
    except (OSError, IndexError):
        return False


def wait_pid_file(path, timeout=3):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if path.is_file() and path.read_text(encoding="utf-8").strip():
            return int(path.read_text(encoding="utf-8").strip())
        time.sleep(0.02)
    raise AssertionError(f"child pid file was not written: {path}")


class ProviderCleanup(unittest.TestCase):
    def test_total_timeout_kills_group_and_reaps_process_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            script = fake_executable(directory, '''
DIR=$(cd "$(dirname "$0")" && pwd)
cat >/dev/null
sleep 60 &
echo $! > "$DIR/child.pid"
wait
''')
            with mock.patch.object(opencode, "_executable", return_value=str(script)):
                started = time.monotonic()
                with self.assertRaisesRegex(RuntimeError, "timed out after 0.5s"):
                    opencode.run("fixture", model="opencode-go/deepseek-v4.1-flash",
                                 timeout=0.5)
                elapsed = time.monotonic() - started
            self.assertLess(elapsed, 3)
            child = wait_pid_file(Path(directory) / "child.pid")
            deadline = time.time() + 2
            while time.time() < deadline and process_alive(child):
                time.sleep(0.02)
            self.assertFalse(process_alive(child))

    def test_normal_completion_reaps_lingering_children_promptly(self):
        with tempfile.TemporaryDirectory() as directory:
            script = fake_executable(directory, '''
DIR=$(cd "$(dirname "$0")" && pwd)
cat >/dev/null
sleep 30 &
echo $! > "$DIR/child.pid"
printf '{"type":"text","sessionID":"ses_x","part":{"type":"text","text":"ok"}}\\n'
exit 0
''')
            with fixture_models_cache(), \
                    mock.patch.object(opencode, "_executable", return_value=str(script)):
                started = time.monotonic()
                result = opencode.run("fixture", model="opencode-go/deepseek-v4.1-flash",
                                      timeout=5)
                elapsed = time.monotonic() - started
            self.assertEqual(result["text"], "ok")
            self.assertLess(elapsed, 3)
            child = wait_pid_file(Path(directory) / "child.pid")
            deadline = time.time() + 2
            while time.time() < deadline and process_alive(child):
                time.sleep(0.02)
            self.assertFalse(process_alive(child))

    def test_total_timeout_applies_while_output_keeps_arriving(self):
        with tempfile.TemporaryDirectory() as directory:
            script = fake_executable(directory, '''
cat >/dev/null
while true; do
  printf '{"type":"text","sessionID":"ses_x","part":{"type":"text","text":"x"}}\\n'
  sleep 0.05
done
''')
            with mock.patch.object(opencode, "_executable", return_value=str(script)):
                started = time.monotonic()
                with self.assertRaisesRegex(RuntimeError, "timed out after 0.4s"):
                    opencode.run("fixture", model="opencode-go/deepseek-v4.1-flash",
                                 timeout=0.4)
                elapsed = time.monotonic() - started
            self.assertLess(elapsed, 3)

    def test_progress_reports_measured_counts_while_streaming(self):
        with tempfile.TemporaryDirectory() as directory:
            script = fake_executable(directory, '''
cat >/dev/null
for i in 1 2 3 4; do
  printf '{"type":"text","sessionID":"ses_x","part":{"type":"text","text":"part%d"}}\\n' "$i"
  sleep 0.15
done
printf '{"type":"step_finish","sessionID":"ses_x","part":{"type":"step-finish","tokens":{"input":10,"output":4}}}\\n'
''')
            progress = []
            with mock.patch.object(opencode, "_executable", return_value=str(script)), \
                    fixture_models_cache():
                result = opencode.run("fixture", model="opencode-go/deepseek-v4.1-flash",
                                      timeout=5,
                                      on_progress=progress.append)
            self.assertEqual(result["text"], "part1part2part3part4")
            self.assertEqual(result["tokens"], {"input": 10, "output": 4})
            self.assertTrue(progress)
            self.assertEqual(progress[0], {"output_chars": 0, "tokens": None, "tokens_reported": False})
            chars = [entry["output_chars"] for entry in progress]
            self.assertEqual(chars, sorted(chars))
            self.assertEqual(chars[-1], len("part1part2part3part4"))
            self.assertTrue(all(entry["tokens_reported"] in (True, False) for entry in progress))
            self.assertTrue(progress[-1]["tokens_reported"])
            self.assertEqual(progress[-1]["tokens"], {"input": 10, "output": 4})

    def test_interruption_reaps_process_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            script = fake_executable(directory, '''
cat >/dev/null
sleep 60
''')
            with mock.patch.object(opencode, "_executable", return_value=str(script)), \
                    mock.patch.object(opencode, "_check_cancelled", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    opencode.run("fixture", model="opencode-go/deepseek-v4.1-flash",
                                 timeout=5)

    def test_thread_cancellation_reaps_process_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            script = fake_executable(directory, '''
DIR=$(cd "$(dirname "$0")" && pwd)
cat >/dev/null
sleep 60 &
echo $! > "$DIR/child.pid"
wait
''')
            event = threading.Event()
            cancellation.install(event)
            observed = {}
            try:
                def trigger():
                    observed["started"] = time.monotonic()
                    child = wait_pid_file(Path(directory) / "child.pid")
                    observed["child"] = child
                    event.set()
                thread = threading.Thread(target=trigger, daemon=True)
                thread.start()
                with mock.patch.object(opencode, "_executable", return_value=str(script)):
                    with self.assertRaisesRegex(RuntimeError, "Run cancelled"):
                        opencode.run("fixture", model="opencode-go/deepseek-v4.1-flash",
                                     timeout=5)
                thread.join(timeout=2)
            finally:
                cancellation.install(None)
            child = observed["child"]
            deadline = time.time() + 2
            while time.time() < deadline and process_alive(child):
                time.sleep(0.02)
            self.assertFalse(process_alive(child))


class TextExtraction(unittest.TestCase):
    def test_extracts_from_part_shapes_and_falls_back_to_raw(self):
        self.assertEqual(opencode._extract_text(json.dumps({"parts": [{"type": "text", "text": "hi"}]})), "hi")
        self.assertEqual(opencode._extract_text(json.dumps({"text": "answer"})), "answer")
        self.assertEqual(opencode._extract_text("<<<BLOCKS...BLOCKS>>>"), "<<<BLOCKS...BLOCKS>>>")
        self.assertEqual(opencode._extract_text(""), "")

    def _event(self, text):
        # Mirrors the real `opencode run --format json` text event structure.
        return json.dumps({"type": "text", "timestamp": 1, "sessionID": "ses_x",
                           "part": {"id": "prt_1", "sessionID": "ses_x", "messageID": "msg_1",
                                    "type": "text", "text": text}})

    def _stream(self, *texts, trailing=""):
        start = json.dumps({"type": "step_start", "sessionID": "ses_x",
                            "part": {"type": "step-start", "sessionID": "ses_x"}})
        finish = json.dumps({"type": "step_finish", "sessionID": "ses_x",
                             "part": {"type": "step-finish", "reason": "stop", "cost": 0,
                                      "tokens": {"input": 10, "output": 2}}})
        return "\n".join([start, *(self._event(t) for t in texts), finish]) + trailing

    def test_ndjson_stream_single_text_event(self):
        payload = '<<<BLOCKS\n{"blocks": []}\nBLOCKS>>>'
        self.assertEqual(opencode._extract_text(self._stream(payload)), payload)

    def test_ndjson_stream_multiple_text_events_join_in_order(self):
        stream = self._stream("<<<BLOCKS\n", '{"blocks": [1]}', "\nBLOCKS>>>")
        self.assertEqual(opencode._extract_text(stream), '<<<BLOCKS\n{"blocks": [1]}\nBLOCKS>>>')

    def test_ndjson_malformed_and_incomplete_lines_are_skipped(self):
        # Garbage and a truncated final line must not discard earlier text events.
        stream = self._stream("good text")
        stream = "not json\n" + stream + '\n{"type":"text","part":{"type":"text","text":"tr'  # truncated tail
        self.assertEqual(opencode._extract_text(stream), "good text")

    def test_ndjson_all_malformed_falls_back_to_raw(self):
        self.assertEqual(opencode._extract_text("garbage\nmore garbage"), "garbage\nmore garbage")

    def test_replays_the_captured_live_response(self):
        from pathlib import Path
        captured = Path(__file__).resolve().parent / "fixtures" / "vi_gpio_captured_output.raw.txt"
        from pipeline import schema
        text = opencode._extract_text(captured.read_text(encoding="utf-8"))
        blocks = schema.parse_blocks(text)  # must now parse cleanly
        self.assertEqual([b["id"] for b in blocks][:3], ["b1", "b2", "b3"])

    def test_never_falls_back_to_a_different_model(self):
        # The command names exactly the configured model and no other.
        with tempfile.TemporaryDirectory() as directory:
            script = fake_executable(directory, '''
DIR=$(cd "$(dirname "$0")" && pwd)
cat >/dev/null
printf '%s\\n' "$@" > "$DIR/args.txt"
printf '{"text":"ok"}'
''')
            with fixture_models_cache(), \
                    mock.patch.object(opencode, "_executable", return_value=str(script)):
                result = opencode.run("p", model="opencode-go/deepseek-v4.1-flash",
                                      timeout=5)
            args = (Path(directory) / "args.txt").read_text(encoding="utf-8").splitlines()
        self.assertIn("opencode-go/deepseek-v4.1-flash", args)
        self.assertIn("--title", args)
        title = args[args.index("--title") + 1]
        self.assertEqual(title, opencode.SESSION_TITLE)
        self.assertIn("--standalone", args)
        self.assertEqual(result['model'], 'opencode-go/deepseek-v4.1-flash')
        self.assertEqual(result['requested_model'], 'opencode-go/deepseek-v4.1-flash')
        self.assertIsNone(result['actual_model'])
        self.assertIsNone(result['auxiliary_requests'])
        self.assertIsNone(result['cost'])
        self.assertFalse(result['cost_reported'])
        self.assertEqual(result['text'], 'ok')

    def test_sandbox_config_pins_title_model_and_tools(self):
        cfg = opencode._sandbox_config('opencode-go/deepseek-v4.1-flash')
        self.assertEqual(cfg['small_model'], 'opencode-go/deepseek-v4.1-flash')
        self.assertEqual(cfg['agent']['studyforge']['tools'], {k: False for k in opencode._TOOLS_OFF})
        self.assertEqual(cfg['permission'], {'edit': 'deny', 'bash': 'deny', 'webfetch': 'deny'})

    def test_parse_stream_extracts_actual_usage_and_unknowns(self):
        stream = "\n".join([
            json.dumps({"type": "step_start", "sessionID": "ses_real",
                        "part": {"type": "step-start", "sessionID": "ses_real"}}),
            _text_event("ok"),
            json.dumps({"type": "step_finish", "sessionID": "ses_real",
                        "part": {"type": "step-finish", "sessionID": "ses_real",
                                 "modelID": "deepseek-v4.1-flash", "providerID": "opencode-go",
                                 "reason": "stop", "cost": 0.0123,
                                 "tokens": {"input": 10, "output": 2, "reasoning": 1,
                                            "cache": {"read": 3, "write": 4}}}}),
        ])
        parsed = opencode._parse_stream(stream)
        self.assertEqual(parsed["text"], "ok")
        self.assertEqual(parsed["session_id"], "ses_real")
        self.assertEqual(parsed["actual_model"], "deepseek-v4.1-flash")
        self.assertEqual(parsed["provider"], "opencode-go")
        self.assertEqual(parsed["tokens"], {"input": 10, "output": 2, "reasoning": 1,
                                           "cache_read": 3, "cache_write": 4})
        self.assertTrue(parsed["usage_reported"])
        self.assertEqual(parsed["cost"], 0.0123)
        self.assertTrue(parsed["cost_reported"])
        unknown = opencode._parse_stream('{"text":"ok"}')
        self.assertIsNone(unknown["actual_model"])
        self.assertIsNone(unknown["tokens"])
        self.assertIsNone(unknown["cost"])
        self.assertFalse(unknown["usage_reported"])

    def test_recorded_response_without_cost_keeps_cost_unknown(self):
        from pipeline import run
        stream = "\n".join([
            json.dumps({"type": "step_start", "sessionID": "ses_recorded",
                        "part": {"type": "step-start", "sessionID": "ses_recorded"}}),
            _text_event("ok"),
            json.dumps({"type": "step_finish", "sessionID": "ses_recorded",
                        "part": {"type": "step-finish", "sessionID": "ses_recorded",
                                 "modelID": "deepseek-v4.1-flash", "providerID": "opencode-go",
                                 "reason": "stop",
                                 "tokens": {"input": 12, "output": 3, "reasoning": 1,
                                            "cache": {"read": 2, "write": 0}}}}),
        ])
        parsed = opencode._parse_stream(stream)
        self.assertEqual(parsed["tokens"], {"input": 12, "output": 3, "reasoning": 1,
                                            "cache_read": 2, "cache_write": 0})
        self.assertTrue(parsed["usage_reported"])
        self.assertIsNone(parsed["cost"])
        self.assertFalse(parsed["cost_reported"])
        usage = run._aggregate_usage([parsed], "opencode-go/deepseek-v4.1-flash")
        self.assertIsNone(usage["reported_cost"])
        self.assertFalse(usage["cost_reported"])
        self.assertTrue(usage["tokens_reported"])


def _text_event(text):
    return json.dumps({"type": "text", "timestamp": 1, "sessionID": "ses_real",
                       "part": {"id": "prt_1", "sessionID": "ses_real", "messageID": "msg_1",
                                "type": "text", "text": text}})
