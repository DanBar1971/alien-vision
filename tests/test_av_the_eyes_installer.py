"""Offline release preparation regression; never execute the generated shell file."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
prep=load("prep","scripts/prepare-alien-vision-01118.py")
verify=load("verify","scripts/verify-alien-vision-linux-release.py")
PIN="a"*40

class InstallerPreparationTests(unittest.TestCase):
    def setUp(self):
        self.base=(ROOT/prep.BASE_PATH).read_bytes()

    def test_exact_predecessor_and_rollback_preserved(self):
        generated=prep.transform(self.base,PIN)
        subprocess.run(["bash","-n"],input=generated,check=True)
        s=generated.decode()
        self.assertIn("OLD=alien-vision-local:0.1.104\n",s)
        self.assertIn("NEW=alien-vision-local:0.1.118\n",s)
        self.assertIn("SOURCE="+PIN+"\n",s)
        self.assertIn('STAGE="$BASE/.av-update-0.1.118"',s)
        self.assertIn('AV-0.1.104-before-0.1.118-',s)
        self.assertIn('Rollback requested. Verify 0.1.104 health.',s)
        original=self.base.decode()
        for start,end in (("    rollback(){","    echo '===== BASELINE ACTIVE CAMERAS"),
                          ("    echo '===== CHECK PREVIOUSLY ACTIVE CAMERAS","    trap - EXIT INT TERM\n    mv")):
            before=original.split(start,1)[1].split(end,1)[0]
            after=s.split(start,1)[1].split(end,1)[0]
            self.assertEqual(after,before.replace("0.1.103","0.1.104"))
        self.assertNotIn("0.1.103",s)
        self.assertNotIn("01104",s)

    def test_reject_modified_template_or_mutable_pin(self):
        for template,pin in ((self.base+b"\n# modified",PIN),(self.base,"main"),(self.base,"a"*39)):
            with self.assertRaises(ValueError):
                prep.transform(template,pin)

    def test_source_freeze_required_before_generating(self):
        def fake_git(*args,root=ROOT):
            if args[0]=="rev-parse":return (PIN+"\n").encode()
            if args[0]=="show" and args[1].endswith("config.yaml"):
                return b'name: ALIEN VISION\nversion: "0.1.104"\n'
            if args[0]=="merge-base":return b""
            raise AssertionError(args)
        with patch.object(prep,"git",side_effect=fake_git):
            with self.assertRaisesRegex(ValueError,"not been frozen"):
                prep.candidate(PIN)

    def test_frozen_exact_tree_required(self):
        def fake_git(*args,root=ROOT):
            if args[0]=="rev-parse":return (PIN+"\n").encode()
            if args[0]=="show" and args[1].endswith("config.yaml"):
                return b'version: "0.1.118"\n'
            if args[0]=="status":return b" M alien_vision/config.yaml\n"
            if args[0] in ("merge-base","diff"):return b""
            raise AssertionError(args)
        with patch.object(prep,"git",side_effect=fake_git):
            with self.assertRaisesRegex(ValueError,"uncommitted"):
                prep.candidate(PIN)

    def test_direct_upgrade_signed_envelope_with_ephemeral_key(self):
        installer=prep.transform(self.base,PIN)
        manifest=dict(schema="alien-vision-linux-update-v1",version="0.1.118",from_version="0.1.104",
                      architecture="amd64",source_commit=PIN,installer=verify.INSTALLER,
                      installer_sha256=hashlib.sha256(installer).hexdigest())
        data=json.dumps(manifest).encode()
        with tempfile.TemporaryDirectory(prefix="av-release-fixture-") as work:
            p=Path(work)
            key=p/"key.pem"; pub=p/"pub.pem"
            subprocess.run(["openssl","genpkey","-algorithm","ED25519","-out",str(key)],check=True,capture_output=True)
            subprocess.run(["openssl","pkey","-in",str(key),"-pubout","-out",str(pub)],check=True,capture_output=True)
            (p/"manifest").write_bytes(data)
            subprocess.run(["openssl","pkeyutl","-sign","-inkey",str(key),"-rawin",
                            "-in",str(p/"manifest"),"-out",str(p/"sig")],check=True,capture_output=True)
            sig=(p/"sig").read_bytes()
            self.assertEqual(verify.verify_payload(data,sig,installer,pub,"0.1.104","0.1.118"),manifest)
            for previous,target in (("0.1.103","0.1.118"),("0.1.104","0.1.117"),("0.1.118","0.1.118")):
                with self.assertRaises(ValueError):
                    verify.verify_payload(data,sig,installer,pub,previous,target)
            with self.assertRaises(ValueError):
                verify.verify_payload(data,sig,installer+b"\n# changed",pub,"0.1.104","0.1.118")

if __name__=="__main__":
    unittest.main()
