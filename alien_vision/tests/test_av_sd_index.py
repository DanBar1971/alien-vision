import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_sd_index as s

class SDIndexTests(unittest.TestCase):
    def setUp(self):
        self.cameras={"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.15",user="authorized",password="secret"))}
        self.body={"camera":"Sul","start":"2026-11-29T01:00","end":"2026-11-29T02:00","confirmed":True}
    def test_explicit_and_bounded(self):
        with patch.object(s.socket,"create_connection") as connect:
            for changes in ({"confirmed":False},{"camera":"unknown"},{"end":"2026-12-01T01:00"},{"end":"2026-11-29T00:00"}):
                with self.assertRaises(ValueError):s.query(self.cameras,dict(self.body,**changes))
            connect.assert_not_called()
    def test_list_only(self):
        with patch.object(s.socket,"create_connection"),patch.object(s.cm,"Session") as session:
            q=session.return_value
            q.login.return_value=True
            q.session=1
            q.exchange.return_value={"Ret":100,"OPFileQuery":[{"BeginTime":"2026-11-29 01:00:00","EndTime":"2026-11-29 01:05:00","FileName":"private"}]}
            result=s.query(self.cameras,self.body)
            self.assertEqual(result["status"],"complete")
            self.assertEqual(len(result["recordings"]),1)
            row=result["recordings"][0]
            self.assertEqual(row["start"],"2026-11-29 01:00:00")
            self.assertEqual(row["end"],"2026-11-29 01:05:00")
            self.assertEqual(s.resolve("Sul",row["download_id"])["FileName"],"private")
            with self.assertRaises(ValueError):s.resolve("other",row["download_id"])
            self.assertEqual(q.exchange.call_args.args[0],1440)
            q.exchange.assert_called_once()
    def test_auth_failure(self):
        with patch.object(s.socket,"create_connection"),patch.object(s.cm,"Session") as session:
            session.return_value.login.return_value=False
            self.assertEqual(s.query(self.cameras,self.body)["status"],"authentication_rejected")
            session.return_value.exchange.assert_not_called()
