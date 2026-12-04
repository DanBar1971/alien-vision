import json
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_migration as m

class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.pw="synthetic test passphrase"
        self.files={"config.yml":b"cameras:\n  sample: {}\n", "av_ptz.json":b"{}", "portable-options.json":b'{"nas_schedule_enabled":true}'}
    def test_roundtrip(self):
        blob=m.pack(self.files,self.pw)
        self.assertNotIn(b"sample",blob)
        self.assertEqual(m.unpack(blob,self.pw),self.files)
        self.assertEqual(m.inspect(self.files)["cameras"],1)
    def test_wrong_password_and_tamper(self):
        blob=m.pack(self.files,self.pw)
        with self.assertRaises(Exception):m.unpack(blob,"incorrect password")
        with self.assertRaises(Exception):m.unpack(blob[:100],self.pw)
    def test_refuse_unexpected_paths(self):
        with self.assertRaises(ValueError):m.pack({**self.files,"../secret":b"bad"},self.pw)
    def test_stage_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"new"
            m.prepare(self.files,out)
            self.assertEqual((out/"config/config.yml").read_bytes(),self.files["config.yml"])
            self.assertTrue((out/"portable-options.json").exists())
            with self.assertRaises(FileExistsError):m.prepare(self.files,out)
    def test_collect_excludes_tokens_and_db(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            (root/"config.yml").write_bytes(self.files["config.yml"])
            (root/"frigate.db").write_bytes(b"private")
            (root/"options.json").write_text(json.dumps({"nas_mount":"example","token":"private"}))
            files=m.collect(root,root/"options.json")
            self.assertEqual(set(files),{"config.yml","portable-options.json"})
            self.assertNotIn(b"private",files["portable-options.json"])
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            (root/"secret").write_text("secret")
            (root/"config.yml").symlink_to(root/"secret")
            with self.assertRaises(OSError):m.collect(root,root/"absent")

if __name__=="__main__":unittest.main()
