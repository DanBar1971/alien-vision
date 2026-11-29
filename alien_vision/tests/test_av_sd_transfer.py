import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_sd_transfer as s

class TransferTests(unittest.TestCase):
    def test_receive(self):
        session=Mock()
        session.session=1
        session.read.side_effect=[s.cm.HEADER.pack(255,0,1,1,1426,3),b"abc",s.cm.HEADER.pack(255,0,1,2,1423,0)]
        out=io.BytesIO()
        self.assertEqual(s.receive(session,out),3)
        self.assertEqual(out.getvalue(),b"abc")
    def test_reject_large_packet(self):
        session=Mock()
        session.session=1
        session.read.return_value=s.cm.HEADER.pack(255,0,1,1,1426,s.PACKET+1)
        with self.assertRaises(ValueError):s.receive(session,io.BytesIO())
    def test_storage(self):
        self.assertEqual(s.partitions([{"Partition":[{"TotalSpace":"0x100","RemainSpace":"0x80","Status":"Normal"}]}]),[{"disk":0,"partition":0,"total_mib":256,"free_mib":128,"status":"Normal"}])
