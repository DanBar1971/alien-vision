import base64
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_ptt as p

class PTTTests(unittest.TestCase):
    def body(self,**changes):
        return dict({"camera":"Sul","format":"webm","data":base64.b64encode(b"sample").decode(),"confirmed":True},**changes)
    def test_explicit_and_bounded(self):
        for changes in ({"confirmed":False},{"format":"rtsp"},{"data":"!!"},{"data":base64.b64encode(b"x"*(p.MAX_INPUT+1)).decode()}):
            with self.assertRaises(ValueError):p.decode(self.body(**changes))
        self.assertEqual(p.decode(self.body()),("webm",b"sample"))
    def test_no_mapping_no_network(self):
        with patch.object(p.audio,"read",return_value={}),patch.object(p.socket,"create_connection") as connect:
            with self.assertRaises(ValueError):p.speak({"Sul":object()},"ffmpeg",self.body())
            connect.assert_not_called()
    def test_conversion_is_bounded(self):
        with patch.object(p.subprocess,"run",return_value=SimpleNamespace(returncode=0,stdout=b"\xd5"*320)) as run:
            self.assertEqual(len(p.convert("ffmpeg","webm",b"x")),320)
            self.assertEqual(run.call_args.kwargs["timeout"],8)
            self.assertIn("pipe",run.call_args.args[0])
    def test_rejected_claim_no_start(self):
        from unittest.mock import Mock
        session=Mock()
        session.session=1
        session.exchange.return_value={"Ret":103}
        with patch.object(p,"send_raw") as raw:
            with self.assertRaises(ValueError):p.send_packets(session,b"\xd5"*320)
            raw.assert_not_called()
    def test_auth_failure_no_packets(self):
        cam=SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.20",user="authorized",password="secret"))
        with patch.object(p.audio,"read",return_value={"Sul":{"speaker":"media_player.test_speaker"}}),patch.object(p.audio,"entity_state",return_value={"available":True,"state":"idle"}),patch.object(p,"convert",return_value=b"\xd5"*320),patch.object(p.socket,"create_connection"),patch.object(p.cm,"Session") as session,patch.object(p,"send_packets") as packets:
            session.return_value.login.return_value=False
            with self.assertRaises(ValueError):p.speak({"Sul":cam},"ffmpeg",self.body())
            packets.assert_not_called()
