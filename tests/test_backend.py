"""Provider lifecycle tests without provider credentials or network access."""
import subprocess
import unittest
from unittest import mock

from backends import claude_code


class ProviderCleanup(unittest.TestCase):
    def test_timeout_kills_group_and_reaps(self):
        process = mock.Mock(pid=123)
        process.communicate.side_effect = [subprocess.TimeoutExpired('fixture', 1), ('', '')]
        with mock.patch.object(claude_code.subprocess, 'Popen', return_value=process), \
                mock.patch.object(claude_code.os, 'killpg') as kill:
            with self.assertRaisesRegex(RuntimeError, 'timed out'):
                claude_code.run('fixture', timeout=1)
        kill.assert_called_once_with(123, claude_code.signal.SIGKILL)
        self.assertEqual(process.communicate.call_count, 2)

    def test_interruption_reaps(self):
        process = mock.Mock(pid=123)
        process.communicate.side_effect = [KeyboardInterrupt, ('', '')]
        with mock.patch.object(claude_code.subprocess, 'Popen', return_value=process), \
                mock.patch.object(claude_code.os, 'killpg') as kill:
            with self.assertRaises(KeyboardInterrupt):
                claude_code.run('fixture', timeout=1)
        kill.assert_called_once()
        self.assertEqual(process.communicate.call_count, 2)
