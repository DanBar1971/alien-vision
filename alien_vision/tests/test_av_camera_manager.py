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
        with patch.object(m,"read_hardware_cache",return_value={}):
            result=m.inventory(cameras)
        self.assertEqual(result,{"cameras":[{"name":"Sul","configured":True,
                                             "enabled_in_config":True,"hardware_cache":None}]})
        self.assertNotIn("secret",json.dumps(result))
        self.assertNotIn("password",json.dumps(result))
    def test_read_only_probe(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection") as connect,patch.object(m,"Session") as session:
            session.return_value.login.return_value=True
            session.return_value.query.side_effect=[{"Talk":True},["CAM01"],{},{}]
            result=m.discover(cameras,"Sul")
            self.assertEqual(result["channel_titles"],["CAM01"])
            self.assertTrue(result["authenticated"])
            self.assertTrue(result["capabilities"]["talk"])
            self.assertEqual([c.args[0] for c in session.return_value.query.call_args_list],["SystemFunction","ChannelTitle","SystemInfo","Simplify.Encode"])
            session.return_value.exchange.assert_not_called()
            self.assertNotIn("reboot_ticket", result)
            connect.assert_called_once_with(("192.168.1.20",34567),timeout=2.5)
            self.assertNotIn("secret",json.dumps(result))
    def test_rejected_login(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as session:
            session.return_value.login.return_value=False
            self.assertEqual(m.discover(cameras,"Sul")["status"],"authentication_rejected_or_encrypted")
            session.return_value.query.assert_not_called()


    def test_title_conflict_no_write(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as session:
            session.return_value.login.return_value=True
            session.return_value.query.return_value=["Other"]
            self.assertEqual(m.change_title(cameras,"Sul","CAM01","Sul")["status"],"conflict")
            session.return_value.exchange.assert_not_called()
    def test_title_verified(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as session:
            session.return_value.login.return_value=True
            session.return_value.session=1
            session.return_value.query.side_effect=[["CAM01"],["Sul"]]
            session.return_value.exchange.return_value={"Ret":100}
            result=m.change_title(cameras,"Sul","CAM01","Sul")
            self.assertEqual(result["status"],"verified")
            self.assertEqual(result["previous_title"],"CAM01")
            session.return_value.exchange.assert_called_once_with(1046,{"Name":"ChannelTitle","SessionID":"0x00000001","ChannelTitle":["Sul"]})
    def test_multi_channel_no_write(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as session:
            session.return_value.login.return_value=True
            session.return_value.query.return_value=["CAM01","CAM02"]
            self.assertEqual(m.change_title(cameras,"Sul","CAM01","Sul")["status"],"unsupported_title_layout")
            session.return_value.exchange.assert_not_called()
    def test_title_timeout_does_not_retry(self):
        cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="admin",password="secret"))}
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as session:
            session.return_value.login.return_value=True
            session.return_value.session=1
            session.return_value.query.return_value=["CAM01"]
            session.return_value.exchange.side_effect=TimeoutError()
            self.assertEqual(m.change_title(cameras,"Sul","CAM01","Sul")["status"],"unverified")
            session.return_value.exchange.assert_called_once()


    def test_encrypted_roundtrip(self):
        data=b'{"Name":"SystemInfo"}\n\x00'
        self.assertEqual(m.decrypt_body(m.encrypt_body(data)).rstrip(b"\x00"),data.rstrip(b"\x00"))
    def test_negotiate_only_on_empty(self):
        from unittest.mock import Mock
        session=m.Session(Mock())
        session.exchange=Mock(return_value={"Ret":100,"SystemInfo":{}})
        session.negotiate()
        self.assertFalse(session.encrypted)
        session.exchange.assert_called_once()
        session.exchange=Mock(side_effect=[{},{"NotEncryptMsgID":[1000,1413]}])
        session.negotiate()
        self.assertTrue(session.encrypted)
        self.assertEqual(session.not_encrypt,{1000,1413})
    def test_empty_wire_body(self):
        from unittest.mock import Mock
        sock=Mock()
        sock.recv.return_value=m.HEADER.pack(255,0,1,1,1021,0)
        session=m.Session(sock)
        self.assertEqual(session.exchange(1020,{}),{})
    def test_reject_oversized_header(self):
        from unittest.mock import Mock
        sock=Mock()
        sock.recv.return_value=m.HEADER.pack(255,1,1,1,1021,m.MAX_REPLY+1)
        with self.assertRaises(m.ProtocolError):m.Session(sock).exchange(1020,{})
