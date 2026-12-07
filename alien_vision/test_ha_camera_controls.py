import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import av_ha_camera_controls as c
class CameraControlTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.addCleanup(patch.stopall)
        patch.object(c.ha,"ROOT",Path(self.temp.name)).start()
        patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}).start()
        c.ha.write({"connection":{"id":"a"*32},"cameras":{},"device_controls":{"Sul":{"device":"b"*32,"connection_id":"a"*32}}})
        self.cams={"Sul":object(),"Norte":object()}
        self.entity="number.sul_image_brightness"
        self.row={"entity_id":self.entity,"state":"50","attributes":{"min":0,"max":100,"step":1}}
    def test_scoped_write_readback(self):
        new={**self.row,"state":"60"}
        with patch.object(c,"device_entities",return_value={self.entity}),patch.object(c.ha,"_transport",side_effect=[self.row,[],new]) as r:
            out=c.change(self.cams,{"camera":"Sul","entity":self.entity,"expected":"50","value":60,"confirmed":True})
            self.assertEqual(out["status"],"ha_verified")
            self.assertEqual(r.call_args_list[1].args,("POST","/services/number/set_value",{"entity_id":self.entity,"value":60}))
    def test_reject_other_devices_and_network(self):
        with patch.object(c,"device_entities",return_value={"number.norte_image_brightness"}),patch.object(c.ha,"_transport") as r:
            with self.assertRaises(ValueError):c.change(self.cams,{"camera":"Sul","entity":self.entity,"expected":"50","value":60,"confirmed":True})
            r.assert_not_called()
        row={"entity_id":"switch.sul_cloud_access","state":"off","attributes":{}}
        self.assertFalse(c.field(row,{row["entity_id"]})["editable"])
        cfg=c.ha.read();cfg["connection"]["id"]="d"*32;c.ha.write(cfg)
        self.assertEqual(c.association("Sul"),"")
    def test_multibrand_ptz_scoped(self):
        for integration,entity in (("tapo_control","button.lab_move_left"),("xiaomi_camera_native","button.lab_pan_left")):
            raw={"device":[entity,"button.lab_reboot","button.other_move_left"],"tapo_control":[],"xiaomi_camera_native":[]}
            raw[integration]=[entity,"button.lab_reboot"]
            row={"entity_id":entity,"state":"unknown"}
            value={"camera":"Sul","device":"b"*32,"direction":"left","entity":entity,"confirmed":True}
            with patch.object(c,"template",return_value=raw),patch.object(c.ha,"request",return_value=[row]),patch.object(c.ha,"_transport",side_effect=[row,[]]) as transport:
                self.assertEqual(c.ptz_public(self.cams,"Sul")["directions"],[{"direction":"left","integration":integration,"entity":entity}])
                for changed in ({"entity":"button.lab_reboot"},{"entity":"button.other_move_left"},{"camera":"Norte"},{"confirmed":False},{"direction":"right"}):
                    with self.assertRaises(ValueError):c.ptz_press(self.cams,{**value,**changed})
                transport.assert_not_called()
                self.assertEqual(c.ptz_press(self.cams,value)["status"],"ha_accepted")
                self.assertEqual(transport.call_args_list[-1].args,("POST","/services/button/press",{"entity_id":entity}))
                self.assertEqual(transport.call_count,2)
    def test_ptz_ambiguous_and_unavailable(self):
        a,b="button.one_move_left","button.two_move_left"
        with patch.object(c,"template",return_value={"device":[a,b],"tapo_control":[a,b],"xiaomi_camera_native":[]}):
            self.assertEqual(c.ptz_candidates("b"*32),{})
        with patch.object(c,"template",return_value={"device":[a],"tapo_control":[a],"xiaomi_camera_native":[]}),patch.object(c.ha,"request",return_value=[{"entity_id":a,"state":"unavailable"}]):
            self.assertEqual(c.ptz_public(self.cams,"Sul")["directions"],[])
    def test_conflict(self):
        with patch.object(c,"device_entities",return_value={self.entity}),patch.object(c.ha,"_transport",return_value=self.row) as r:
            self.assertEqual(c.change(self.cams,{"camera":"Sul","entity":self.entity,"expected":"20","value":60,"confirmed":True})["status"],"conflict")
            self.assertEqual(r.call_count,1)
if __name__=="__main__":unittest.main()
