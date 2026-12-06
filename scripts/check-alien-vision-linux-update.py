#!/usr/bin/env python3
"""Read-only stable release discovery. No installation or privileged operations."""
import argparse
import json
import re
import sys
import urllib.request

API = "https://api.github.com/repos/DanBar1971/alien-vision/releases"
TAG = re.compile(r"av-linux-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\Z")
VERSION = re.compile(r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\Z")
ASSETS = {"alien-vision-linux-manifest.json", "alien-vision-linux-manifest.sig", "alien-vision-linux-upgrade.sh"}

def select_release(releases, installed):
    match = VERSION.fullmatch(installed)
    if not match:
        raise ValueError("Invalid installed version")
    current = tuple(map(int, match.groups()))
    candidates = []
    for release in releases:
        if not isinstance(release, dict) or release.get("draft") is not False or release.get("prerelease") is not False:
            continue
        tag = release.get("tag_name", "")
        if not isinstance(tag, str):
            continue
        match = TAG.fullmatch(tag)
        if not match:
            continue
        version = tuple(map(int, match.groups()))
        if version <= current:
            continue
        assets = release.get("assets", [])
        if not isinstance(assets, list):
            continue
        names = {a.get("name") for a in assets if isinstance(a, dict) and isinstance(a.get("name"), str)}
        if ASSETS <= names:
            candidates.append((version, tag))
    if not candidates:
        return {"installed": installed, "status": "no_candidate_in_checked_releases", "install_allowed": False}
    # Updates are version-specific: offer the nearest newer release first.
    # The host still verifies its signed from_version before prepare/apply.
    version, tag = min(candidates)
    return {"installed": installed, "status": "candidate_unverified", "version": ".".join(map(str, version)),
            "tag": tag, "release_url": "https://github.com/DanBar1971/alien-vision/releases/tag/" + tag,
            "install_allowed": False}

def fetch_releases():
    request = urllib.request.Request(API + "?per_page=100",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "ALIEN-VISION-Linux-Update-Check"})
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = response.read(4 * 1024 * 1024 + 1)
    if len(payload) > 4 * 1024 * 1024:
        raise ValueError("Release metadata too large")
    result = json.loads(payload)
    if not isinstance(result, list):
        raise ValueError("Unexpected release metadata")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", required=True, help="Installed version, e.g. 0.1.65")
    args = parser.parse_args()
    try:
        result = select_release(fetch_releases(), args.installed)
    except (OSError, ValueError, TypeError) as error:
        print(json.dumps({"status": "check_failed", "reason": type(error).__name__, "install_allowed": False}))
        return 1
    print(json.dumps(result, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
