import asyncio
import ast
import sys
import threading
import time
import subprocess
import tempfile
import shutil
import unittest
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"alien_vision"))
from av_ptz_info import PTZInfoGuard
from av_review_gate import automatic_review_allowed
from patch_system_stability import TARGETS,patch_logger

class PTZTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.loop=asyncio.new_event_loop()
        ready=threading.Event()
        def run():
            asyncio.set_event_loop(self.loop)
            self.loop.call_soon(ready.set)
            self.loop.run_forever()
            self.loop.close()
        self.thread=threading.Thread(target=run,daemon=True)
        self.thread.start()
        self.assertTrue(ready.wait(2))
        self.calls=[]
        self.controller=SimpleNamespace(loop=self.loop,get_camera_info=self.camera)
        self.guard=PTZInfoGuard(response_timeout=.04,query_timeout=.15,cooldown=.2,max_pending=2)
    async def camera(self,name):
        self.calls.append(name)
        if name.startswith("slow"):
            await asyncio.sleep(.5)
        return {"features":["ptz"]} if name=="fast" else {}
    async def asyncTearDown(self):
        await asyncio.sleep(.18)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(2)
    async def test_unavailable_camera_does_not_block_loop(self):
        start=time.monotonic()
        requests=asyncio.gather(*(self.guard.get(self.controller,"slow") for _ in range(10)))
        await asyncio.sleep(.005)
        self.assertEqual(await self.guard.get(self.controller,"fast"),{"features":["ptz"]})
        self.assertEqual(await requests,[{}]*10)
        self.assertLess(time.monotonic()-start,.13)
        self.assertEqual(self.calls.count("slow"),1)
        self.assertEqual(await self.guard.get(self.controller,"slow"),{})
        self.assertEqual(self.calls.count("slow"),1)
        await asyncio.sleep(.17)
        self.assertEqual(await self.guard.get(self.controller,"slow"),{})
        self.assertEqual(self.calls.count("slow"),1)
    async def test_pending_budget(self):
        requests=asyncio.gather(self.guard.get(self.controller,"slow1"),self.guard.get(self.controller,"slow2"))
        await asyncio.sleep(.01)
        self.assertEqual(await self.guard.get(self.controller,"slow3"),{})
        await requests
        self.assertNotIn("slow3",self.calls)
    async def test_cancelled_browser_does_not_cancel_shared_query(self):
        task=asyncio.create_task(self.guard.get(self.controller,"slow"))
        await asyncio.sleep(.01)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):await task
        self.assertEqual(await self.guard.get(self.controller,"slow"),{})
        self.assertEqual(self.calls.count("slow"),1)

class SourceTests(unittest.TestCase):
    def test_exact_pinned_source(self):
        for name,patch in TARGETS.items():
            src=(ROOT/"frigate"/name).read_text()
            patched=patch(src)
            ast.parse(patched)
            self.assertNotEqual(src,patched)
        media=TARGETS["api/media.py"]((ROOT/"frigate/api/media.py").read_text())
        endpoint=next(n for n in ast.parse(media).body if isinstance(n,ast.AsyncFunctionDef) and n.name=="camera_ptz_info")
        self.assertTrue(any(isinstance(n,ast.Await) for n in ast.walk(endpoint)))
        self.assertNotIn("future.result()",ast.unparse(endpoint))
    def test_privacy_gate(self):
        for enabled in (False,True):
            config=SimpleNamespace(detect=SimpleNamespace(enabled=enabled))
            for topic in ("video","audio","lpr"):
                self.assertEqual(automatic_review_allowed(config,topic,110,100),enabled)
                self.assertFalse(automatic_review_allowed(config,topic,90,100))
            self.assertTrue(automatic_review_allowed(config,"api",90,100))
        source=TARGETS["review/maintainer.py"]((ROOT/"frigate/review/maintainer.py").read_text())
        self.assertIn("CameraConfigUpdateEnum.detect,",source)
        self.assertIn('updated_topics.get("detect", [])',source)
        self.assertIn("self.forcibly_end_segment(camera)",source)
        self.assertLess(source.index("if not automatic_review_allowed"),source.index("# Check if the current segment should be processed"))
    def test_audio_timestamps_real_ffmpeg(self):
        exe=shutil.which("ffmpeg")
        if not exe:self.skipTest("ffmpeg unavailable")
        p=subprocess.run([exe,"-v","error","-f","lavfi","-i","sine=frequency=440:sample_rate=16000:duration=1","-af","asetpts=PTS-if(gte(T\\,0.5)\\,0.3/TB\\,0),aresample=16000,asetpts=N/SR/TB","-f","s16le","-ac","1","-ar","16000","pipe:1"],capture_output=True,check=True)
        self.assertEqual(len(p.stdout),32000)
        self.assertNotIn(b"non monotonically",p.stderr)
    def test_log_redaction(self):
        src=(ROOT/"docker/main/rootfs/etc/s6-overlay/s6-rc.d/go2rtc-log/run").read_text()
        p=patch_logger(src).replace("exec logutil-service /dev/shm/logs/go2rtc","exec cat")
        sample='url=rtsp://example_user:example_pw@192.0.2.1:554/path\nstatus=healthy\n'
        r=subprocess.run(["bash","-c","\n".join(p.splitlines()[1:])],input=sample,text=True,capture_output=True,check=True)
        self.assertNotIn("example_pw",r.stdout)
        self.assertIn("rtsp://[redacted]@192.0.2.1:554/path",r.stdout)
        self.assertIn("status=healthy",r.stdout)
