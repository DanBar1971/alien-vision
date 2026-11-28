import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_ptz as p

class PTZTests(unittest.TestCase):
    def test_axes(self):
        with tempfile.TemporaryDirectory() as d,patch.object(p,"PATH",Path(d)/"ptz.json"):
            cams={k:SimpleNamespace(onvif=SimpleNamespace(host="local")) for k in ("Sul","Norte","Other")}
            self.assertEqual(p.invert_direction("Sul","move_left"),"move_left")
            p.save({"cameras":[{"name":"Sul","pan":True,"tilt":False},{"name":"Norte","pan":False,"tilt":True}]},cams)
            self.assertEqual(p.invert_direction("Sul","move_left"),"move_right")
            self.assertEqual(p.invert_direction("Sul","move_right"),"move_left")
            self.assertEqual(p.invert_direction("Sul","move_up"),"move_up")
            self.assertEqual(p.invert_direction("Norte","move_up"),"move_down")
            self.assertEqual(p.invert_direction("Norte","move_down"),"move_up")
            self.assertEqual(p.invert_direction("Other","move_left"),"move_left")
            for cmd in ("stop","preset","zoom_in","move_relative"):
                self.assertEqual(p.invert_direction("Sul",cmd),cmd)
            with self.assertRaises(ValueError):
                p.save({"cameras":[{"name":"unknown","pan":True,"tilt":False}]},cams)
            p.save({"cameras":[{"name":"Sul","pan":False,"tilt":False}]},cams)
            self.assertEqual(p.invert_direction("Sul","move_left"),"move_left")
