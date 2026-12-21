"""Synthetic tests: native timeline identity, separation, crop and bounded decoder."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_plate_multiframe as m
import av_history_preview as preview

def entry(ts, event_id="event1", camera="Norte", kind="visible", box=None, score=.9):
    return {"timestamp":ts,"source":"tracked_object","source_id":event_id,"camera":camera,
            "class_type":kind,"data":{"label":"car","box":box or [.1,.1,.6,.6],"score":score}}

class MultiFrameTests(unittest.TestCase):
    def setUp(self):
        self.event={"id":"event1","camera":"Norte","label":"car","has_clip":True,
                    "false_positive":False,"start_time":10.0,"end_time":20.0}

    def test_request_has_no_path_or_arbitrary_time(self):
        self.assertEqual(m.validate_request({"event_id":"event1","camera":"Norte"},["Norte"]),("event1","Norte"))
        for body in [{"event_id":"../recording","camera":"Norte"},
                     {"event_id":"event1","camera":"Other"},
                     {"event_id":"event1","camera":"Norte","path":"/tmp/test.mp4"}]:
            with self.assertRaises(ValueError):
                m.validate_request(body,["Norte"])

    def test_real_event_timestamped_boxes_not_static_or_interpolated(self):
        rows=[entry(10.1),entry(10.2,score=.1),entry(12.0,box=[.3,.1,.6,.6]),
              entry(16.0,box=[.2,.2,.6,.6]),entry(11.0,event_id="other"),
              entry(13.0,camera="Sul"),entry(14.0,kind="gone"),
              entry(15.0,box=[.8,.8,.4,.4]),entry(20.0),entry(9.0)]
        result=m.select_frames(self.event,rows)
        self.assertEqual([x["timestamp"] for x in result],[10.1,12.0,16.0])
        self.assertEqual(result[1]["box"],[.3,.1,.6,.6])
        self.assertEqual(len(result),m.MAX_FRAMES)

    def test_missing_data_does_not_invent_frames(self):
        self.assertEqual(m.select_frames(self.event,[entry(12.0),entry(12.2)]),
                         [{"timestamp":12.0,"box":[.1,.1,.6,.6]}])
        for bad in [{"end_time":None},{"label":"person"},{"has_clip":False},{"false_positive":True}]:
            with self.assertRaises(ValueError):
                m.select_frames({**self.event,**bad},[entry(12.0)])

    def test_crop_rejects_bad_box_aspect_and_small_vehicle(self):
        import cv2
        import numpy as np
        image=np.zeros((240,320,3),np.uint8)
        image[48:192,64:256]=[40,100,180]
        ok,raw=cv2.imencode(".jpg",image)
        self.assertTrue(ok)
        crop=m.crop_jpeg(raw.tobytes(),[.2,.2,.6,.6],320,240)
        decoded=cv2.imdecode(np.frombuffer(crop,np.uint8),cv2.IMREAD_COLOR)
        self.assertLessEqual(abs(decoded.shape[0]-144),1)
        self.assertLessEqual(abs(decoded.shape[1]-192),1)
        self.assertTrue(crop.startswith(bytes.fromhex("ffd8ff")))
        for box,width,height in [([.2,.2,.6,.6],640,360),([0,0,.01,.01],320,240),
                                ([0,0,1.1,1],320,240)]:
            with self.assertRaises(ValueError):
                m.crop_jpeg(raw.tobytes(),box,width,height)

    def test_distinct_frames_from_real_synthetic_mp4(self):
        ffmpeg=shutil.which("ffmpeg")
        self.assertIsNotNone(ffmpeg,"ffmpeg is required for the candidate test")
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            video=root/"fixture.mp4"
            subprocess.run([ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-f","lavfi",
                            "-i","testsrc2=size=320x240:rate=10","-t","2","-threads","1",
                            "-c:v","mpeg4",str(video)],check=True,timeout=20)
            with patch.object(preview,"ROOT",root):
                first=m.recording_frame(ffmpeg,video,10.,12.,10.1)
                second=m.recording_frame(ffmpeg,video,10.,12.,11.1)
                a=m.crop_jpeg(first,[.1,.1,.8,.8],320,240)
                b=m.crop_jpeg(second,[.1,.1,.8,.8],320,240)
                self.assertNotEqual(a,b)
                with self.assertRaises(ValueError):
                    m.recording_frame(ffmpeg,video,10.,12.,12.)
                with self.assertRaises(ValueError):
                    m.recording_frame(ffmpeg,Path("/tmp/non-existent.mp4"),10.,12.,11.)
if __name__=="__main__":
    unittest.main()
