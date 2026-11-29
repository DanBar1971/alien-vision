import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_lights as l

class LightTests(unittest.TestCase):
    def test_explicit_mapping_and_only_light_modes(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(l.d,"ROOT",Path(tmp)),patch.object(l,"ha") as ha:
            entity="select.camera_sul_white_light"
            current={"entity_id":entity,"state":"intelligent","attributes":{"options":["close","keep_open","auto","timing","intelligent"]}}
            ha.return_value=current
            self.assertFalse(l.public(["Camera-Sul"],"Camera-Sul")["enabled"])
            with self.assertRaises(ValueError):l.command({"camera":"Camera-Sul","expected":"intelligent","mode":"keep_open"},["Camera-Sul"])
            l.save({"cameras":[{"name":"Camera-Sul","entity":entity}]},["Camera-Sul"])
            self.assertTrue(l.public(["Camera-Sul"],"Camera-Sul")["available"])
            with self.assertRaises(ValueError):l.command({"camera":"Camera-Sul","expected":"intelligent","mode":"close"},["Camera-Sul"])
            l.command({"camera":"Camera-Sul","expected":"intelligent","mode":"keep_open"},["Camera-Sul"])
            ha.assert_any_call("POST","/services/select/select_option",{"entity_id":entity,"option":"keep_open"})
            current["state"]="auto"
            with self.assertRaises(ValueError):l.command({"camera":"Camera-Sul","expected":"intelligent","mode":"keep_open"},["Camera-Sul"])
            with self.assertRaises(ValueError):l.save({"cameras":[{"name":"Camera-Sul","entity":"switch.siren"}]},["Camera-Sul"])


    def test_partial_save_preserves_other_camera(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(l.d,"ROOT",Path(tmp)),patch.object(l,"entity_state",return_value="intelligent"):
            cams=["Norte","Sul"]
            l.save({"cameras":[{"name":"Norte","entity":"select.norte_white_light"},{"name":"Sul","entity":"select.sul_white_light"}]},cams)
            l.save({"cameras":[{"name":"Sul","entity":""}]},cams)
            self.assertEqual(l.read(),{"Norte":"select.norte_white_light","Sul":""})
            with self.assertRaises(ValueError):l.save({"cameras":[{"name":"Sul","entity":"select.norte_white_light"}]},cams)
