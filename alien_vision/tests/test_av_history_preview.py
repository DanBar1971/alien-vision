import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_history_preview as h

class HistoryTests(unittest.TestCase):
    def test_validate(self):
        self.assertEqual(h.validate({"Sul":None},{"camera":"Sul","timestamp":1795937610,"confirmed":True}),("Sul",1795937610))
        for bad in (float("inf"),True,-1):
            with self.assertRaises(ValueError):h.validate({"Sul":None},{"camera":"Sul","timestamp":bad,"confirmed":True})
    def test_local_file_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"recordings";root.mkdir()
            p=root/"clip.mp4";p.write_bytes(b"test")
            other=Path(d)/"other.mp4";other.write_bytes(b"test")
            with patch.object(h,"ROOT",root):
                self.assertEqual(h.source(p),p)
                with self.assertRaises(ValueError):h.source(other)
    def test_invalid_duration(self):
        with patch.object(h.subprocess,"run") as run:
            with self.assertRaises(ValueError):h.render("ffmpeg","none",0,16)
            run.assert_not_called()


    def test_bounded_index_and_segment(self):
        cams={"Sul":None}
        self.assertEqual(h.index_request(cams,{"camera":"Sul","after":100,"before":3700}),("Sul",100,3700))
        for bad in (3701,True,float("inf")):
            with self.assertRaises(ValueError):h.index_request(cams,{"camera":"Sul","after":100,"before":bad})
        with self.assertRaises(ValueError):h.segment_request(cams,{"camera":"Sul","timestamp":101,"confirmed":False,"mode":"original"})
        with patch.object(h,"original",return_value=("file",123)):
            self.assertEqual(h.segment("ffmpeg","db_path",100,110,104,"original"),("file",123,100,110,4))
        with patch.object(h,"render",return_value=("file",456)) as r:
            self.assertEqual(h.segment("ffmpeg","db_path",100,135,105,"h264"),("file",456,105,120,0))
            r.assert_called_once_with("ffmpeg","db_path",5,15)

    def test_original_bound_and_file_scope(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"recordings";root.mkdir()
            p=root/"clip.mp4";p.write_bytes(b"\x00\x00\x00\x18ftyp"+b"test")
            with patch.object(h,"ROOT",root):
                f,size=h.original(p)
                with f:self.assertEqual(f.read(),p.read_bytes())
                self.assertEqual(size,p.stat().st_size)
                with patch.object(h,"MAX_ORIGINAL",4):
                    with self.assertRaises(ValueError):h.original(p)
                with self.assertRaises(ValueError):h.original(Path(d)/"outside.mp4")


    def test_real_h264_segment_conversion(self):
        import shutil,subprocess
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg:self.skipTest("ffmpeg unavailable")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"recordings";root.mkdir()
            p=root/"clip.mp4"
            subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","color=size=128x96:rate=8","-t","2","-c:v","libx264","-threads","1","-pix_fmt","yuv420p",str(p)],check=True)
            with patch.object(h,"ROOT",root):
                f,size,begin,end,offset=h.segment(ffmpeg,p,100,102,100.5,"h264")
                with f:data=f.read()
                self.assertEqual((begin,end,offset),(100.5,102,0))
                self.assertEqual(size,len(data))
                subprocess.run([ffmpeg,"-v","error","-f","mp4","-i","pipe:0","-f","null","-"],input=data,check=True)
