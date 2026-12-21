#!/usr/bin/env python3
"""Prepare the 0.1.104 -> 0.1.118 installer, offline, after source freeze.

This utility only writes a candidate shell file. It does not execute it, change
the application version, sign, publish, merge, or contact the Dell.
"""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
BASE_COMMIT="e841486634c9c11ac6758ca4caa74d4bccd78044"
BASE_BLOB="27485bcf2b3cfa4e05b6c76402bfdb2faa707467"
BASE_PATH="scripts/upgrade-alien-vision-01104.sh"
TARGET_PATH="scripts/upgrade-alien-vision-01118.sh"
OLD="0.1.104"
NEW="0.1.118"
COMMIT=re.compile(r"[0-9a-f]{40}\Z")

def git(*args,root=ROOT):
    return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.PIPE,timeout=30)

def transform(template, source):
    """Preserve the proven prepare/apply/rollback body; change exact version literals."""
    if not isinstance(source,str) or not COMMIT.fullmatch(source):
        raise ValueError("Expected an immutable source commit.")
    if not isinstance(template,bytes):
        raise ValueError("Expected exact predecessor installer bytes.")
    blob=hashlib.sha1(b"blob "+str(len(template)).encode()+b"\0"+template).hexdigest()
    if blob!=BASE_BLOB:
        raise ValueError("Predecessor installer differs from verified release.")
    text=template.decode("utf-8")
    if len(re.findall(r"^SOURCE=[0-9a-f]{40}$",text,re.M))!=1:
        raise ValueError("Unexpected predecessor source pin.")
    versions={"0.1.103":OLD,"0.1.104":NEW,"01104":"01118"}
    text=re.sub(r"0\.1\.103|0\.1\.104|01104",lambda match:versions[match.group()],text)
    text=re.sub(r"^SOURCE=[0-9a-f]{40}$","SOURCE="+source,text,flags=re.M)
    for expected in (
        "OLD=alien-vision-local:"+OLD,
        "NEW=alien-vision-local:"+NEW,
        "SOURCE="+source,
        "grep -Fxq 'version: \""+NEW+"\"'",
        'trap rollback EXIT',
        'cp -a --reflink=auto "$ROOT/config" "$backup/config"',
        'cp "$STAGE/source/tests/fixtures/av-linux-smoke.yaml" "$testdir/config/config.yml"',
        '[[ "$layers" =~ ^[0-9]+$ && "$layers" -le 100 ]]',
        'Previously active camera feeds did not recover',
    ):
        if expected not in text:raise ValueError("Missing installer invariant: "+expected)
    if "0.1.103" in text or "01104" in text:
        raise ValueError("Stale predecessor reference.")
    return text.encode("utf-8")

def candidate(source,root=ROOT):
    if not COMMIT.fullmatch(source):raise ValueError("Expected an immutable source commit.")
    if git("rev-parse",source+"^{commit}",root=root).decode().strip()!=source:
        raise ValueError("Source must be a full commit SHA.")
    git("merge-base","--is-ancestor",BASE_COMMIT,source,root=root)
    config=git("show",source+":alien_vision/config.yaml",root=root).decode()
    if re.findall(r'^version: "([^"]+)"$',config,re.M)!=[NEW]:
        raise ValueError("Source version has not been frozen at 0.1.118.")
    git("diff","--exit-code",source,"HEAD","--","alien_vision","tests",root=root)
    if git("status","--porcelain","--untracked-files=all","--","alien_vision","tests",root=root):
        raise ValueError("Application or test tree has uncommitted changes.")
    return transform(git("show",BASE_COMMIT+":"+BASE_PATH,root=root),source)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",required=True)
    args=parser.parse_args()
    output=ROOT/TARGET_PATH
    data=candidate(args.source)
    subprocess.run(["bash","-n"],input=data,check=True)
    # Exclusive creation; never overwrite an installer.
    with output.open("xb") as f:f.write(data)
    print("Candidate created:",output)
    print("SHA256:",hashlib.sha256(data).hexdigest())
    print("Not signed, published or executed. Review and pass release gates first.")

if __name__=="__main__":
    main()
