"""Broker validation and job lifecycle without private media or model runtime."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import av_neural as n

class BrokerTests(unittest.TestCase):
    def setUp(self):
        n.JOB=None
    def tearDown(self):
        if n.JOB and n.JOB.get("fd") is not None:
            n.finish(n.JOB,"cancelled","cleanup")
        n.JOB=None
    def test_video_range(self):
        n.validate_window("snapshot", 0, None)
        n.validate_window("video", 0, None)
        n.validate_window("video", 34, 46)
        for args in [("snapshot", 0, 1), ("video", -1, 2), ("video", 1, None),
                     ("video", 2, 1), ("video", 0, float("inf")), ("video", float("nan"), 1)]:
            with self.assertRaises(ValueError):
                n.validate_window(*args)

    def test_profile_save_restore_reset(self):
        with tempfile.TemporaryDirectory() as d,patch.object(n,"PROFILE_PATH",Path(d)/"profiles.json"):
            cams={"a":1,"b":1}
            self.assertFalse(n.profile("a",cams)["saved"])
            p=n.default_profile();p["fps"]=7;p["classes"]=["vehicle"]
            self.assertTrue(n.profile("a",cams,p)["saved"])
            self.assertEqual(n.profile("a",cams)["profile"],p)
            self.assertEqual(n.profile("b",cams)["profile"],n.default_profile())
            with self.assertRaises(ValueError):n.profile("a",cams,{**p,"autostart":True})
            with self.assertRaises(ValueError):n.profile("missing",cams,p)
            self.assertFalse(n.profile("a",cams,{"reset":True})["saved"])
    def test_camera_streams(self):
        from types import SimpleNamespace as NS
        cfg=NS(cameras={"cam":NS(live=NS(streams={"Sub":"cam_sub","Bad":"../bad","Other":"not_allowed"}))},
               go2rtc=NS(model_dump=lambda:{"streams":{"cam":["rtsp://local"],"cam_sub":"rtsp://local/sub","not_allowed":"exec:test","unrelated":"rtsp://local/other"}}))
        self.assertEqual(n.camera_streams(cfg,"cam"),["cam","cam_sub"])
        self.assertEqual(n.camera_streams(cfg,"unknown"),[])
        body={"action":"start","camera":"cam","stream":"unrelated","seconds":60,"confirmed":True,**n.default_profile()}
        with self.assertRaises(ValueError):n.start_live("alice",cfg,body)
        self.assertIsNone(n.live_status("alice",cfg,"cam")["job"])
    def test_live_report_persists_without_media(self):
        import time,json
        with tempfile.TemporaryDirectory() as d,patch.object(n,"REPORT_PATH",Path(d)/"reports.json"),patch.object(n,"TELEMETRY_PATH",Path(d)/"telemetry.json"):
            job={"id":"test","camera":"cam","owner":"alice","model":n.MODEL_NAMES[0],"device":"CPU","kind":"live","state":"complete","started_at":time.time()-60,"seconds":60,"fps":5,"confidence":.45,"classes":["vehicle"],"metrics":{"frames":250,"actual_fps":4.9,"objects":[{"box":[1,2,3,4]}],"rss_mib":200,"nan":float("nan")},"samples":[{"timestamp":1,"frames":250}],"max_objects":{"vehicle":2},"preview":{"jpeg":"secret"}}
            n.record_live(job,final=True)
            rows=n.saved_reports("alice","cam")
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["metrics"]["frames"],250)
            self.assertEqual(rows[0]["max_objects_in_frame"],{"vehicle":2})
            self.assertEqual(n.saved_reports("bob","cam"),[])
            self.assertEqual(n.saved_reports("alice","other"),[])
            for forbidden in ("jpeg","secret","box","alice"):
                self.assertNotIn(forbidden,n.REPORT_PATH.read_text())
            self.assertNotIn("samples",json.loads(n.TELEMETRY_PATH.read_text()))
            from types import SimpleNamespace as NS
            cfg=NS(cameras={},go2rtc=NS(model_dump=lambda:{}))
            self.assertNotIn("samples",n.live_status("alice",cfg,"cam")["reports"][0])
            self.assertEqual(n.live_status("alice",cfg,"cam","test")["report_data"]["samples"],job["samples"])
            self.assertNotIn("report_data",n.live_status("bob",cfg,"cam","test"))
    def test_benchmark_metrics_persist_success_and_failure(self):
        import json
        with tempfile.TemporaryDirectory() as d,patch.object(n,"BENCHMARK_PATH",Path(d)/"bench.json"):
            j={"camera":"cam","model":n.MODEL_NAMES[0],"device":"CPU","state":"complete","result":{"summary":{"steady_p50_ms":10.2,"frames":1,"private":"secret"},"frames":[{"box":[1,2,3,4]}]}}
            n.record_benchmark(j)
            n.record_benchmark({**j,"device":"GPU","state":"error","error_code":"model_init","result":None})
            rows=json.loads(n.BENCHMARK_PATH.read_text())
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[0]["metrics"]["steady_p50_ms"],10.2)
            self.assertEqual(rows[1]["error_code"],"model_init")
            self.assertNotIn("secret",n.BENCHMARK_PATH.read_text())
            self.assertNotIn("box",n.BENCHMARK_PATH.read_text())
            n.record_benchmark(j)
            self.assertEqual(len(json.loads(n.BENCHMARK_PATH.read_text())),2)
    def test_rfdetr_catalog_and_profile(self):
        with tempfile.TemporaryDirectory() as d,patch.object(n,"MODELS",Path(d)),patch.object(n,"PROFILE_PATH",Path(d)/"profiles.json"):
            self.assertNotIn(n.RFDETR_MODEL,n.model_catalog())
            (Path(d)/(n.RFDETR_MODEL+".onnx")).touch()
            self.assertIn("dog",n.model_catalog()[n.RFDETR_MODEL])
            self.assertEqual(n.model_path(n.RFDETR_MODEL).suffix,".onnx")
            profile={**n.default_profile(),"model":n.RFDETR_MODEL,"classes":["dog","car","motorcycle","bike"]}
            self.assertTrue(n.profile("cam",{"cam":1},profile)["saved"])
            self.assertEqual(n.profile("cam",{"cam":1})["profile"],profile)
            with self.assertRaises(ValueError):n.profile("cam",{"cam":1},{**profile,"classes":["vehicle"]})
    def test_validate(self):
        args=["cam",n.MODEL_NAMES[0],"CPU","snapshot",.45,5,["vehicle"],{"cam":1}]
        n.validate(*args)
        for i,v in [(0,"unknown"),(1,"../../tmp"),(2,"AUTO"),(3,"rtsp"),(4,float("nan")),(5,100),(6,["dog"]),(6,["vehicle","vehicle"])]:
            copy=args.copy();copy[i]=v
            with self.subTest(i=i,v=v), self.assertRaises(ValueError):n.validate(*copy)
    def test_private_status_and_cleanup(self):
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root)/"job";folder.mkdir();(folder/"input").write_bytes(b"test")
            fd=os.open(Path(root)/"lock",os.O_CREAT|os.O_RDWR,0o600)
            n.JOB={"id":"job","state":"running","owner":"alice","camera":"cam","model":n.MODEL_NAMES[0],"device":"CPU","kind":"snapshot","message":"running","folder":folder,"fd":fd,"proc":None}
            self.assertIsNone(n.public("bob",{"cam":1})["job"])
            self.assertTrue(n.public("bob",{"cam":1})["busy"])
            with self.assertRaises(ValueError):n.cancel("bob")
            n.cancel("alice")
            self.assertFalse(folder.exists())
            self.assertEqual(n.public("alice",{"cam":1})["job"]["state"],"cancelled")
            self.assertIsNone(n.JOB["fd"])
    def test_result_not_sent_by_default(self):
        n.JOB={"id":"job","state":"complete","owner":"alice","camera":"cam","model":n.MODEL_NAMES[0],"device":"CPU","kind":"snapshot","message":"ok","finished":__import__("time").monotonic(),"result":{"summary":{"frames":1},"frames":[{}]}}
        self.assertNotIn("result",n.public("alice",{})["job"])
        self.assertIn("result",n.public("alice",{},True)["job"])
        self.assertIsNone(n.public("bob",{},True)["job"])

if __name__=="__main__":unittest.main()
