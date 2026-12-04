"""Offline checks for the Supervisor first-install path (no running HA required)."""

from pathlib import Path
import importlib.util
import os
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import yaml


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "alien_vision"
STORE_URL = "https://github.com/DanBar1971/alien-vision#alien-vision-dev"
GUIDE = ROOT / "docs" / "installation" / "home-assistant.md"


class SupervisorInstallContract(unittest.TestCase):
    def setUp(self):
        self.repository = yaml.safe_load((ROOT / "repository.yaml").read_text())
        self.manifest = yaml.safe_load((APP / "config.yaml").read_text())
        self.guide = GUIDE.read_text()

    def test_native_store_install_link_round_trips_branch(self):
        self.assertIn("Experimental", self.repository["name"])
        self.assertIn(STORE_URL, self.guide)
        self.assertEqual(self.manifest["slug"], "alien_vision")
        match = re.search(
            r"https://my\.home-assistant\.io/redirect/supervisor_add_addon_repository/\?repository_url=[^\s)]+",
            self.guide,
        )
        self.assertIsNotNone(match)
        self.assertEqual(parse_qs(urlsplit(match.group()).query)["repository_url"], [STORE_URL])
        self.assertIn(
            "/blob/alien-vision-dev/docs/installation/home-assistant.md",
            (APP / "DOCS.md").read_text(),
        )

    def test_fresh_install_is_local_build_and_default_ports_are_closed(self):
        self.assertEqual(set(self.manifest["arch"]), {"aarch64", "amd64"})
        self.assertNotIn("image", self.manifest)
        self.assertRegex((APP / "Dockerfile").read_text(), r"(?m)^FROM ghcr\.io/blakeblackshear/frigate:0\.18\.3$")
        self.assertEqual(self.manifest["boot"], "manual")
        self.assertIs(self.manifest["ingress"], True)
        self.assertIs(self.manifest["panel_admin"], True)
        self.assertEqual(self.manifest["ingress_port"], 5000)
        self.assertTrue((APP / self.manifest["ingress_entry"].lstrip("/")).exists())
        self.assertIs(self.manifest["host_network"], False)
        self.assertEqual(
            self.manifest["ports"],
            {port: None for port in ("8555/tcp", "8555/udp", "8554/tcp", "8971/tcp", "5000/tcp")},
        )

    def test_original_recorder_configuration_is_never_mounted(self):
        paths = {item["type"]: item for item in self.manifest["map"]}
        self.assertNotIn("homeassistant_config", paths)
        self.assertEqual(paths["addon_config"]["path"], "/config")
        self.assertEqual(paths["media"]["path"], "/av_media")
        self.assertIs(self.manifest["options"]["frigate_compatibility"], False)

    def test_guide_example_is_disabled_by_default_and_uses_placeholder(self):
        block = re.search(r"```yaml\n(.*?)\n```", self.guide, flags=re.S)
        self.assertIsNotNone(block)
        example = yaml.safe_load(block.group(1))
        self.assertEqual(example["mqtt"], {"enabled": False})
        self.assertEqual(example["record"], {"enabled": False})
        camera = example["cameras"]["test_camera"]
        self.assertEqual(camera["detect"], {"enabled": False})
        self.assertEqual(urlsplit(camera["ffmpeg"]["inputs"][0]["path"]).hostname, "camera.example.invalid")

    def test_entrypoint_stops_before_touching_media_if_mount_is_missing(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            mountpoint = path / "mountpoint"
            mountpoint.write_text("#!/bin/sh\n[ \"$2\" = /config ] && exit 0\nexit 1\n")
            mountpoint.chmod(0o700)
            result = subprocess.run(
                ["bash", str(APP / "av-entrypoint.sh")],
                cwd=path,
                env={"PATH": str(path) + os.pathsep + os.defpath},
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing media mount", result.stdout)

    @unittest.skipUnless(importlib.util.find_spec("ruamel"), "Install ruamel.yaml for the first-boot replay")
    def test_actual_config_bootstrap_starts_empty_and_is_idempotent(self):
        spec = importlib.util.spec_from_file_location("av_import", APP / "av_import.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            config, data = root / "config", root / "data"
            config.mkdir()
            data.mkdir()
            mappings = {"/config": config, "/data/options.json": data / "options.json"}

            def resolve(path):
                return mappings.get(str(path), Path(path))

            with patch.object(module, "Path", side_effect=resolve):
                module.startup()
                config_file = config / "config.yml"
                initial = config_file.stat().st_mtime_ns
                module.startup()
                self.assertEqual(config_file.stat().st_mtime_ns, initial)
                self.assertFalse((config / "av_config_backups").exists())
                result = yaml.safe_load(config_file.read_text())
                self.assertEqual(result["cameras"], {})
                self.assertEqual(
                    result["mqtt"],
                    {"enabled": False, "topic_prefix": "alien_vision", "client_id": "alien_vision"},
                )
                self.assertEqual(result["database"], {"path": "/config/frigate.db"})


if __name__ == "__main__":
    unittest.main()
