import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("av_agent_registry", Path(__file__).resolve().parents[1] / "av_agent_registry.py")
registry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registry)

class RegistryTests(unittest.TestCase):
    def entry(self):
        return {"name": "Acer", "ip": "192.168.10.25", "port": 8098, "capabilities": ["face", "plate"]}

    def test_persistence_and_no_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(registry, "PATH", Path(tmp) / "agents.json"):
            self.assertEqual(registry.read()["servers"], [])
            first = registry.write({"servers": [self.entry()]})
            self.assertEqual(first, registry.read())
            self.assertFalse(first["dispatch_enabled"])
            self.assertEqual(registry.write({"servers": []})["servers"], [])

    def test_reject_public_and_loopback(self):
        for ip in ("127.0.0.1", "8.8.8.8", "169.254.169.254", "192.168.1.1/path", "::1"):
            with self.subTest(ip=ip), self.assertRaises(ValueError):
                registry.validate({"servers": [{**self.entry(), "ip": ip}]})

    def test_reject_duplicate_and_unexpected_fields(self):
        with self.assertRaises(ValueError):
            registry.validate({"servers": [self.entry(), self.entry()]})
        with self.assertRaises(ValueError):
            registry.validate({"servers": [{**self.entry(), "token": "never stored"}]})
        with self.assertRaises(ValueError):
            registry.validate({"servers": [{**self.entry(), "capabilities": ["unknown"]}]})
        with self.assertRaises(ValueError):
            registry.validate({"servers": [{**self.entry(), "port": True}]})

if __name__ == "__main__":
    unittest.main()
