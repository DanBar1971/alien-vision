import unittest
from unittest.mock import patch,MagicMock
from types import SimpleNamespace
import av_device_settings as d
class DeviceTests(unittest.TestCase):
    def test_strict_value_types(self):
        self.assertFalse(d.valid(True,(0,100)))
        self.assertFalse(d.valid(1,d.BOOL))
        self.assertFalse(d.valid(False,d.BIT))
        self.assertEqual(d.fields({"PictureFlip":"0x00000001","GainParam":{"Gain":25}},"image")[0]["value"],"0x00000001")
        self.assertEqual(d.fields({"Brightness":999},"light"),[])
    def test_readback_and_conflict(self):
        cams={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.5",user="admin",password=""))}
        s=MagicMock();s.login.return_value=True;s.query.side_effect=lambda n:{"SerialNo":"serial"} if n=="SystemInfo" else ["Sul"]
        wire="Camera.Param.[0]"
        before={"GainParam":{"Gain":20,"AutoGain":1},"Unknown":42}
        after={"GainParam":{"Gain":30,"AutoGain":1},"Unknown":42}
        change={"camera":"Sul","section":"image","field":"gain","expected":20,"value":30,"serial":"serial","confirmed":True}
        with patch.object(d.socket,"create_connection"),patch.object(d.d,"Session",return_value=s):
            s.exchange.side_effect=[{"Ret":100,wire:before},{"Ret":100},{"Ret":100,wire:after}]
            self.assertEqual(d.change(cams,change)["status"],"verified")
            self.assertEqual(s.exchange.call_args_list[1].args[1][wire],after)
            s.exchange.reset_mock();s.exchange.side_effect=[{"Ret":100,wire:before}]
            self.assertEqual(d.change(cams,{**change,"expected":10})["status"],"conflict")
            self.assertEqual(s.exchange.call_count,1)
if __name__=="__main__":unittest.main()
