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
    def test_conflict(self):
        with patch.object(c,"device_entities",return_value={self.entity}),patch.object(c.ha,"_transport",return_value=self.row) as r:
            self.assertEqual(c.change(self.cams,{"camera":"Sul","entity":self.entity,"expected":"20","value":60,"confirmed":True})["status"],"conflict")
            self.assertEqual(r.call_count,1)
if __name__=="__main__":unittest.main()
