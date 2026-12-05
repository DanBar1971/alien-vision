#!/usr/bin/env python3
"""Verify a stable ALIEN VISION Linux release before privileged installation.

This module never executes an installer. Trust is established using a locally
provisioned, root-owned Ed25519 public key, not a key downloaded with the release.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import urllib.request

REPO = "https://github.com/DanBar1971/alien-vision/releases/download/"
MANIFEST = "alien-vision-linux-manifest.json"
SIGNATURE = "alien-vision-linux-manifest.sig"
INSTALLER = "alien-vision-linux-upgrade.sh"
KEY = Path("/etc/alien-vision/update-public.pem")
VERSION = re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
FIELDS = {"schema", "version", "from_version", "architecture", "source_commit", "installer", "installer_sha256"}

def version_tuple(s):
    if not isinstance(s, str) or not VERSION.fullmatch(s):
        raise ValueError("Invalid version")
    return tuple(map(int, s.split(".")))

def strict_json(data):
    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("Duplicate JSON key")
            result[k] = v
        return result
    return json.loads(data, object_pairs_hook=pairs)

def parse_manifest(data, installed, target):
    m = strict_json(data)
    if not isinstance(m, dict) or set(m) != FIELDS:
        raise ValueError("Invalid manifest fields")
    if m["schema"] != "alien-vision-linux-update-v1":
        raise ValueError("Unknown schema")
    if version_tuple(m["version"]) <= version_tuple(installed):
        raise ValueError("Downgrade or reinstall denied")
    if m["version"] != target or m["from_version"] != installed:
        raise ValueError("Release does not match installed version and selected target")
    if m["architecture"] != "amd64" or m["installer"] != INSTALLER:
        raise ValueError("Unsupported architecture or installer")
    if not isinstance(m["source_commit"], str) or not COMMIT.fullmatch(m["source_commit"]):
        raise ValueError("Invalid source commit")
    if not isinstance(m["installer_sha256"], str) or not SHA256.fullmatch(m["installer_sha256"]):
        raise ValueError("Invalid installer hash")
    return m

def check_key(path):
    # Reject symlinks, non-root ownership and writable trust directories.
    for p in (path, *path.parents):
        s = p.lstat()
        if stat.S_ISLNK(s.st_mode) or s.st_uid != 0 or s.st_mode & 0o022:
            raise ValueError("Unsafe update key or parent permissions")
        if p == path:
            if not stat.S_ISREG(s.st_mode):
                raise ValueError("Trust anchor is not a regular file")
        elif not stat.S_ISDIR(s.st_mode):
            raise ValueError("Trust anchor parent is not a directory")
    return path

def verify_signature(data, signature, key):
    if len(signature) != 64:
        raise ValueError("Invalid Ed25519 signature length")
    with tempfile.TemporaryDirectory(prefix="av-signature-") as directory:
        root = Path(directory)
        (root / "manifest").write_bytes(data)
        (root / "signature").write_bytes(signature)
        p = subprocess.run(["/usr/bin/openssl", "pkeyutl", "-verify", "-pubin",
                            "-inkey", str(key), "-rawin", "-in", str(root / "manifest"),
                            "-sigfile", str(root / "signature")],
                           capture_output=True, timeout=10)
        if p.returncode:
            raise ValueError("Manifest signature verification failed")

def verify_payload(data, signature, installer, key, installed, target):
    verify_signature(data, signature, key)
    m = parse_manifest(data, installed, target)
    if hashlib.sha256(installer).hexdigest() != m["installer_sha256"]:
        raise ValueError("Installer SHA-256 mismatch")
    return m

class HTTPSOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        from urllib.parse import urlparse
        u = urlparse(newurl)
        if u.scheme != "https" or u.hostname not in (
            "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"
        ):
            raise ValueError("Unexpected release redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def download(tag, filename, limit):
    if not tag.startswith("av-linux-v"):
        raise ValueError("Invalid tag")
    version_tuple(tag.removeprefix("av-linux-v"))
    if filename not in (MANIFEST, SIGNATURE, INSTALLER):
        raise ValueError("Unexpected asset")
    req = urllib.request.Request(REPO + tag + "/" + filename,
                                 headers={"User-Agent": "ALIEN-VISION-Update-Verifier"})
    with urllib.request.build_opener(HTTPSOnly()).open(req, timeout=20) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Release asset too large")
    return data

def verify_release(installed, target, key):
    tag = "av-linux-v" + target
    data = download(tag, MANIFEST, 16384)
    signature = download(tag, SIGNATURE, 64)
    verify_signature(data, signature, key)
    m = parse_manifest(data, installed, target)
    installer = download(tag, INSTALLER, 262144)
    if hashlib.sha256(installer).hexdigest() != m["installer_sha256"]:
        raise ValueError("Installer SHA-256 mismatch")
    return m, installer

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    try:
        version_tuple(args.installed)
        version_tuple(args.target)
        m, _ = verify_release(args.installed, args.target, check_key(KEY))
        print(json.dumps({"status": "verified", "manifest": m,
                          "executed": False, "install_allowed": False}, indent=2))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as e:
        print(json.dumps({"status": "verification_failed", "reason": type(e).__name__,
                          "executed": False, "install_allowed": False}))
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
