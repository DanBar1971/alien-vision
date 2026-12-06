"""Offline Tapo preview validation. No real camera access."""
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from frigate.api import av_camera_preview as p

class TapoPreviewTests(unittest.TestCase):
    def setUp(self):
        self.cams={"existing":SimpleNamespace(onvif=SimpleNamespace(host="192.168.10.2"))}
        self.body={"ip":"192.168.10.3","password":"test@secret:?#","subtype":1,"confirmed":True}
        self.patch=patch.dict(p.scanner.LAB_CANDIDATES,{"192.168.10.3":(time.monotonic(),(8800,))},clear=True)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_exact_local_source_and_escaped_password(self):
        self.assertEqual(p.tapo_source(self.cams,self.body),"tapo://test%40secret%3A%3F%23@192.168.10.3:8800?subtype=1")

    def test_refuses_unconfirmed_outside_lan_and_extra_fields(self):
        for body in ({**self.body,"confirmed":False},{**self.body,"ip":"8.8.8.8"},
                     {**self.body,"subtype":True},{**self.body,"subtype":2},
                     {**self.body,"password":""},{**self.body,"url":"http://example.test/"}):
            with self.subTest(body=body),self.assertRaises(ValueError):
                p.tapo_source(self.cams,body)

    def test_recent_port_probe_required(self):
        for candidate in ((time.monotonic()-10000,(8800,)),(time.monotonic(),(554,))):
            p.scanner.LAB_CANDIDATES[self.body["ip"]]=candidate
            with self.assertRaises(ValueError):
                p.tapo_source(self.cams,self.body)

if __name__=="__main__":
    unittest.main()
