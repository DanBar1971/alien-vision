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
    def test_recent_manual_probe_receipts_are_private_and_expire(self):
        import json
        with tempfile.TemporaryDirectory() as tmp, patch.object(registry, "PATH", Path(tmp) / "agents.json"):
            registry.write({"servers":[{**self.entry(),"token":"a"*64}]})
            with patch.object(registry.time,"monotonic",return_value=1000), patch.object(registry.http.client,"HTTPConnection") as factory:
                conn=factory.return_value
                response=conn.getresponse.return_value
                response.status=200
                response.read.return_value=b'{"schema":"nexo.agent.health.v1","ok":true,"dispatch_enabled":false,"capabilities":{"face":{"ready":false},"plate":{"ready":true}}}'
                registry.probe({"ip":"192.168.10.25","port":8098,"mode":"health"})
                health=registry.diagnostic_read()["_health_probe"]
                self.assertEqual((health["tested"],health["succeeded"]),(1,1))
                self.assertIs(health["dispatch_enabled"],False)
                self.assertIs(health["plate"],True)
                self.assertNotIn("192.168",json.dumps(health))
                self.assertNotIn("a"*64,json.dumps(health))
                response.read.return_value=b'{"schema":"nexo.agent.plate.v1","candidate":"AB1234"}'
                registry.probe({"ip":"192.168.10.25","port":8098,"mode":"ocr"})
                synthetic=registry.diagnostic_read()["_synthetic_ocr_probe"]
                self.assertTrue(synthetic["match"])
                self.assertNotIn("AB1234",json.dumps(synthetic))
                self.assertEqual(factory.call_count,2)
            with patch.object(registry.time,"monotonic",return_value=1301):
                self.assertEqual(registry.diagnostic_read()["_health_probe"]["tested"],0)
                self.assertEqual(registry.diagnostic_read()["_synthetic_ocr_probe"]["tested"],0)
            registry.write({"servers":[]})
            self.assertEqual(registry.diagnostic_read()["_health_probe"]["eligible"],0)

    def test_manual_photo(self):
        import base64
        data = b"\xff\xd8\xff" + b"synthetic"
        with tempfile.TemporaryDirectory() as tmp, patch.object(registry, "PATH", Path(tmp) / "agents.json"):
            registry.write({"servers": [{**self.entry(), "token": "a"*64}]})
            value = {"ip":"192.168.10.25","port":8098,"mode":"photo","image_b64":base64.b64encode(data).decode()}
            with patch.object(registry.http.client,"HTTPConnection") as factory:
                conn=factory.return_value
                response=conn.getresponse.return_value
                response.status=200
                response.read.return_value=b'{"schema":"nexo.agent.plate.v1","candidate":"AB1234"}'
                result=registry.probe(value)
                self.assertEqual(result["candidate"],"AB1234")
                self.assertFalse(result["verified"])
                self.assertNotIn("expected",result)
                conn.request.assert_called_once_with("POST","/api/v1/plate",body=data,headers={"Authorization":"Bearer "+"a"*64,"Accept":"application/json","Content-Type":"image/jpeg"})
            for bad in ("!!!",base64.b64encode(b"not jpeg").decode(),"A"*699056):
                with self.assertRaises(ValueError):
                    registry.probe({**value,"image_b64":bad})
    def test_synthetic_ocr(self):
        import subprocess, shutil
        if not shutil.which("tesseract"):
            self.skipTest("Tesseract not installed")
        p = subprocess.run(["tesseract","stdin","stdout","-l","eng","--psm","7","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"],input=registry.synthetic_plate(),capture_output=True,check=True)
        self.assertEqual(p.stdout.decode().strip(),"AB1234")
    def test_processing_mode(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(registry,"PATH",Path(tmp)/"agents.json"):
            self.assertEqual(registry.read()["processing_mode"],"B")
            self.assertEqual(registry.write({"servers":[self.entry()],"processing_mode":"A"})["processing_mode"],"A")
            self.assertEqual(registry.read()["processing_mode"],"A")
            with self.assertRaises(ValueError):registry.write({"servers":[],"processing_mode":"invalid"})
    def test_vehicle_no_detection(self):
        import base64
        with tempfile.TemporaryDirectory() as tmp, patch.object(registry,"PATH",Path(tmp)/"agents.json"):
            registry.write({"servers":[{**self.entry(),"token":"a"*64}]})
            with patch.object(registry.http.client,"HTTPConnection") as factory:
                conn=factory.return_value
                response=conn.getresponse.return_value
                response.status=200
                response.read.return_value=b'{"schema":"nexo.agent.vehicle.v1","found":false,"detect_ms":15}'
                d=registry.probe({"ip":"192.168.10.25","port":8098,"mode":"vehicle","image_b64":base64.b64encode(b"\xff\xd8\xfftest").decode()})
                self.assertTrue(d["ok"]);self.assertFalse(d["found"])
                self.assertEqual(conn.request.call_args.args[1],"/api/v1/vehicle")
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

    def test_candidate_format_consistency(self):
        for raw, fmt, expected in (("AB12CD","AB-12-CD",("AB12CD","AB-12-CD")),
                                    ("AB123CD",None,("AB123CD",None)),
                                    ("AB12\nCD",None,(None,None)),
                                    ("ABCDEFGHI",None,(None,None))):
            self.assertEqual(registry.plate_candidate(raw,fmt),expected)
        for raw,fmt in (("AB12CD","XY-12-CD"),("123456","12-34-56"),("AB123CD","AB-12-CD")):
            with self.assertRaises(ValueError):
                registry.plate_candidate(raw,fmt)

    def test_conflicting_agent_reply_is_not_success(self):
        import base64
        with tempfile.TemporaryDirectory() as tmp, patch.object(registry,"PATH",Path(tmp)/"agents.json"):
            registry.write({"servers":[{**self.entry(),"token":"a"*64}]})
            with patch.object(registry.http.client,"HTTPConnection") as factory:
                response=factory.return_value.getresponse.return_value
                response.status=200
                response.read.return_value=b'{"schema":"nexo.agent.plate.v1","candidate":"AB12CD","formatted":"XY-12-CD"}'
                d=registry.probe({"ip":"192.168.10.25","port":8098,"mode":"photo","image_b64":base64.b64encode(b"\xff\xd8\xfftest").decode()})
                self.assertFalse(d["ok"])
                self.assertNotIn("formatted",d)

if __name__ == "__main__":
    unittest.main()
