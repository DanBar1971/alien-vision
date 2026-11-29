import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_seed_sounds as s

class SeedTests(unittest.TestCase):
    def test_hash(self):
        data=b"test"
        sha=hashlib.sha1(b"blob 4\0"+data).hexdigest()
        self.assertTrue(s.verified(data,4,sha))
        self.assertFalse(s.verified(data,5,sha))
    def test_install_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);bundle=root/"bundle";bundle.mkdir();dest=root/"dest";dest.mkdir()
            for name in (*s.ASSETS,"Campainha.wav"):(bundle/name).write_bytes(b"bundled")
            (dest/"Caes-a-ladrar.mp3").write_bytes(b"user")
            with patch.object(s,"BUNDLE",bundle),patch.object(s,"DEST",dest):s.install()
            self.assertEqual((dest/"Caes-a-ladrar.mp3").read_bytes(),b"user")
            self.assertEqual((dest/"Bater-a-porta.mp3").read_bytes(),b"bundled")
