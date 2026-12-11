import unittest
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
if __name__=="__main__":unittest.main()
