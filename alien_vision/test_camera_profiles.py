import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch
import av_camera_profiles as p

class Profiles(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=patch.object(p,"PATH",Path(self.temp.name)/"profiles.json")
        self.path.start()
        self.cfg=N(cameras={n:N(onvif=N(host=None),live=N(streams={})) for n in ("Camera-Tuya","lab","MiFixed","MiPTZ","unknown")},go2rtc=N(model_dump=lambda:{"streams":{"lab":["tapo://admin:SECRET@192.168.1.25:8800"],"MiFixed":["xiaomi://user:SECRET@192.168.1.26?model=abc"],"MiPTZ":["xiaomi://192.168.1.27?model=xyz"]}}))
    def tearDown(self):
        self.path.stop();self.temp.cleanup()
    def save(self,name,kind,brand="auto",caps=None):
        return p.save(self.cfg,{"camera":name,"type":kind,"brand":brand,"model":"","capabilities":caps or {}})
    def test_fixed_and_rotating(self):
        self.assertEqual(p.public(self.cfg,"Camera-Tuya")["effective_type"],"auto")
        self.assertFalse(p.public(self.cfg,"Camera-Tuya")["visible"]["move"])
        self.assertFalse(p.public(self.cfg,"Camera-Tuya")["visible"]["light"])
        self.assertTrue(p.public(self.cfg,"lab")["visible"]["move"])
        self.assertFalse(self.save("MiFixed","fixed","xiaomi",{"move":True})["visible"]["move"])
        self.assertTrue(self.save("MiPTZ","ptz","xiaomi",{"light":False})["visible"]["move"])
        self.assertFalse(p.public(self.cfg,"MiPTZ")["visible"]["light"])
        self.assertFalse(p.public(self.cfg,"MiPTZ")["visible"]["patrol"])
        self.assertEqual(p.public(self.cfg,"MiPTZ")["type"],"ptz")
        self.assertEqual(p.public(self.cfg,"MiFixed")["detected_model"],"abc")
        self.assertNotIn("SECRET",str(p.public(self.cfg,"lab")))
    def test_fixed_independent_light_audio(self):
        r=self.save("Camera-Tuya","fixed","tuya",{"light":True,"sound":True})
        self.assertTrue(r["visible"]["light"]);self.assertTrue(r["visible"]["sound"])
        self.assertFalse(r["visible"]["patrol"])
    def test_invalid(self):
        with self.assertRaises(ValueError):self.save("unknown","ptz",caps={"shell":True})
        with self.assertRaises(ValueError):self.save("unknown","ptz",caps={"move":"yes"})

if __name__=="__main__":unittest.main()
