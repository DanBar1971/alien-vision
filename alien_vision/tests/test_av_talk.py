import sys
import io
import wave
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_talk as t

class TalkTests(unittest.TestCase):
    def config(self,path="rtsp://127.0.0.1:8554/Sul",enabled=True):
        return {"Sul":SimpleNamespace(audio=SimpleNamespace(enabled=enabled),ffmpeg=SimpleNamespace(inputs=[SimpleNamespace(roles=["record","audio"],path=path)]))}
    def test_only_configured_restream(self):
        self.assertEqual(t.source(self.config(),"Sul"),"rtsp://127.0.0.1:8554/Sul")
        for path in ("rtsp://192.168.1.10:554/test","file:///etc/passwd","rtsp://127.0.0.1:8554/../test","rtsp://user:pass@127.0.0.1:8554/Sul"):
            with self.assertRaises(ValueError):t.source(self.config(path),"Sul")
        with self.assertRaises(ValueError):t.source(self.config(enabled=False),"Sul")
    def test_manual_only(self):
        with patch.object(t.subprocess,"run") as run:
            with self.assertRaises(ValueError):t.listen(self.config(),"ffmpeg",{"camera":"Sul","confirmed":False})
            run.assert_not_called()
    def test_valid_wav(self):
        with patch.object(t.subprocess,"run",return_value=SimpleNamespace(returncode=0,stdout=b"\x00\x00"*1600)) as run:
            data=t.listen(self.config(),"ffmpeg",{"camera":"Sul","confirmed":True})
            with wave.open(io.BytesIO(data),"rb") as w:
                self.assertEqual(w.getframerate(),16000);self.assertEqual(w.getnchannels(),1);self.assertEqual(w.getnframes(),1600)
            self.assertEqual(run.call_args.kwargs["timeout"],12)
    def test_missing_audio(self):
        with patch.object(t.subprocess,"run",return_value=SimpleNamespace(returncode=1,stdout=b"")):
            with self.assertRaises(ValueError):t.listen(self.config(),"ffmpeg",{"camera":"Sul","confirmed":True})
    def test_concurrency(self):
        with t.LOCK,patch.object(t.subprocess,"run") as run:
            with self.assertRaises(ValueError):t.listen(self.config(),"ffmpeg",{"camera":"Sul","confirmed":True})
            run.assert_not_called()


    def test_live_requires_explicit_confirmation(self):
        with patch.object(t.subprocess,"Popen") as run:
            with self.assertRaises(ValueError):t.live(self.config(),"ffmpeg",{"camera":"Sul","confirmed":False})
            run.assert_not_called()

    def test_live_yields_and_releases_lock_on_close(self):
        import subprocess
        import sys
        real=subprocess.Popen
        def producer(*args,**kwargs):
            return real([sys.executable,"-c","import sys,time;sys.stdout.buffer.write(b'x'*4096);sys.stdout.flush();time.sleep(10)"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
        with patch.object(t.subprocess,"Popen",side_effect=producer):
            chunks=t.live(self.config(),"ffmpeg",{"camera":"Sul","confirmed":True})
            try:
                self.assertEqual(len(next(chunks)),4096)
                self.assertTrue(t.LOCK.locked())
            finally:chunks.close()
            self.assertFalse(t.LOCK.locked())
