"""Offline regression: the Dell and CI must use the same isolated fixture.

This deliberately inspects the actual release installer, not a second mock.
Run in CI against the candidate commit before signing.
"""
from pathlib import Path
import re
import unittest
from ruamel.yaml import YAML

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/av-linux-smoke.yaml"

class InstallerFixtureTests(unittest.TestCase):
    def test_exact_isolated_fixture(self):
        data = YAML(typ="safe").load(FIXTURE.read_text())
        self.assertIs(data["mqtt"]["enabled"], False)
        self.assertEqual(set(data["cameras"]), {"av_neural_fixture"})
        camera = data["cameras"]["av_neural_fixture"]
        self.assertIs(camera["enabled"], False)
        self.assertIs(camera["detect"]["enabled"], False)
        self.assertIn("car", camera["objects"]["track"])
        self.assertEqual(camera["objects"]["filters"]["car"]["min_area"], 5000)
        self.assertEqual(camera["objects"]["filters"]["car"]["threshold"], .8)
        self.assertEqual(camera["ffmpeg"]["inputs"][0]["path"], "rtsp://127.0.0.1:8554/av_neural_fixture")
        self.assertEqual(data["go2rtc"]["streams"]["av_neural_fixture"], "rtsp://127.0.0.1:18554/synthetic")

    def test_both_entrypoints_copy_fixture(self):
        version = re.search(r'^version: "([0-9.]+)"$', (ROOT/"alien_vision/config.yaml").read_text(), re.M).group(1)
        installer = (ROOT / ("scripts/upgrade-alien-vision-" + version.replace(".","") + ".sh")).read_text()
        workflow = (ROOT / ".github/workflows/alien-vision-linux-release.yml").read_text()
        self.assertIn('cp "$STAGE/source/tests/fixtures/av-linux-smoke.yaml" "$testdir/config/config.yml"', installer)
        self.assertIn('cp tests/fixtures/av-linux-smoke.yaml "$work/config/config.yml"', workflow)
        self.assertNotIn("printf 'mqtt:", installer)
        self.assertNotIn("printf 'mqtt:", workflow)
        self.assertIn('--network none --restart no', installer)
        self.assertIn('--network none --restart no', workflow)
        self.assertIn('python3 - < "$STAGE/source/tests/smoke_av_linux_https.py"', installer)

if __name__ == "__main__":
    unittest.main()
