import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_camera_scanner as s
import av_camera_preview as p

class CameraLabTests(unittest.TestCase):
    def setUp(self):
        self.cameras={"test":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.10"))}
        self.body={"ip":"192.168.1.96","confirmed":True}
        self.config=SimpleNamespace(go2rtc=SimpleNamespace(model_dump=lambda:{"streams":{
            "xiaomi_test":["xiaomi://sensitive"],"tapo_test":"tapo://sensitive",
            "unsafe/name":"rtsp://private","exec_test":"exec:bad"}}))

    def test_single_host_and_rtsp_candidate(self):
        def connect(address,timeout):
            if address==("192.168.1.96",554):
                return MagicMock()
            raise OSError()
        with patch.object(s,"LAB_LAST",None),patch.object(s,"LAB_CANDIDATES",{}),patch.object(s.socket,"create_connection",side_effect=connect) as mock:
            result=s.lab_probe(self.cameras,self.body)
            self.assertEqual(mock.call_count,len(s.LAB_PORTS))
            self.assertEqual([x["port"] for x in result["ports"] if x["open"]],[554])
            self.assertFalse(result["verified_camera"])
            self.assertTrue(s.lab_rtsp_candidate("192.168.1.96"))
            self.assertEqual(s.lab_probe(self.cameras,self.body)["status"],"cooldown")
            self.assertEqual(p.source(self.cameras,{"ip":"192.168.1.96","path":"/stream1","user":"","password":"","confirmed":True}),"rtsp://192.168.1.96:554/stream1")

    def test_no_outside_or_unconfirmed(self):
        with patch.object(s.socket,"create_connection") as mock:
            for body in ({"ip":"8.8.8.8","confirmed":True},{"ip":"192.168.1.255","confirmed":True},{"ip":"192.168.1.0","confirmed":True},{"ip":"192.168.2.1","confirmed":True},{"ip":"192.168.1.96","confirmed":False}):
                with self.assertRaises(ValueError):s.lab_probe(self.cameras,body)
            mock.assert_not_called()

    def test_expired_and_busy(self):
        with patch.object(s,"LAB_CANDIDATES",{"192.168.1.96":(time.monotonic()-301,(554,))}):
            self.assertFalse(s.lab_rtsp_candidate("192.168.1.96"))
        with s.LOCK:
            self.assertEqual(s.lab_probe(self.cameras,self.body)["status"],"busy")

    def test_stream_allowlist_no_secret(self):
        self.assertEqual(p.lab_streams(self.config),[{"name":"tapo_test","protocols":["tapo"]},{"name":"xiaomi_test","protocols":["xiaomi"]}])
        self.assertEqual(p.lab_source(self.config,{"stream":"xiaomi_test","confirmed":True}),"rtsp://127.0.0.1:8554/xiaomi_test")
        for value in ("unsafe/name","exec_test","rtsp://8.8.8.8",None):
            with self.assertRaises(ValueError):p.lab_source(self.config,{"stream":value,"confirmed":True})

    def test_ha_snapshot_validation(self):
        for entity in ("http://8.8.8.8","sensor.foo","camera.a/../../","camera.a?token=x",None):
            with self.assertRaises(ValueError):p.ha_snapshot({"entity":entity,"confirmed":True})
        with patch.dict("os.environ",{},clear=True):
            self.assertIsNone(p.ha_snapshot({"entity":"camera.foo","confirmed":True}))
        with patch.dict("os.environ",{"SUPERVISOR_TOKEN":"test"}),patch("urllib.request.build_opener") as opener:
            response=opener.return_value.open.return_value.__enter__.return_value
            response.headers.get_content_type.return_value="image/jpeg"
            response.read.return_value=b"\xff\xd8test"
            self.assertEqual(p.ha_snapshot({"entity":"camera.foo","confirmed":True}),("image/jpeg",b"\xff\xd8test"))
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,"http://supervisor/core/api/camera_proxy/camera.foo")
            self.assertEqual(req.get_header("Authorization"),"Bearer test")
            response.headers.get_content_type.return_value="text/html"
            self.assertIsNone(p.ha_snapshot({"entity":"camera.foo","confirmed":True}))
