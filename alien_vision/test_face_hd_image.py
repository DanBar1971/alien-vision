"""Run in the candidate image; synthetic geometry only, no personal images."""
import unittest
from types import SimpleNamespace
import time
import cv2
import numpy as np
from frigate.api import av_face_hd as hd

class HDTests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(42)
        self.high=rng.integers(0,256,(360,640,3),dtype=np.uint8)
        self.low=cv2.resize(self.high,(320,180),interpolation=cv2.INTER_AREA)
        self.box=(60,40,180,140)

    def test_map_preserves_native_hd(self):
        roi=hd.mapped_person(self.low,self.high,self.box)
        self.assertIsNotNone(roi)
        self.assertEqual(roi.shape,(200,240,3))
        np.testing.assert_array_equal(roi,self.high[80:280,120:360])

    def test_reject_different_frame_and_geometry(self):
        changed=self.high.copy()
        changed[80:280,120:360]=255-changed[80:280,120:360]
        self.assertIsNone(hd.mapped_person(self.low,changed,self.box))
        self.assertIsNone(hd.mapped_person(self.low,self.high[:250],self.box))
        self.assertIsNone(hd.mapped_person(self.low,self.low,self.box))

    def test_quality(self):
        self.assertFalse(hd.quality(self.high[:31,:31],hd.DEFAULT))
        self.assertFalse(hd.quality(np.zeros((100,100,3),np.uint8),hd.DEFAULT))
        self.assertTrue(hd.quality(self.high[:100,:100],hd.DEFAULT))

    def test_unique_detection(self):
        row=np.array([20,20,80,80,0,0,0,0,0,0,0,0,0,0,.99])
        class Detector:
            def setInputSize(self,size): pass
            def detect(self,image): return None,np.array([row])
        d=Detector()
        self.assertEqual(hd.unique_face_box(d,self.high,.8),(20,20,100,100))
        d.detect=lambda image:(None,np.array([row,row]))
        self.assertIsNone(hd.unique_face_box(d,self.high,.8))

    def test_source_only_existing_local_record(self):
        c=SimpleNamespace(ffmpeg=SimpleNamespace(inputs=[
            SimpleNamespace(roles=["record"],path="rtsp://127.0.0.1:8554/main"),
            SimpleNamespace(roles=["detect"],path="rtsp://127.0.0.1:8554/sub")]))
        self.assertEqual(hd.recording_stream(c),"main")
        for path in ["rtsp://192.168.1.1:8554/main","rtsp://127.0.0.1:8554/sub",
                     "rtsp://127.0.0.1:8554/main?foo=bar"]:
            c.ffmpeg.inputs[0].path=path
            self.assertIsNone(hd.recording_stream(c))

    def test_reserved_capture_for_exact_object(self):
        c=hd.Capture()
        c.result=("camera","main","A",time.monotonic(),self.high)
        self.assertIsNone(c.sample("camera","main","/bin/false","B"))
        self.assertIs(c.sample("camera","main","/bin/false","A"),self.high)
        self.assertIsNone(c.result)

    def test_setting_bounds(self):
        self.assertEqual(hd.validate(hd.DEFAULT),hd.DEFAULT)
        for settings in [{**hd.DEFAULT,"min_side":0},{**hd.DEFAULT,"source":"http"},
                         {**hd.DEFAULT,"min_sharpness":-1},{**hd.DEFAULT,"min_side":True}]:
            with self.assertRaises(ValueError):hd.validate(settings)

if __name__=="__main__":
    unittest.main()
