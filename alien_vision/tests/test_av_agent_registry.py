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

    def test_key_and_health(self):
        import json
        from unittest.mock import MagicMock
        key = "a"*64
        with tempfile.TemporaryDirectory() as tmp, patch.object(registry, "PATH", Path(tmp) / "agents.json"):
            s = registry.write({"servers": [{**self.entry(), "token": key}]})
            self.assertNotIn(key, json.dumps(s))
            self.assertTrue(s["servers"][0]["key_configured"])
            self.assertEqual(registry.PATH.stat().st_mode & 0o777, 0o600)
            registry.write({"servers": [self.entry()]})
            with patch.object(registry.http.client, "HTTPConnection") as factory:
                conn = factory.return_value
                response = conn.getresponse.return_value
                response.status = 200
                response.read.return_value = b'{"schema":"nexo.agent.health.v1","ok":true,"version":"0.5.11","capabilities":{"face":{"ready":false},"plate":{"ready":true}}}'
                result = registry.probe({"ip":"192.168.10.25","port":8098,"mode":"health"})
                self.assertTrue(result["plate"])
                self.assertFalse(result["face"])
                conn.request.assert_called_once_with("GET","/api/v1/health",headers={"Authorization":"Bearer "+key,"Accept":"application/json"})
                response.status = 403
                self.assertFalse(registry.probe({"ip":"192.168.10.25","port":8098,"mode":"health"})["ok"])
            with self.assertRaises(ValueError):
                registry.probe({"ip":"192.168.10.26","port":8098,"mode":"health"})
            self.assertTrue(registry.synthetic_plate().startswith(b"\x89PNG"))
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
