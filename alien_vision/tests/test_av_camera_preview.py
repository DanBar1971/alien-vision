import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_camera_preview as p

class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.12"))}
        self.body={"ip":"192.168.1.20","path":"/stream","user":"","password":"","confirmed":True}
    def test_allowed(self):
        with patch.object(p.scanner,"LAST_FINISHED",time.monotonic()),patch.object(p.scanner,"LAST_CANDIDATES",{"192.168.1.20":(554,)}):
            self.assertEqual(p.source(self.cameras,self.body),"rtsp://192.168.1.20:554/stream")
            self.assertEqual(p.source(self.cameras,dict(self.body,user="u",password="p@ss")),"rtsp://u:p%40ss@192.168.1.20:554/stream")
            for changes in ({"ip":"8.8.8.8"},{"ip":"192.168.1.21"},{"path":"//other"},{"path":"file:///etc/passwd"},{"confirmed":False}):
                with self.assertRaises(ValueError):p.source(self.cameras,dict(self.body,**changes))
    def test_expired_scan(self):
        with patch.object(p.scanner,"LAST_FINISHED",time.monotonic()-301),patch.object(p.scanner,"LAST_CANDIDATES",{"192.168.1.20":(554,)}):
            with self.assertRaises(ValueError):p.source(self.cameras,self.body)
    def test_busy(self):
        with p.LOCK:
            self.assertEqual(list(p.frames("ffmpeg","rtsp://192.168.1.20/")),[b'{"status":"busy"}\n'])
