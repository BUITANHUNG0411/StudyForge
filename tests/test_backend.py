"""Provider lifecycle tests without provider credentials or network access."""
import json
import subprocess
import unittest
from unittest import mock

from backends import opencode


class ProviderCleanup(unittest.TestCase):
    def test_timeout_kills_group_and_reaps(self):
        process = mock.Mock(pid=123)
        process.communicate.side_effect = [('', '')]
        with mock.patch.object(opencode.subprocess, 'Popen', return_value=process), \
                mock.patch.object(opencode.os, 'killpg') as kill:
            with self.assertRaisesRegex(RuntimeError, 'timed out'):
                opencode.run('fixture', model='opencode-go/deepseek-v4.1-flash', timeout=0)
        kill.assert_called_once_with(123, opencode.signal.SIGKILL)
        self.assertEqual(process.communicate.call_count, 1)

    def test_interruption_reaps(self):
        process = mock.Mock(pid=123)
        process.communicate.side_effect = [KeyboardInterrupt, ('', '')]
        with mock.patch.object(opencode.subprocess, 'Popen', return_value=process), \
                mock.patch.object(opencode.os, 'killpg') as kill:
            with self.assertRaises(KeyboardInterrupt):
                opencode.run('fixture', model='opencode-go/deepseek-v4.1-flash', timeout=1)
        kill.assert_called_once()
        self.assertEqual(process.communicate.call_count, 2)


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
        captured = Path("out/vi-gpio/20261217-193922-3sm7wgly/attempt0.raw.txt")
        if not captured.is_file():
            self.skipTest("captured live response not present")
        from pipeline import schema
        text = opencode._extract_text(captured.read_text(encoding="utf-8"))
        blocks = schema.parse_blocks(text)  # must now parse cleanly
        self.assertEqual([b["id"] for b in blocks][:3], ["b1", "b2", "b3"])

    def test_never_falls_back_to_a_different_model(self):
        # The command names exactly the configured model and no other.
        captured = {}
        process = mock.Mock(pid=5, returncode=0)
        process.communicate.side_effect = [('{"text": "ok"}', '')]

        def fake_popen(cmd, **kw):
            captured['cmd'] = cmd
            return process
        with mock.patch.object(opencode.subprocess, 'Popen', side_effect=fake_popen):
            result = opencode.run('p', model='opencode-go/deepseek-v4.1-flash', timeout=5)
        self.assertIn('opencode-go/deepseek-v4.1-flash', captured['cmd'])
        self.assertEqual(result['model'], 'opencode-go/deepseek-v4.1-flash')
        self.assertEqual(result['text'], 'ok')
