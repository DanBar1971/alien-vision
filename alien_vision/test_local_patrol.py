"""Local ONVIF patrol safety regression, entirely mocked hardware."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import av_local_patrol as p

class PatrolTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patch.stopall)
        patch.object(p.d,"ROOT",Path(self.temp.name)).start()
        patch.object(p.ha,"connection_id",return_value="a"*32).start()
        self.cam=SimpleNamespace(enabled=True,onvif=SimpleNamespace(host="192.168.1.20",port=8899,autotracking=SimpleNamespace(enabled=False)))
        self.cams={"Sul":self.cam}
        self.ctrl=SimpleNamespace(config=SimpleNamespace(cameras=self.cams))
        self.map={"motion":"binary_sensor.motion","person":"binary_sensor.person","legacy":"switch.old_patrol"}
        self.clear={"sun.sun":"above_horizon","binary_sensor.motion":"off","binary_sensor.person":"off","switch.old_patrol":"off"}
        self.profile={"enabled":True,"presets":["1","2"],"dwell":20,"active":1,"pause":10}
        for v in (p.ARMED,p.PARK,p.RUNTIME,p.PAUSE,p.STATUS):v.clear()
        self.addCleanup(lambda: [v.clear() for v in (p.ARMED,p.PARK,p.RUNTIME,p.PAUSE,p.STATUS)])
        patch.object(p,"presets",return_value=["1","2"]).start()
        self.states=patch.object(p,"ha_snapshot",return_value=self.clear).start()
        self.move=patch.object(p,"move").start()
        self.start=patch.object(p,"start").start()
        p.save({"cameras":[{"name":"Sul","day":self.profile,"night":{**self.profile,"enabled":False},"mapping":self.map}]},self.cams,self.ctrl)

    def test_save_never_arms(self):
        self.assertTrue(p.control_public("Sul",self.cams)["configured"])
        self.assertFalse(p.control_public("Sul",self.cams)["enabled"])
        p.tick();self.move.assert_not_called();self.start.assert_not_called()
        p.toggle({"camera":"Sul","enabled":True},self.cams,self.ctrl)
        self.start.assert_called_once()
        p.tick();self.move.assert_called_once_with(self.ctrl,"Sul","1")
        p.toggle({"camera":"Sul","enabled":False},self.cams,self.ctrl)
        self.assertFalse(p.control_public("Sul",self.cams)["enabled"])
        self.assertTrue(p.control_public("Sul",self.cams)["home_pending"])

    def test_missing_alarm_and_offline_fail_closed(self):
        for state in [{**self.clear,"binary_sensor.person":"on"},{**self.clear,"switch.old_patrol":"unknown"},{k:v for k,v in self.clear.items() if k!="binary_sensor.motion"}]:
            self.states.return_value=state
            with self.assertRaises(ValueError):p.toggle({"camera":"Sul","enabled":True},self.cams,self.ctrl)
            self.move.assert_not_called()
        self.states.return_value=self.clear
        p.toggle({"camera":"Sul","enabled":True},self.cams,self.ctrl)
        self.states.side_effect=ValueError("offline");p.tick()
        self.move.assert_not_called()

    def test_repair_and_autotrack_disable_motion(self):
        p.toggle({"camera":"Sul","enabled":True},self.cams,self.ctrl)
        self.cam.onvif.port=8000
        p.tick();self.move.assert_not_called();self.assertNotIn("Sul",p.ARMED)
        self.cam.onvif.port=8899
        self.cam.onvif.autotracking.enabled=True
        with self.assertRaises(ValueError):p.toggle({"camera":"Sul","enabled":True},self.cams,self.ctrl)

    def test_unconfirmed_move_disarms(self):
        p.toggle({"camera":"Sul","enabled":True},self.cams,self.ctrl)
        self.move.side_effect=ValueError("timeout")
        p.tick();self.assertNotIn("Sul",p.ARMED)
        self.assertIn("não confirmado",p.STATUS["Sul"])

if __name__=="__main__":unittest.main()
