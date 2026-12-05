#!/usr/bin/env python3
"""Offline regression tests. Never use a production signing key."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("verify",ROOT/"scripts/verify-alien-vision-linux-release.py")
verify=importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)

class ReleaseVerificationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.key=self.root/"private.pem"
        self.pub=self.root/"public.pem"
        subprocess.run(["openssl","genpkey","-algorithm","ED25519","-out",str(self.key)],check=True,capture_output=True)
        subprocess.run(["openssl","pkey","-in",str(self.key),"-pubout","-out",str(self.pub)],check=True,capture_output=True)
        self.installer=b"#!/bin/bash\nexit 0\n"
        self.manifest=dict(schema="alien-vision-linux-update-v1", version="0.1.69",from_version="0.1.68",
                           architecture="amd64", source_commit="a"*40,installer=verify.INSTALLER,
                           installer_sha256=hashlib.sha256(self.installer).hexdigest())
    def signed(self, data=None):
        data=json.dumps(self.manifest).encode() if data is None else data
        (self.root/"manifest").write_bytes(data)
        subprocess.run(["openssl","pkeyutl","-sign","-inkey",str(self.key),"-rawin",
                        "-in",str(self.root/"manifest"),"-out",str(self.root/"sig")],check=True,capture_output=True)
        return data,(self.root/"sig").read_bytes()
    def test_valid(self):
        data,sig=self.signed()
        self.assertEqual(verify.verify_payload(data,sig,self.installer,self.pub,"0.1.68","0.1.69"),self.manifest)
    def test_tampered_manifest(self):
        data,sig=self.signed()
        with self.assertRaises(ValueError):
            verify.verify_payload(data+b" ",sig,self.installer,self.pub,"0.1.68","0.1.69")
    def test_tampered_installer(self):
        data,sig=self.signed()
        with self.assertRaises(ValueError):
            verify.verify_payload(data,sig,self.installer+b"\n# changed",self.pub,"0.1.68","0.1.69")
    def test_wrong_key(self):
        data,sig=self.signed()
        wrong=self.root/"wrong.pem"
        subprocess.run(["openssl","genpkey","-algorithm","ED25519","-out",str(wrong)],check=True,capture_output=True)
        subprocess.run(["openssl","pkey","-in",str(wrong),"-pubout","-out",str(self.root/"wrong-public.pem")],check=True,capture_output=True)
        with self.assertRaises(ValueError):
            verify.verify_payload(data,sig,self.installer,self.root/"wrong-public.pem","0.1.68","0.1.69")
    def test_wrong_predecessor_target_or_downgrade(self):
        data,sig=self.signed()
        for installed,target in [("0.1.67","0.1.69"),("0.1.68","0.1.70"),("0.1.70","0.1.69")]:
            with self.subTest(installed=installed,target=target),self.assertRaises(ValueError):
                verify.verify_payload(data,sig,self.installer,self.pub,installed,target)
    def test_path_and_architecture(self):
        for field,value in [("installer","../../bin/sh"),("architecture","arm64"),("source_commit","main")]:
            original=self.manifest[field]
            self.manifest[field]=value
            data,sig=self.signed()
            with self.subTest(field=field),self.assertRaises(ValueError):
                verify.verify_payload(data,sig,self.installer,self.pub,"0.1.68","0.1.69")
            self.manifest[field]=original
    def test_duplicate_keys(self):
        data,sig=self.signed(json.dumps(self.manifest).encode()[:-1]+b',"version":"0.1.69"}')
        with self.assertRaises(ValueError):
            verify.verify_payload(data,sig,self.installer,self.pub,"0.1.68","0.1.69")
    def test_untrusted_key_path(self):
        with self.assertRaises(ValueError):
            verify.check_key(self.pub)

if __name__=="__main__":
    unittest.main()
