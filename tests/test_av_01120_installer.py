"""Offline candidate installer regression. Never invoke the full installer or real services."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "scripts/upgrade-alien-vision-01119.sh"
NEW = ROOT / "scripts/upgrade-alien-vision-01120.sh"
OLD_VERSION, NEW_VERSION = "0.1.119", "0.1.120"
IMAGE_ID = "sha256:" + "a" * 64

def installer():
    return NEW.read_text()

class CandidateInstallerTests(unittest.TestCase):
    def test_exact_template_and_version_transition(self):
        old = OLD.read_text()
        new = installer()
        pin, = re.findall(r"^SOURCE=([0-9a-f]{40})$", new, re.M)
        self.assertNotEqual(pin, re.search(r"^SOURCE=([0-9a-f]{40})$", old, re.M)[1])
        version_map = {"0.1.118": OLD_VERSION, "0.1.119": NEW_VERSION, "01119": "01120"}
        expected = re.sub(r"0\.1\.118|0\.1\.119|01119", lambda m: version_map[m[0]], old)
        expected = re.sub(r"^SOURCE=[0-9a-f]{40}$", "SOURCE=" + pin, expected, flags=re.M)
        original_tail = (
            '        systemctl start "$SERVICE" || true\n'
            '        echo "Rollback requested. Verify 0.1.119 health. Backup: $backup" >&2\n'
            '        exit "$rc"\n'
        )
        self.assertEqual(expected.count(original_tail), 1)
        prefix, suffix = expected.split(original_tail)
        self.assertTrue(new.startswith(prefix))
        self.assertTrue(new.endswith(suffix))
        self.assertNotIn("0.1.118", new)
        self.assertNotIn("01119", new)
        self.assertIn('OLD=alien-vision-local:0.1.119\nNEW=alien-vision-local:0.1.120\n', new)
        subprocess.run(["bash", "-n"], input=new, text=True, check=True)

    def simulate(self, scenario, started=True):
        # Extract only the real rollback function. All external service/container
        # operations are stubbed; filesystem operations target a temporary directory.
        body = installer().split("    rollback(){\n", 1)[1].split(
            "\n    }\n    echo '===== BASELINE ACTIVE CAMERAS", 1)[0]
        with tempfile.TemporaryDirectory(prefix="av-rollback-fixture-") as work:
            p = Path(work)
            root, backup = p / "nvr", p / "backup"
            for d in (root, backup):
                (d / "source").mkdir(parents=True)
                (d / "config").mkdir()
            (root / "compose.yaml").write_text("candidate")
            (root / "compose.override.yaml").write_text("candidate override")
            (backup / "compose.yaml").write_text("old")
            (backup / "compose.override.yaml").write_text("old override")
            (root / "source/version").write_text("candidate")
            (backup / "source/version").write_text("old")
            (root / "config/database").write_text("candidate data" if started else "old data")
            (backup / "config/database").write_text("old data")
            (backup / "image-id").write_text(IMAGE_ID + "\n")
            (root / "media").mkdir()
            (root / "media/event").write_text("retained")
            # No real systemctl/docker commands may be run from this fixture.
            harness = r'''
set -Eeuo pipefail
ROOT=$1
backup=$2
scenario=$3
started=$4
expected_image=$5
SERVICE=fixture.service
OLD=alien-vision-local:0.1.119
switched=1
systemctl() {
    printf 'systemctl %s\n' "$*" >> "$backup/calls"
    case "$1" in
      stop) [[ "$scenario" != stop_fails ]];;
      start) [[ "$scenario" != start_fails ]];;
      is-active) [[ "$scenario" != inactive ]];;
      *) return 99;;
    esac
}
docker() {
    printf 'docker %s\n' "$*" >> "$backup/calls"
    case "$1" in
      ps) if [[ "$scenario" == still_running ]]; then echo candidate; fi;;
      image)
        [[ "$2" == inspect ]] || return 99
        if [[ "$scenario" == image_changed ]]; then echo wrong; else echo "$expected_image"; fi;;
      inspect)
        if [[ "$scenario" == wrong_running_image ]]; then echo wrong; else echo "$expected_image"; fi;;
      *) return 99;;
    esac
}
running_id() { if [[ "$scenario" != missing_container ]]; then echo fixture-id; fi; }
wait_health() { [[ "$scenario" != unhealthy ]]; }
sleep() { :; }
'''
            script = harness + "\nrollback(){\n" + body + "\n}\ntrap rollback EXIT\nexit 23\n"
            result = subprocess.run(
                ["bash", "--noprofile", "--norc", "-s", "--", str(root), str(backup),
                 scenario, str(int(started)), IMAGE_ID],
                input=script, text=True, capture_output=True, timeout=15,
            )
            self.assertEqual(result.returncode, 23, result.stderr)
            calls = (backup / "calls").read_text()
            self.assertEqual((root / "media/event").read_text(), "retained")
            if scenario in ("stop_fails", "still_running"):
                self.assertEqual((root / "compose.yaml").read_text(), "candidate")
                self.assertEqual((root / "source/version").read_text(), "candidate")
                self.assertNotIn("systemctl start", calls)
            else:
                self.assertEqual((root / "compose.yaml").read_text(), "old")
                self.assertEqual((root / "compose.override.yaml").read_text(), "old override")
                self.assertEqual((root / "source/version").read_text(), "old")
                self.assertEqual((root / "config/database").read_text(), "old data")
                self.assertEqual((backup / "source.failed/version").read_text(), "candidate")
                self.assertEqual((backup / "config.failed").exists(), started)
                if scenario == "image_changed":
                    self.assertNotIn("systemctl start", calls)
                else:
                    self.assertIn("systemctl start", calls)
            if scenario == "ok":
                self.assertIn("PASS: rollback restored healthy 0.1.119 image", result.stderr)
            else:
                self.assertNotIn("PASS: rollback restored healthy", result.stderr)

    def test_recover_before_and_after_candidate_start(self):
        self.simulate("ok", started=False)
        self.simulate("ok", started=True)

    def test_failed_rollback_never_reports_success(self):
        for scenario in ("stop_fails", "still_running", "image_changed",
                         "start_fails", "missing_container", "wrong_running_image",
                         "unhealthy", "inactive"):
            with self.subTest(scenario=scenario):
                self.simulate(scenario)

    def test_signed_candidate_manifest_with_ephemeral_key(self):
        spec = importlib.util.spec_from_file_location(
            "verify", ROOT / "scripts/verify-alien-vision-linux-release.py")
        verify = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verify)
        script = NEW.read_bytes()
        source, = re.findall(r"^SOURCE=([0-9a-f]{40})$", script.decode(), re.M)
        manifest = dict(schema="alien-vision-linux-update-v1", version=NEW_VERSION,
                        from_version=OLD_VERSION, architecture="amd64", source_commit=source,
                        installer=verify.INSTALLER, installer_sha256=hashlib.sha256(script).hexdigest())
        data = json.dumps(manifest).encode()
        with tempfile.TemporaryDirectory(prefix="av-candidate-signature-") as work:
            p = Path(work)
            key, pub = p / "key.pem", p / "pub.pem"
            subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(key)], check=True)
            subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout", "-out", str(pub)], check=True)
            (p / "manifest").write_bytes(data)
            subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", str(key), "-rawin",
                            "-in", str(p / "manifest"), "-out", str(p / "sig")], check=True)
            sig = (p / "sig").read_bytes()
            self.assertEqual(verify.verify_payload(data, sig, script, pub, OLD_VERSION, NEW_VERSION), manifest)
            with self.assertRaises(ValueError):
                verify.verify_payload(data, sig, script + b"\n# modified", pub, OLD_VERSION, NEW_VERSION)
            with self.assertRaises(ValueError):
                verify.verify_payload(data, sig, script, pub, "0.1.118", NEW_VERSION)

if __name__ == "__main__":
    unittest.main()
