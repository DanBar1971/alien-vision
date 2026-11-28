import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import av_performance as av


class PerformanceTests(unittest.TestCase):
    def test_mount_allowlist(self):
        rows = [
            r"41 20 0:44 / /av_media/Home\040NAS rw - cifs //nas/media rw",
            "42 20 0:45 / /av_media/local rw - ext4 /dev/sda rw",
            "43 20 0:46 / /av_media/alien_vision/nas rw - nfs nas:/x rw",
            "44 20 0:47 / /outside/nas rw - nfs nas:/x rw",
            "45 20 0:48 / /av_media rw - cifs //nas/media rw",
        ]
        self.assertEqual(list(av.mounts(rows)), ["Home NAS"])
        self.assertEqual(av.mounts(rows)["Home NAS"][0], Path("/av_media/Home NAS"))

    def test_health_allowlist(self):
        with patch.object(av, "current_mounts", return_value={}):
            health = av.health({"cameras": {"cam": {"camera_fps": 5, "url": "secret"}},
                                "detectors": {"coral": {"inference_speed": 10}},
                                "service": {"last_updated": 123}})
        self.assertEqual(health["schema"], "nexo.alien_vision.health.v1")
        self.assertEqual(health["camera_count"], 1)
        self.assertEqual(health["detectors"]["coral"]["inference_speed"], 10)
        self.assertNotIn("secret", json.dumps(health))

    def test_archive_dry_run_copy_conflict_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            source, nas = base / "source", base / "nas"
            source.mkdir(); nas.mkdir()
            src = source / "01.mp4"
            src.write_bytes(b"video" * 1024)
            os.utime(src, (time.time() - 300, time.time() - 300))
            fresh = source / "02.mp4"
            fresh.write_bytes(b"fresh")
            (source / "03.mp4").symlink_to(src)
            with patch.object(av, "SOURCE", source), patch.object(av, "validate_mount", return_value=(nas, "1", "0:1", "cifs")), patch.object(av, "RESERVE", 0):
                av.archive_worker("nas", True)
                self.assertEqual(av.job_status()["planned"], 1)
                self.assertEqual(list(nas.iterdir()), [])
                av.archive_worker("nas", False)
                dst = nas / "ALIEN_VISION" / "recordings" / "01.mp4"
                self.assertEqual(av.job_status()["state"], "complete")
                self.assertEqual(av.job_status()["copied"], 1)
                self.assertEqual(dst.read_bytes(), src.read_bytes())
                self.assertTrue(src.exists())
                av.archive_worker("nas", False)
                self.assertEqual(av.job_status()["skipped"], 1)
                dst.write_bytes(b"conflict")
                av.archive_worker("nas", False)
                self.assertEqual(av.job_status()["conflicts"], 1)
                self.assertEqual(dst.read_bytes(), b"conflict")
                self.assertFalse(any(nas.rglob("*.part")))

    def test_reject_same_disk_and_missing_mount(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(av, "SOURCE", root), patch.object(av, "current_mounts", return_value={"nas": (root, "1", "0:1", "cifs")}):
                with self.assertRaises(RuntimeError):
                    av.validate_mount("nas")
                with self.assertRaises(RuntimeError):
                    av.validate_mount("missing")

    def test_reject_symlink_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "link").symlink_to(root)
            fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            try:
                with self.assertRaises(OSError):
                    av.archive_directory(fd, Path("link"), True)
            finally:
                os.close(fd)

    def test_mount_loss_during_copy_does_not_publish(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = root / "source.mp4"
            src.write_bytes(b"data")
            fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
            calls = 0
            def check():
                nonlocal calls
                calls += 1
                if calls > 1:
                    raise RuntimeError("mount gone")
            try:
                with self.assertRaises(RuntimeError):
                    av.copy_verified(src, src.stat(), fd, "destination.mp4", check)
                self.assertFalse((root / "destination.mp4").exists())
                self.assertFalse(any(root.glob("*.part")))
                self.assertTrue(src.exists())
            finally:
                os.close(fd)


if __name__ == "__main__":
    unittest.main()
