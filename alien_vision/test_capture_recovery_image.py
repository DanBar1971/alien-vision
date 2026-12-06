"""Offline recovery regression; no running camera, no hardware reboot."""
import unittest
from unittest.mock import Mock
import subprocess
from frigate.video.ffmpeg import stop_detect_reader

class RecoveryTest(unittest.TestCase):
    def test_only_reader_owns_stdout(self):
        p=Mock()
        p.poll.return_value=None
        reader=Mock()
        reader.is_alive.side_effect=[True,False]
        self.assertTrue(stop_detect_reader(p,reader,Mock()))
        p.terminate.assert_called_once()
        p.wait.assert_called_once_with(timeout=8)
        reader.join.assert_called_once_with(timeout=5)
        p.communicate.assert_not_called()
        p.stdout.close.assert_called_once()

    def test_still_alive_reader_blocks_replacement(self):
        p=Mock()
        p.poll.return_value=0
        reader=Mock()
        reader.is_alive.return_value=True
        self.assertFalse(stop_detect_reader(p,reader,Mock()))
        p.stdout.close.assert_not_called()
        p.communicate.assert_not_called()

    def test_child_timeout_forces_bounded_kill(self):
        p=Mock()
        p.poll.return_value=None
        p.wait.side_effect=[subprocess.TimeoutExpired("ffmpeg",8),0]
        self.assertTrue(stop_detect_reader(p,None,Mock()))
        p.kill.assert_called_once()
        p.communicate.assert_not_called()

if __name__=="__main__":
    unittest.main()
