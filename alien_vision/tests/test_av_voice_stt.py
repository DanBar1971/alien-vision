import sys
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_voice_stt as s

class VoiceTests(unittest.TestCase):
    def test_capability(self):
        with patch.object(s.audio,"entity_state",return_value={"available":False,"state":"unknown"}),patch.object(s.audio,"ha",return_value={"languages":["pt"],"formats":["wav"],"codecs":["pcm"],"sample_rates":[16000],"bit_rates":[16],"channels":[1]}):
            self.assertTrue(s.readiness()["available"])
        with patch.object(s.audio,"entity_state",side_effect=ValueError()):
            self.assertFalse(s.readiness()["available"])
    def test_no_capture_without_consent_or_provider(self):
        with patch.object(s.talk,"source"),patch.object(s.talk,"listen") as listen,patch.object(s,"readiness",return_value={"available":False}):
            for consent in [False,True]:
                with self.assertRaises(ValueError):s.transcribe({},"ffmpeg",{"camera":"Cam","confirmed":consent})
            listen.assert_not_called()
    def test_only_local_stt(self):
        con=Mock()
        con.getresponse.return_value.status=200
        con.getresponse.return_value.read.return_value=b'{"result":"success","text":"ola"}'
        with patch.dict(s.os.environ,{"SUPERVISOR_TOKEN":"test"}),patch.object(s.http.client,"HTTPConnection",return_value=con):
            r=s.submit(b"wav")
        self.assertEqual(r["text"],"ola")
        self.assertFalse(r["conversation_executed"])
        self.assertEqual(con.request.call_args.args,("POST","/core/api/stt/stt.faster_whisper"))
        self.assertEqual(con.request.call_args.kwargs["body"],b"wav")
        self.assertIn("language=pt",con.request.call_args.kwargs["headers"]["X-Speech-Content"])
