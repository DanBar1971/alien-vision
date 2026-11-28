import copy
import pathlib
import tempfile
import unittest
import sys
from ruamel.yaml import YAML
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from av_import import isolate_yaml, atomic_write, backup_current

EXAMPLE = """mqtt:
  host: example.invalid
  user: test
  password: fake-secret
detectors:
  coral:
    type: edgetpu
    device: usb
go2rtc:
  streams:
    test: rtsp://example.invalid/main
cameras:
  test:
    ffmpeg:
      inputs:
        - path: rtsp://127.0.0.1:8554/test
          roles: [detect]
    zones:
      entry:
        coordinates: 0,0,1,0,1,1
database:
  path: /media/frigate/frigate.db
"""

class TestImport(unittest.TestCase):
    def test_isolation(self):
        text, count = isolate_yaml(EXAMPLE)
        y = YAML(typ="safe")
        expected = copy.deepcopy(y.load(EXAMPLE))
        expected["database"]["path"] = "/config/frigate.db"
        expected["mqtt"]["topic_prefix"] = "alien_vision"
        expected["mqtt"]["client_id"] = "alien_vision"
        self.assertEqual(y.load(text), expected)
        self.assertEqual(count, 1)

    def test_compatibility(self):
        y = YAML(typ="safe")
        isolated, _ = isolate_yaml(EXAMPLE, compatibility=False)
        compatible, count = isolate_yaml(isolated, compatibility=True)
        expected = y.load(isolated)
        expected["mqtt"]["topic_prefix"] = "frigate"
        expected["mqtt"]["client_id"] = "frigate"
        self.assertEqual(y.load(compatible), expected)
        self.assertEqual(count, 1)
        restored, _ = isolate_yaml(compatible, compatibility=False)
        self.assertEqual(y.load(restored), y.load(isolated))

    def test_invalid(self):
        for s in ("", "[]", "cameras: {}", "cameras: []",
                  "cameras: {test: {}}\nmqtt: false",
                  "cameras: {test: {}}\ncameras: {other: {}}"):
            with self.subTest(s=s), self.assertRaises(Exception):
                isolate_yaml(s)

    def test_backup(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "config.yml"
            atomic_write(f, "old")
            backup_current(f)
            atomic_write(f, "new")
            self.assertEqual(f.read_text(), "new")
            self.assertEqual(next((f.parent / "av_config_backups").glob("*.yml")).read_text(), "old")
            self.assertEqual(f.stat().st_mode & 0o777, 0o600)

if __name__ == "__main__":
    unittest.main()
