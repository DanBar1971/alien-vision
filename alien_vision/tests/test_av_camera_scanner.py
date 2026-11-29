import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_camera_scanner as s

class ScannerTests(unittest.TestCase):
    def cameras(self):
        return {"Sul":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.12")),"Norte":SimpleNamespace(onvif=SimpleNamespace(host="192.168.1.13"))}
    def test_allowed_networks(self):
        self.assertEqual(s.networks(self.cameras()),["192.168.1.0/24"])
        for n in ("192.168.0.0/16","192.168.2.0/24","8.8.8.0/24"):
            with self.assertRaises(ValueError):s.scan(self.cameras(),n)
    def test_candidates(self):
        with patch.object(s,"LAST_FINISHED",0),patch.object(s,"probe_host",side_effect=lambda ip:[554] if ip in ("192.168.1.12","192.168.1.20") else []) as probe:
            result=s.scan(self.cameras(),"192.168.1.0/24")
            self.assertEqual(result["hosts_tested"],254)
            self.assertEqual(probe.call_count,254)
            self.assertEqual(result["new_candidates"],1)
            self.assertEqual(result["candidates"][0]["known"],["Sul"])
            self.assertEqual(result["known_without_match"][0]["names"],["Norte"])
            self.assertEqual(s.scan(self.cameras(),"192.168.1.0/24")["status"],"cooldown")
    def test_no_concurrent_scan(self):
        with s.LOCK:
            self.assertEqual(s.scan(self.cameras(),"192.168.1.0/24")["status"],"busy")
