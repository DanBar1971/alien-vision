import tempfile
import base64
import json
import cv2
import numpy as np
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from frigate.api import av_camera_enroll as e
from frigate.config import FrigateConfig
from frigate.util.builtin import clean_camera_user_pass
from ruamel.yaml import YAML

class Enrollment(unittest.TestCase):
    def setUp(self):
        self.raw="mqtt:\n  enabled: false\ncameras: {}\n"
        self.cfg=SimpleNamespace(cameras={"existing":SimpleNamespace(onvif=SimpleNamespace(host="192.168.10.2"))},ffmpeg=SimpleNamespace(ffmpeg_path="ffmpeg"))
        self.body={"ip":"192.168.10.3","password":"test-only-secret","subtype":0,"confirmed":True,"name":"TapoLab","mode":"battery"}
        self.url=e.preview.tapo_source(self.cfg.cameras,{k:self.body[k] for k in ("ip","password","subtype","confirmed")})
        self.source=next(e.candidate_sources(self.url))
    def test_merge_and_native_schema(self):
        for mode in ("battery","nvr"):
            updated=e.merge(self.raw,"TapoLab",self.source,mode)
            d=YAML(typ="safe").load(updated)
            self.assertEqual(d["go2rtc"]["streams"]["TapoLab"],[self.source])
            self.assertNotIn("test-only-secret",updated)
            self.assertNotIn(self.source.split("@")[0].split(":")[-1],clean_camera_user_pass(self.source))
            self.assertEqual("TapoLab" in d["cameras"],mode=="nvr")
            if mode=="nvr":
                for key in ("detect","record","audio","motion"):
                    self.assertFalse(d["cameras"]["TapoLab"][key]["enabled"])
            FrigateConfig.parse_yaml(updated)
        changed=YAML(typ="safe").load(e.merge(self.raw,"TapoLab",self.source,"nvr",640,480))
        self.assertEqual(changed["cameras"]["TapoLab"]["detect"]["height"],480)
    def test_duplicate_and_invalid_source(self):
        updated=e.merge(self.raw,"TapoLab",self.source,"battery")
        for name in ("TapoLab","Another"):
            with self.assertRaises(ValueError):e.merge(updated,name,self.source,"battery")
        with self.assertRaises(ValueError):e.merge(self.raw,"TapoLab",self.url,"battery")
    def test_verified_exact_credential(self):
        calls=[]
        def sample(exe,url):
            calls.append(url)
            ok,jpeg=cv2.imencode(".jpg",np.zeros((480,640,3),dtype=np.uint8))
            assert ok
            yield b'{"status":"no_video"}\n' if len(calls)==1 else json.dumps({"jpeg":base64.b64encode(jpeg).decode()}).encode()+b"\n"
        with patch.object(e.preview,"tapo_frames",sample):
            result=e.verified_source(self.cfg,self.url)
        self.assertEqual(result,(calls[1],640,480))
        self.assertEqual(len(calls),2)
        self.assertNotIn("test-only-secret",result[0])
    def test_backup_before_write_and_failure_no_write(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"config.yml";p.write_text(self.raw)
            with patch.object(e,"verified_source",side_effect=ValueError("test failed")):
                with self.assertRaises(ValueError):e.enroll(self.cfg,self.body,p,lambda s:None,lambda a,b:None)
            self.assertEqual(p.read_text(),self.raw)
            with patch.object(e,"verified_source",return_value=(self.source,640,480)):
                r=e.enroll(self.cfg,self.body,p,lambda s:None,lambda a,b:None)
            self.assertTrue(r["restart_required"])
            self.assertNotIn("test-only-secret",p.read_text())
            self.assertEqual(next((p.parent/"av_config_backups").glob("*.yml")).read_text(),self.raw)

if __name__=="__main__":unittest.main()
