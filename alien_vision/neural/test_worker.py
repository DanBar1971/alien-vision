"""Real model end-to-end worker smoke with generated, non-private media."""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

class WorkerTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("AV_NEURAL_TEST_MODELS"),"No provisioned models")
    def test_jpeg_and_mp4(self):
        import av
        import numpy as np
        from PIL import Image
        from run_job import process
        model=Path(os.environ["AV_NEURAL_TEST_MODELS"])/"person-vehicle-bike-detection-2001.xml"
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); jpg=root/"input.jpg"; video=root/"input.mp4"; out=root/"output.json"
            Image.new("RGB",(320,240),(30,45,60)).save(jpg,"JPEG")
            with av.open(str(video),"w",format="mp4") as container:
                stream=container.add_stream("mpeg4",rate=10)
                stream.width=320;stream.height=240;stream.pix_fmt="yuv420p"
                for i in range(12):
                    frame=av.VideoFrame.from_ndarray(np.full((240,320,3),i*10,dtype=np.uint8),format="rgb24")
                    for packet in stream.encode(frame): container.mux(packet)
                for packet in stream.encode(): container.mux(packet)
            for kind,path in (("snapshot",jpg),("video",video)):
                with self.subTest(kind=kind):
                    process(SimpleNamespace(model=model,device="CPU",confidence=.45,classes=["vehicle","person","bike"],
                                            kind=kind,input=path,output=out,fps=5,benchmark=kind=="snapshot"))
                    d=json.loads(out.read_text())
                    self.assertEqual(d["summary"]["kind"],kind)
                    self.assertGreaterEqual(d["summary"]["initialization_ms"],0)
                    if kind=="snapshot":self.assertEqual(d["summary"]["steady_samples"],12)
                    self.assertGreaterEqual(d["summary"]["frames"],1 if kind=="snapshot" else 4)
                    self.assertEqual(d["summary"]["frames"],len(d["frames"]))
                    self.assertTrue(all(f["inference_ms"]>=0 for f in d["frames"]))

if __name__=="__main__":unittest.main()
