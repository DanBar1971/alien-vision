"""Model downloads must verify offline and be bounded on network loss."""
import hashlib
import io
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import provision


class ProvisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sample.xml"
        self.spec = dict(size=3, sha384=hashlib.sha384(b"abc").hexdigest(),
                         url="https://fixture.invalid/model")

    def stream(self, contents, url=None):
        data = io.BytesIO(contents)
        data.geturl = lambda: url or self.spec["url"]
        return data

    @patch("provision.time.sleep")
    @patch("provision.urllib.request.urlopen")
    def test_temporary_outage(self, get, sleep):
        get.side_effect = [urllib.error.URLError(OSError(101, "offline")), self.stream(b"abc")]
        provision.download(self.path, self.spec)
        self.assertTrue(provision.verify(self.path, self.spec))
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once_with(2)

    @patch("provision.time.sleep")
    @patch("provision.urllib.request.urlopen")
    def test_outage_stops(self, get, sleep):
        get.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            provision.download(self.path, self.spec)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertFalse(list(self.path.parent.iterdir()))

    def test_integrity_errors_fail_immediately(self):
        for stream in (self.stream(b"bad"), self.stream(b"ab"), self.stream(b"abcd"),
                       self.stream(b"abc", "https://other.invalid/model")):
            with patch("provision.urllib.request.urlopen", return_value=stream) as get:
                with self.assertRaises(ValueError):
                    provision.download(self.path, self.spec)
                self.assertEqual(get.call_count, 1)
                self.assertFalse(list(self.path.parent.iterdir()))
