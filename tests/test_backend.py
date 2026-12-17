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
