import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_native_talk as n

class NativeTests(unittest.TestCase):
    def test_requires_confirmation_and_mapping(self):
        cams={"Cam":object()}
        body={"camera":"Cam","name":"test.mp3","engine":"native","confirmed":True}
        with patch.object(n.audio,"read",return_value={}),patch.object(n.socket,"create_connection") as connect:
            with self.assertRaises(ValueError):n.play(cams,"ffmpeg",dict(body,confirmed=False))
            with self.assertRaises(ValueError):n.play(cams,"ffmpeg",body)
            connect.assert_not_called()
            self.assertFalse(n.active())
    def test_packet_padding_and_sequence(self):
        s=Mock();s.session=7;s.seq=3
        n.send(s,1432,b"abc",zero=True)
        header=s.sock.sendall.call_args.args[0][:n.cm.HEADER.size]
        self.assertEqual(n.cm.HEADER.unpack(header),(255,0,7,0,1432,3))
        self.assertEqual(s.seq,3)
        n.send(s,1432,b"abc")
        self.assertEqual(s.seq,4)
        with patch.object(n,"send") as send:
            r=n.paced(s,b"x"*321,threading.Event(),threading.Event(),zero=True)
            self.assertEqual(r["packets"],2)
            self.assertEqual(r["status"],"sent")
            self.assertEqual(send.call_args.args[2],n.MEDIA_HEADER+b"x"+b"\xd5"*319)
            self.assertTrue(send.call_args.kwargs["zero"])
    def test_cancel_and_stop(self):
        e=threading.Event()
        with n.GUARD:n.ACTIVE["Cam"]=e
        try:
            self.assertEqual(n.stop({"Cam":object()},{"camera":"Cam","confirmed":True})["status"],"stopping")
            self.assertTrue(e.is_set())
            with patch.object(n,"send") as send:
                r=n.paced(Mock(),b"x"*320,e,threading.Event())
                self.assertEqual(r["status"],"stopped")
                send.assert_not_called()
        finally:
            with n.GUARD:n.ACTIVE.clear()
    def test_no_burst_after_stall(self):
        import time
        times=[]
        def slow(*args,**kwargs):
            times.append(time.monotonic())
            if len(times)==1:time.sleep(.12)
        with patch.object(n,"send",side_effect=slow):
            r=n.paced(Mock(),b"x"*960,threading.Event(),threading.Event())
        self.assertEqual(r["packets"],3)
        self.assertGreaterEqual(times[2]-times[1],.035)
        self.assertGreater(r["max_gap_ms"],100)
