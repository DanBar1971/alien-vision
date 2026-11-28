import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_patrol as p

class PatrolTests(unittest.TestCase):
    def setUp(self):
        p.RUNTIME.clear();p.STATUS.clear();p.PAUSE.clear()
    def test_sweep_and_presets(self):
        self.assertEqual(p.sweep(["1","2","3"]),["1","2","3","2","1"])
        profile={"enabled":True,"presets":["1","2","3"],"dwell":20,"active":3,"pause":10}
        self.assertEqual(p.validate_profile(profile,["1","2","3"]),profile)
        with self.assertRaises(ValueError):p.validate_profile(profile,["1","2"])
        with self.assertRaises(ValueError):p.validate_profile({**profile,"presets":["1","100"]},["1","100"])
        self.assertFalse(p.validate_profile({**profile,"enabled":False},[])["enabled"])
        with self.assertRaises(ValueError):p.validate_profile({**profile,"presets":["2","1"]},["1","2"])
    def test_moves_and_rest(self):
        profile={"enabled":True,"presets":["1","2"],"dwell":20,"active":1,"pause":10}
        with patch.object(p,"state",return_value="off"),patch.object(p,"move") as move,patch.object(p.time,"monotonic",return_value=0):
            p.next_step("Camera-Sul",profile,"night",0)
            p.next_step("Camera-Sul",profile,"night",30)
            p.next_step("Camera-Sul",profile,"night",61)
            self.assertEqual([x.args[1] for x in move.call_args_list],["1","2","1"])
            self.assertEqual(p.RUNTIME["Camera-Sul"]["phase"],"rest")
            self.assertEqual(p.RUNTIME["Camera-Sul"]["due"],600)
    def test_no_move_during_alarm(self):
        profile={"enabled":True,"presets":["1","2"],"dwell":20,"active":1,"pause":10}
        with patch.object(p,"state",return_value="on"),patch.object(p,"move") as move:
            p.next_step("Camera-Norte",profile,"day",0)
            move.assert_not_called()
    def test_person_occupancy_pauses(self):
        profile={"enabled":True,"presets":["1","2"],"dwell":20,"active":1,"pause":10}
        with patch.object(p,"state",side_effect=lambda entity: "on" if "person" in entity else "off"),patch.object(p,"move") as move:
            p.next_step("Camera-Norte",profile,"day",0)
            move.assert_not_called()
    def test_disabled_default(self):
        self.assertFalse(p.profile_default(["1","2","100"])["enabled"])
        self.assertEqual(p.profile_default(["1","2","100"])["presets"],["1","2"])
        with tempfile.TemporaryDirectory() as tmp,patch.object(p.d,"ROOT",Path(tmp)),patch.object(p,"state") as state:
            p.tick();state.assert_not_called()
    def test_fixed_target(self):
        with patch.object(p,"presets",return_value=["1","2"]),patch.object(p,"ha") as ha:
            p.move("Camera-Norte","2")
            ha.assert_called_once_with("POST","/services/frigate/ptz",{"entity_id":"camera.camera_norte","action":"preset","argument":"2"})
            with self.assertRaises(ValueError):p.move("Camera-Norte","10")

    def test_toggle_persists_and_parks_when_clear(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p.d,"ROOT",Path(tmp)),patch.object(p,"state",return_value="off"),patch.object(p,"move") as move:
            camera="Camera-Norte"
            profile={"enabled":True,"presets":["1","2"],"dwell":20,"active":1,"pause":10}
            p.d.atomic(p.d.ROOT/"av_patrol.json",{camera:{"day":profile,"night":profile}})
            r=p.toggle({"camera":camera,"enabled":False},[camera])
            self.assertFalse(r["enabled"])
            self.assertTrue(r["home_pending"])
            p.tick()
            move.assert_called_once_with(camera,"1")
            self.assertFalse(p.control_public(camera,[camera])["home_pending"])
            p.tick()
            self.assertEqual(move.call_count,1)
            r=p.toggle({"camera":camera,"enabled":True},[camera])
            self.assertTrue(r["enabled"])
            self.assertEqual(p.config()[camera]["night"],profile)
    def test_pending_home_does_not_interrupt_person(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p.d,"ROOT",Path(tmp)),patch.object(p,"state",side_effect=lambda e:"on" if "person" in e else "off"),patch.object(p,"move") as move:
            camera="Camera-Norte"
            p.HOME_QUIET.clear()
            p.toggle({"camera":camera,"enabled":False},[camera])
            p.tick()
            move.assert_not_called()
            self.assertTrue(p.control_public(camera,[camera])["home_pending"])
            p.HOME_QUIET.clear()
