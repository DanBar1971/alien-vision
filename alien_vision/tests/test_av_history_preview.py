import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_history_preview as h

class HistoryTests(unittest.TestCase):
    def test_validate(self):
        self.assertEqual(h.validate({"Sul":None},{"camera":"Sul","timestamp":1795937610,"confirmed":True}),("Sul",1795937610))
        for bad in (float("inf"),True,-1):
            with self.assertRaises(ValueError):h.validate({"Sul":None},{"camera":"Sul","timestamp":bad,"confirmed":True})
    def test_local_file_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"recordings";root.mkdir()
            p=root/"clip.mp4";p.write_bytes(b"test")
            other=Path(d)/"other.mp4";other.write_bytes(b"test")
            with patch.object(h,"ROOT",root):
                self.assertEqual(h.source(p),p)
                with self.assertRaises(ValueError):h.source(other)
    def test_invalid_duration(self):
        with patch.object(h.subprocess,"run") as run:
            with self.assertRaises(ValueError):h.render("ffmpeg","none",0,16)
            run.assert_not_called()
