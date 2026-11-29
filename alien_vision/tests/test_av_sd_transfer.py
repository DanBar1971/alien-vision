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


    def test_video_frames(self):
        import struct
        nal=b"\x00\x00\x00\x01\x40\x01"
        native=io.BytesIO(b"\x00\x00\x01\xfc"+struct.pack("<BBBBII",3,12,100,100,0,len(nal))+nal)
        out=io.BytesIO()
        self.assertEqual(s.video_es(native,out),("hevc",12))
        self.assertEqual(out.read(),nal)
    def test_bad_frame(self):
        with self.assertRaises(ValueError):s.video_es(io.BytesIO(b"bad!"),io.BytesIO())
