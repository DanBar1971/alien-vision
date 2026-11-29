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


    def test_alarm_exact_duration_and_consent(self):
        import io,wave
        with wave.open(io.BytesIO(n.alarm_wav()),"rb") as w:
            self.assertEqual(w.getnframes(),24000)
            self.assertEqual(w.getframerate(),8000)
        with patch.object(n,"run") as run:
            with self.assertRaises(ValueError):n.alarm({"Cam":object()},"ffmpeg",{"camera":"Cam","confirmed":False})
            run.assert_not_called()
            n.alarm({"Cam":object()},"ffmpeg",{"camera":"Cam","confirmed":True})
            self.assertEqual(run.call_args.args[3],"go2rtc")

    def test_voice_routes_to_go2rtc(self):
        import base64
        with patch.object(n,"run",return_value={"status":"requested"}) as run:
            n.voice_message({"Cam":object()},"ffmpeg",{"camera":"Cam","format":"webm","data":base64.b64encode(b"sample").decode(),"confirmed":True})
            self.assertEqual(run.call_args.args[3],"go2rtc")

    def test_cloud_explicit_duarte_and_path(self):
        with patch.dict(n.os.environ,{"SUPERVISOR_TOKEN":"test"}),patch.object(n.audio,"ha",return_value={"url":"https://example.invalid/a","path":"/api/tts_proxy/test.wav"}) as ha,patch.object(n.http.client,"HTTPConnection") as conn:
            response=conn.return_value.getresponse.return_value
            response.status=200;response.read.return_value=b"wav";response.getheader.return_value="audio/wav"
            self.assertEqual(n.cloud_audio("Olá","DuarteNeural"),("wav",b"wav"))
            self.assertEqual(ha.call_args.args[2]["options"]["voice"],"DuarteNeural")
            self.assertEqual(ha.call_args.args[2]["engine_id"],"tts.home_assistant_cloud")
            ha.assert_called_once()
            self.assertEqual(ha.call_args.args[2]["language"],"pt-PT")
            self.assertEqual(conn.return_value.request.call_args.args[1],"/core/api/tts_proxy/test.wav")
        with patch.dict(n.os.environ,{"SUPERVISOR_TOKEN":"test"}),patch.object(n.audio,"ha",return_value={"path":"https://example.invalid/a"}),patch.object(n.http.client,"HTTPConnection") as conn:
            with self.assertRaises(ValueError):n.cloud_audio("Olá","DuarteNeural")
            conn.assert_not_called()

    def test_audio_conversion_real(self):
        import shutil,io,wave
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg:self.skipTest("ffmpeg unavailable")
        data,wav=n.from_pcm(ffmpeg,"wav",n.alarm_wav(),3)
        self.assertEqual(len(data),24000)
        with wave.open(io.BytesIO(wav),"rb") as w:self.assertEqual(w.getnframes(),24000)

    def test_optional_go2rtc_counters(self):
        self.assertEqual(n.sent_bytes({"consumers":[{"connection":{"bytes_send":123}}]}),123)
        self.assertEqual(n.sent_bytes({"consumers":[]}),0)
