"""Offline tests for the Web App/host request protocol, no host mutations."""
import importlib.util
import json
from pathlib import Path
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
bridge=load("bridge","alien_vision/av_update.py")
host=load("host","scripts/alien-update-controller.py")

class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        bridge.STATUS=self.root/"status.json"
        bridge.INBOX=self.root/"requests"
        bridge.INBOX.mkdir()
        self.status={"updated_at":int(time.time()),"nonce":"a"*32,"state":"verified","candidate":"0.1.69","web_install_enabled":True}
        self.save()
    def save(self):
        bridge.STATUS.write_text(json.dumps(self.status))
    def request(self,action="check",target="",nonce="a"*32):
        return {"action":action,"target":target,"nonce":nonce}
    def test_check_and_no_overwrite(self):
        self.assertTrue(bridge.enqueue(self.request())["accepted"])
        with self.assertRaises(RuntimeError):
            bridge.enqueue(self.request())
        self.assertEqual(json.loads((bridge.INBOX/"request.json").read_text()),self.request())
    def test_queue_diagnostics_are_read_only(self):
        import os
        self.assertFalse(bridge.read_status()["pending"])
        self.assertIsNone(bridge.read_status()["pending_age_s"])
        bridge.enqueue(self.request())
        queued=bridge.INBOX/"request.json"
        original=queued.read_bytes()
        stamp=time.time()-240
        os.utime(queued,(stamp,stamp))
        status=bridge.read_status()
        self.assertTrue(status["pending"])
        self.assertGreaterEqual(status["pending_age_s"],239)
        self.assertLess(status["host_age_s"],10)
        self.assertEqual(queued.read_bytes(),original)
        with self.assertRaises(RuntimeError):
            bridge.enqueue(self.request())

    def test_broken_symlink_is_still_pending_and_never_followed(self):
        queued=bridge.INBOX/"request.json"
        queued.symlink_to(self.root/"missing")
        status=bridge.read_status()
        self.assertTrue(status["pending"])
        self.assertIsNone(status["pending_age_s"])
        with self.assertRaises(RuntimeError):
            bridge.enqueue(self.request())
        self.assertTrue(queued.is_symlink())

    def test_no_arbitrary_actions_or_paths(self):
        for body in [self.request("reboot"),self.request("shell"),self.request("prepare","../../bin/sh"),{**self.request(),"command":"sudo reboot"}]:
            with self.subTest(body=body),self.assertRaises(ValueError):
                bridge.enqueue(body)
    def test_stale_status(self):
        self.status["updated_at"]-=3600;self.save()
        with self.assertRaises(RuntimeError):bridge.enqueue(self.request())
    def test_wrong_nonce(self):
        with self.assertRaises(RuntimeError):bridge.enqueue(self.request(nonce="wrong"))
    def test_apply_requires_preparation(self):
        with self.assertRaises(RuntimeError):bridge.enqueue(self.request("apply","0.1.69"))
        self.status["state"]="prepared";self.save()
        self.assertTrue(bridge.enqueue(self.request("apply","0.1.69"))["accepted"])
    def test_host_policy_denies(self):
        self.status["web_install_enabled"]=False;self.save()
        with self.assertRaises(RuntimeError):bridge.enqueue(self.request("prepare","0.1.69"))
    def test_host_revalidates(self):
        now=int(time.time())
        self.assertEqual(host.validate_request(self.request("prepare","0.1.69"),self.status,now)["action"],"prepare")
        for request in [self.request("reboot"),self.request("apply","0.1.69"),self.request("prepare","0.1.70"),self.request(nonce="wrong")]:
            with self.subTest(request=request),self.assertRaises(ValueError):
                host.validate_request(request,self.status,now)
    def test_failure_status_is_fixed_and_rollback_not_claimed(self):
        for phase in ("host_inspection","request_validation","release_check","prepare_verification",
                      "apply_verification","prepare_installer","apply_installer","apply_confirmation"):
            d=host.failure_status(phase)
            self.assertEqual(d["state"],"failed")
            self.assertEqual(d["failure_code"],phase)
            self.assertEqual(d["rollback_status"],"unconfirmed" if phase in ("apply_installer","apply_confirmation") else None)
        d=host.failure_status("secret /private/log token")
        self.assertEqual(d["failure_code"],"unknown")
        self.assertNotIn("secret",json.dumps(d))
        host.clear_failure(d)
        self.assertNotIn("failure_code",d)
        self.assertNotIn("rollback_status",d)

    def test_missing_status(self):
        bridge.STATUS.unlink()
        self.assertFalse(bridge.read_status()["available"])
        with self.assertRaises(RuntimeError):bridge.enqueue(self.request())
    def test_symlink_status_refused(self):
        target=self.root/"other.json";bridge.STATUS.rename(target);bridge.STATUS.symlink_to(target)
        self.assertFalse(bridge.read_status()["available"])
    def test_host_refuses_nonregular_inbox(self):
        host.REQUESTS=bridge.INBOX
        target=self.root/"target";target.write_text("unchanged")
        (bridge.INBOX/"request.json").symlink_to(target)
        with self.assertRaises(OSError):host.take_request()
        self.assertEqual(target.read_text(),"unchanged")
        self.assertFalse((bridge.INBOX/"request.json").is_symlink())

if __name__=="__main__":
    unittest.main()
