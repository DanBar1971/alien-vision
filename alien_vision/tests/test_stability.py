import asyncio
import importlib.util
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod
monitor=load("av_monitor")
osd=load("av_osd")
worker_patch=load("patch_record_worker")

class Stability(unittest.TestCase):
    def test_disk_deltas(self):
        self.assertEqual(monitor.disk_delta({"nvme0n1":[10,20,30,40,50]},{"nvme0n1":[12,26,32,50,70]},2),
                         {"nvme0n1":{"await_ms":4.0,"busy_percent":1.0,"operations":4}})
        self.assertEqual(monitor.disk_delta({"sdx":[10,20,30,40,50]},{"sdx":[1,2,3,4,5]},2),{})

    def test_bounded_sample_and_deduplication(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(monitor,"PATH",Path(tmp)/"samples.json"),patch.object(monitor,"disk_counters",return_value={}):
            now=int(time.time())
            for stamp,cpu in [(now-120,"92"),(now-60,"40"),(now-60,"99"),(now,"35")]:
                monitor.capture({"service":{"last_updated":stamp},"cpu_usages":{"frigate.full_system":{"cpu":cpu,"mem":"70"}},"cameras":{}})
            s=monitor.summary()
            self.assertEqual(s["samples"],3)
            self.assertEqual(s["cpu"],{"mean":55.7,"peak":92.0})
            self.assertEqual(s["ram"]["peak"],70.0)
            self.assertNotIn("counters",s)

    def test_worker_patch_rejects_async_drift(self):
        p=worker_patch.patch('"""demo"""\n@route\nasync def test(a: str):\n    return a\n',("test",))
        self.assertIn("@route\n@background_record_query\ndef test",p)
        with self.assertRaises(ValueError):
            worker_patch.patch('"""demo"""\nasync def test():\n    await x()\n',("test",))

    def test_read_only_osd(self):
        class Media:
            async def GetProfiles(self):
                return [{"Name":"main","VideoSourceConfiguration":{"token":"one"}},{"Name":"sub","VideoSourceConfiguration":{"token":"one"}}]
            async def GetOSDs(self, params):
                if params!={"ConfigurationToken":"one"}:raise ValueError()
                return [{"TextString":{"Type":"Plain","PlainText":"CAM01"}}]
            async def GetOSDOptions(self, params):
                return {"MaximumNumberOfOSDs":2}
        class Camera:
            async def create_media_service(self):return Media()
        class Controller:
            cams={"Norte":{"init":True,"onvif":Camera()}}
        result=asyncio.run(osd.read_osd(Controller(),"Norte"))
        self.assertEqual(result["status"],"readable")
        self.assertEqual(len(result["profiles"]),1)
        self.assertEqual(result["profiles"][0]["osds"][0]["text"],"CAM01")
        self.assertTrue(result["profiles"][0]["options"])

if __name__=="__main__":unittest.main()
