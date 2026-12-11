import unittest
import shutil,subprocess,tempfile
from pathlib import Path
from unittest.mock import patch
from av_face_lab import summarize,analyze,sample_media
class FaceLabTests(unittest.TestCase):
    def test_summary_excludes_names(self):
        self.assertEqual(summarize({"success":True,"score":.9,"face_name":"private"}),{"state":"library_match","score":.9})
        self.assertEqual(summarize({"success":True,"score":.2,"face_name":"unknown"})["state"],"unknown")
        self.assertEqual(summarize({"success":False,"message":"No face was detected."})["state"],"no_face")
        self.assertEqual(summarize(None)["state"],"engine_unavailable")
    def test_analyze_stops_on_unavailable(self):
        with patch("av_face_lab.sample_media",return_value=[b"jpeg"]*6):
            r=analyze(b"video","video/mpeg","ffmpeg",lambda _:None)
            self.assertEqual(r["samples_tested"],1)
            self.assertEqual(r["samples_available"],6)
    def test_limits(self):
        with self.assertRaises(ValueError):sample_media(b"data","text/plain","ffmpeg")
    @unittest.skipUnless(shutil.which("ffmpeg"),"ffmpeg unavailable")
    def test_real_media(self):
        ffmpeg=shutil.which("ffmpeg")
        with tempfile.TemporaryDirectory() as tmp:
            for ext,kind,codec in [("jpg","image/jpeg","mjpeg"),("png","image/png","png"),("mp4","video/mp4","mpeg4"),("mpg","video/mpeg","mpeg2video"),("ts","video/mp2t","mpeg2video")]:
                with self.subTest(ext=ext):
                    path=Path(tmp)/("sample."+ext)
                    cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-f","lavfi","-i","testsrc2=size=320x240:rate=25","-threads","1","-c:v",codec]
                    cmd+=["-frames:v","1"] if kind.startswith("image/") else ["-t","6"]
                    subprocess.run(cmd+[str(path)],check=True,timeout=20)
                    rows=sample_media(path.read_bytes(),kind,ffmpeg)
                    self.assertTrue(1<=len(rows)<=6)
                    self.assertTrue(all(x.startswith(bytes((255,216))) for x in rows))
                    if not kind.startswith("image/"):self.assertGreaterEqual(len(rows),2)
if __name__=="__main__":unittest.main()
