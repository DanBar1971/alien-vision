import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as S
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_stream_probe as p

class TransportTests(unittest.TestCase):
    def config(self,urls=None):
        c=S(live=S(streams={"Main":"Sul","Sub":"Sul_sub"}),onvif=S(host="192.168.1.15",user="authorized",password="a:b@"))
        return S(cameras={"Sul":c},go2rtc=S(model_dump=lambda:{"streams":{"Sul":urls or ["rtsp://authorized:x@192.168.1.15:554/main"],"Sul_sub":"rtsp://192.168.1.15/sub"}}))
    def body(self,**changes):
        return dict({"camera":"Sul","stream":"Sul","protocol":"rtsp","subtype":0,"confirmed":True},**changes)
    def test_sources(self):
        c=self.config()
        self.assertEqual(p.source(c,self.body()),"rtsp://authorized:x@192.168.1.15:554/main")
        self.assertEqual(p.source(c,self.body(protocol="dvrip",subtype=1)),"dvrip://authorized:a%3Ab%40@192.168.1.15:34567?channel=0&subtype=1")
        self.assertEqual(p.inventory(c)["cameras"][0]["streams"],["Sul","Sul_sub"])
    def test_reject_other_hosts_and_unconfirmed(self):
        for url in ("rtsp://192.168.1.99/main","rtsp://8.8.8.8/main","exec:other","rtsp://192.168.1.15/main#foo"):
            with self.assertRaises(ValueError):p.source(self.config([url]),self.body())
        with self.assertRaises(ValueError):p.source(self.config(),self.body(confirmed=False))
        with self.assertRaises(ValueError):p.source(self.config(),self.body(stream="Other"))
        with self.assertRaises(ValueError):p.source(self.config(),self.body(protocol="dvrip",subtype=True))
    def test_loopback_only(self):
        c=p.settings("dvrip://example",12345,"av_test")
        self.assertEqual(c["rtsp"]["listen"],"127.0.0.1:12345")
        for key in ("api","webrtc","rtmp","srt"):self.assertEqual(c[key]["listen"],"")
    def test_progress(self):
        x=p.Progress()
        x.read(b"frame=0",.2);x.read(b"frame=4",1);x.read(b"frame=4",2);x.read(b"frame=20",3)
        v=x.result(5,"sampled")
        self.assertEqual(v["video_frames"],20)
        self.assertEqual(v["first_progress_seconds"],1)
        self.assertEqual(v["max_progress_gap_seconds"],2)
        self.assertEqual(v["average_frames_per_second"],4)
        self.assertEqual(v["progress_updates"],2)
