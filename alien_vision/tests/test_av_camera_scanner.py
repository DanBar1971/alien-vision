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
        with patch.object(s,"ws_discover",return_value={}),patch.object(s,"LAST_FINISHED",0),patch.object(s,"probe_host",side_effect=lambda ip:[554] if ip in ("192.168.1.12","192.168.1.20") else []) as probe:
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


    def test_existing_arp_only(self):
        data="IP address HW type Flags HW address Mask Device\n192.168.1.12 0x1 0x2 aa:bb:cc:dd:ee:ff * eth0\n192.168.1.13 0x1 0x0 00:00:00:00:00:00 * eth0\n8.8.8.8 0x1 0x2 aa:bb:cc:dd:ee:01 * eth0\n"
        with patch.object(s.Path,"read_text",return_value=data):
            self.assertEqual(s.local_neighbors(),{"192.168.1.12":"aa:bb:cc:dd:ee:ff"})


    def test_discovery_reply_is_bounded_and_local(self):
        import ipaddress
        xml=b'''<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing" xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"><s:Header><a:RelatesTo>urn:uuid:test</a:RelatesTo></s:Header><s:Body><d:ProbeMatches><d:ProbeMatch><d:Types>dn:NetworkVideoTransmitter</d:Types><d:Scopes>onvif://www.onvif.org/name/Test%20Camera</d:Scopes><d:XAddrs>http://192.168.1.20/onvif/device_service http://8.8.8.8/private</d:XAddrs></d:ProbeMatch></d:ProbeMatches></s:Body></s:Envelope>'''
        net=ipaddress.ip_network("192.168.1.0/24")
        result=s.discovery_reply(xml,"192.168.1.20",net,"urn:uuid:test")
        self.assertEqual(result["scopes"]["name"],"Test Camera")
        self.assertEqual(result["endpoints"],["http://192.168.1.20/onvif/device_service"])
        self.assertIsNone(s.discovery_reply(xml,"8.8.8.8",net,"urn:uuid:test"))
        self.assertIsNone(s.discovery_reply(xml,"192.168.1.20",net,"wrong"))
        self.assertIsNone(s.discovery_reply(b"<!DOCTYPE x>"+xml,"192.168.1.20",net,"urn:uuid:test"))
    def test_multicast_only_candidate(self):
        with patch.object(s,"LAST_FINISHED",0),patch.object(s,"probe_host",return_value=[]),patch.object(s,"ws_discover",return_value={"192.168.1.20":{"scopes":{"name":"Test"},"endpoints":[]}}):
            result=s.scan(self.cameras(),"192.168.1.0/24")
            self.assertEqual(result["new_candidates"],1)
            self.assertEqual(result["candidates"][0]["protocols"],["ONVIF WS-Discovery"])
            self.assertEqual(result["candidates"][0]["ports"],[])
