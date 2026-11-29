import importlib.util
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("av_camera_manager",Path(__file__).resolve().parents[1]/"av_camera_manager.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class CameraManagerTests(unittest.TestCase):
    def test_target(self):
        self.assertEqual(m.target("http://192.168.1.20"),"192.168.1.20")
        for host in ("127.0.0.1","169.254.169.254","8.8.8.8","camera.local","http://user:pass@192.168.1.20","192.168.1.20/path"):
            with self.assertRaises(ValueError):m.target(host)
    def test_flags(self):
        flags=m.capabilities({"AlarmFunction":{"OneKeyManulAlarm":True},"Talk":False})
        self.assertIs(flags["siren"],True)
        self.assertIs(flags["talk"],False)
        self.assertIsNone(flags["volume"])
    def test_inventory_no_secrets(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="secret",password="password"))}
        result=m.inventory(cameras)
        self.assertEqual(result,{"cameras":[{"name":"Sul","configured":True}]})
    def test_read_only_probe(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection") as connect,patch.object(m,"Session") as session:
            session.return_value.login.return_value=True
            session.return_value.query.side_effect=[{"Talk":True},["CAM01"]]
            result=m.discover(cameras,"Sul")
            self.assertEqual(result["channel_titles"],["CAM01"])
            self.assertTrue(result["authenticated"])
            self.assertTrue(result["capabilities"]["talk"])
            self.assertEqual([c.args[0] for c in session.return_value.query.call_args_list],["SystemFunction","ChannelTitle"])
            connect.assert_called_once_with(("192.168.1.20",34567),timeout=2.5)
            self.assertNotIn("secret",json.dumps(result))
    def test_rejected_login(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as session:
            session.return_value.login.return_value=False
            self.assertEqual(m.discover(cameras,"Sul")["status"],"authentication_rejected_or_encrypted")
            session.return_value.query.assert_not_called()
