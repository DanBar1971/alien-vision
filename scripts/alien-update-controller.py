#!/usr/bin/env python3
"""Host-only ALIEN UPDATE CENTER controller, invoked by systemd.

The web container may submit only fixed requests. It cannot change trust
anchors, host policy, installers or published status. No shell is interpreted
from a request. No OS reboot or APT install is performed by this controller.
"""
import contextlib
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import time

BASE = Path("/var/lib/alien-vision-updater")
STATUS = BASE / "status"
REQUESTS = BASE / "requests"
PRIVATE = BASE / "private"
ROOT = Path("/srv/alien-vision/nvr")
POLICY = Path("/etc/alien-vision/update-policy.json")
CONTAINER = "alien-vision-linux-alien-vision-1"
HERE = Path(__file__).resolve().parent

def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

release = module("av_release_check", "check-alien-vision-linux-update.py")
verify = module("av_release_verify", "verify-alien-vision-linux-release.py")

def run(args, timeout=15):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=timeout).stdout.strip()

def installed_version():
    image = run(["/usr/bin/docker", "inspect", "-f", "{{.Config.Image}}", CONTAINER])
    match = re.fullmatch(r"alien-vision-local:(\d+\.\d+\.\d+)", image)
    if not match:
        raise ValueError("Unexpected running image")
    version = match.group(1)
    verify.version_tuple(version)
    return version

def ensure_paths():
    if os.geteuid() != 0:
        raise RuntimeError("Host controller must run as root")
    for path in (BASE, STATUS, PRIVATE, REQUESTS):
        st = path.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != 0:
            raise RuntimeError("Unexpected host directory")
        if path != REQUESTS and st.st_mode & 0o022:
            raise RuntimeError("Host state directory writable by other users")
    if PRIVATE.stat().st_mode & 0o077:
        raise RuntimeError("Host private directory is not private")

def atomic_json(path, value, mode=0o600):
    tmp = path.parent / (".new-" + secrets.token_hex(12))
    try:
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, mode)
        with os.fdopen(fd, "w") as f:
            os.fchmod(f.fileno(), mode)
            json.dump(value, f, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

def read_json(path, limit=65536):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("Not a regular file")
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Oversized JSON")
    return verify.strict_json(data)

def read_policy():
    try:
        verify.check_key(POLICY)
        p = read_json(POLICY, 4096)
        return isinstance(p, dict) and set(p) == {"web_install_enabled"} and p["web_install_enabled"] is True
    except (OSError, ValueError, TypeError):
        return False

def take_request():
    # Open a bounded regular file without following links. The writable inbox
    # is untrusted; never move its directory entries into privileged storage.
    pending = REQUESTS / "request.json"
    try:
        return read_json(pending, 2048)
    except FileNotFoundError:
        return None
    finally:
        with contextlib.suppress(OSError):
            pending.unlink()

def validate_request(value, previous, now):
    if not isinstance(value, dict) or set(value) != {"action", "target", "nonce"}:
        raise ValueError("Invalid request fields")
    if value["action"] not in ("check", "prepare", "apply"):
        raise ValueError("Unknown request action")
    if not isinstance(value["nonce"], str) or not secrets.compare_digest(value["nonce"], str(previous.get("nonce", ""))):
        raise ValueError("Stale request token")
    if now - previous.get("updated_at", 0) > 1800:
        raise ValueError("Stale status")
    if value["action"] == "check":
        if value["target"] != "":
            raise ValueError("Check does not accept a version")
    else:
        verify.version_tuple(value["target"])
        if value["target"] != previous.get("candidate"):
            raise ValueError("Target not offered by host")
        required = "verified" if value["action"] == "prepare" else "prepared"
        if previous.get("state") != required or previous.get("web_install_enabled") is not True:
            raise ValueError("Requested action not available")
    return value

def os_status():
    # Cached APT metadata only; never start apt update or upgrade here.
    info = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        if line.startswith("PRETTY_NAME="):
            info["distribution"] = line.split("=", 1)[1].strip('"')[:120]
    info["kernel"] = os.uname().release
    info["reboot_required"] = Path("/run/reboot-required").exists()
    info["automatic_reboot"] = None
    info["security_policy"] = False
    info["pending_count"] = None
    try:
        config = run(["/usr/bin/apt-config", "dump"])
        info["automatic_reboot"] = bool(re.search(r'^Unattended-Upgrade::Automatic-Reboot "true";', config, re.M | re.I)) if re.search(r'^Unattended-Upgrade::Automatic-Reboot "(?:true|false)";', config, re.M | re.I) else None
        info["security_policy"] = ('APT::Periodic::Unattended-Upgrade "1";' in config
             and 'origin=Debian,codename=trixie-security,label=Debian-Security' in config
             and info["automatic_reboot"] is False)
        output = run(["/usr/bin/apt", "list", "--upgradable"])
        info["pending_count"] = sum("/" in s and "[upgradable" in s for s in output.splitlines())
    except (OSError, subprocess.SubprocessError):
        pass
    return info

def publish(state):
    state["updated_at"] = int(time.time())
    state.setdefault("nonce", secrets.token_hex(16))
    state["os"] = os_status()
    atomic_json(STATUS / "status.json", state, 0o644)

FAILURE_MESSAGES = {
    "host_inspection": "Host inspection failed.",
    "request_validation": "Request refused; refresh the host status before retrying.",
    "release_check": "Release check or signature verification failed.",
    "prepare_verification": "Candidate verification before preparation failed.",
    "apply_verification": "Candidate verification before installation failed.",
    "prepare_installer": "Candidate preparation or isolated validation failed.",
    "apply_installer": "Installation failed; rollback has not been independently confirmed.",
    "apply_confirmation": "Installation result could not be confirmed; inspect host health.",
    "unknown": "Host operation failed; inspect host logs.",
}


def failure_status(phase):
    # Fixed public codes only. Never copy exception messages, command arguments,
    # installer output, private paths or credentials into the web status.
    code=phase if phase in FAILURE_MESSAGES else "unknown"
    rollback="unconfirmed" if code in ("apply_installer","apply_confirmation") else None
    return {"state":"failed","failure_code":code,"rollback_status":rollback,
            "message":FAILURE_MESSAGES[code]}


def clear_failure(state):
    state.pop("failure_code",None)
    state.pop("rollback_status",None)


def candidate_check(state):
    clear_failure(state)
    state["operation_phase"]="release_check"
    state.update(state="checking", candidate=None, verified=False, nonce=secrets.token_hex(16))
    publish(state)
    result = release.select_release(release.fetch_releases(), state["installed"])
    state["last_check"] = int(time.time())
    state["candidate"] = result.get("version")
    if not state["candidate"]:
        state.update(state="no_candidate", message="No newer stable candidate with release assets.")
        return
    try:
        key = verify.check_key(verify.KEY)
    except (OSError, ValueError):
        state.update(state="key_missing", message="Trusted signing key is not provisioned.")
        return
    m, _ = verify.verify_release(state["installed"], state["candidate"], key)
    state.update(state="verified", verified=True, source_commit=m["source_commit"],
                 message="Signature and installer hash verified. Preparation required.")

def signed_operation(state, action):
    # Re-check all downloaded bytes and the stable release channel on each operation.
    clear_failure(state)
    state["operation_phase"]=action+"_verification"
    releases=release.fetch_releases()
    tag="av-linux-v"+state["candidate"]
    if not any(isinstance(r,dict) and r.get("tag_name")==tag and r.get("draft") is False and r.get("prerelease") is False for r in releases):
        raise ValueError("Selected release is no longer stable")
    key = verify.check_key(verify.KEY)
    m, installer = verify.verify_release(state["installed"], state["candidate"], key)
    digest = m["installer_sha256"]
    prepared_path = PRIVATE / "prepared.json"
    if action == "apply":
        prepared = read_json(prepared_path)
        if prepared != m:
            raise ValueError("Signed release differs from prepared release")
    else:
        prepared_path.unlink(missing_ok=True)
    state.update(state="preparing" if action=="prepare" else "applying", verified=True,
                 message="Host operation in progress. Do not power off.")
    publish(state)
    # Private directory and file are inaccessible to the web container.
    script = PRIVATE / ("installer-" + digest + ".sh")
    if not script.exists():
        fd = os.open(script, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
        with os.fdopen(fd, "wb") as f:
            f.write(installer)
            f.flush()
            os.fsync(f.fileno())
    if script.read_bytes() != installer:
        raise ValueError("Private installer changed")
    log = PRIVATE / ("job-" + str(int(time.time())) + "-" + secrets.token_hex(4) + ".log")
    with log.open("xb") as f:
        state["operation_phase"]=action+"_installer"
        subprocess.run(["/bin/bash", str(script), action], cwd=ROOT, check=True,
                       stdout=f, stderr=subprocess.STDOUT,
                       env={"PATH":"/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                            "HOME":"/root", "LANG":"C.UTF-8"})
        # Do not SIGKILL a signed installer during its rollback transaction.
    if action == "prepare":
        atomic_json(prepared_path, m)
        state.update(state="prepared", message="Candidate prepared and isolated tests passed.")
    else:
        state["operation_phase"]="apply_confirmation"
        actual = installed_version()
        if actual != state["candidate"]:
            raise ValueError("Installed version did not match the target")
        prepared_path.unlink(missing_ok=True)
        state.update(installed=actual, candidate=None, state="applied", verified=False,
                     message="Application updated. Review camera health.")

def main():
    os.umask(0o077)
    ensure_paths()
    with (PRIVATE / "controller.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        try:
            previous=read_json(STATUS / "status.json")
        except (OSError, ValueError, TypeError):
            previous={}
        state=dict(previous)
        state.pop("operation_phase",None)
        phase="host_inspection"
        now=int(time.time())
        try:
            actual=installed_version()
            if actual != state.get("installed"):
                state={"installed":actual, "state":"idle", "last_check":0, "candidate":None}
            state["web_install_enabled"]=read_policy()
            state["reboot_automatic"]=False
            phase="request_validation"
            request=take_request()
            if request is not None:
                request=validate_request(request, previous, now)
                state["nonce"]=secrets.token_hex(16)
                action=request["action"]
                if action=="check":
                    if now-state.get("last_check",0)<60:
                        raise ValueError("Check rate limited")
                    candidate_check(state)
                else:
                    if not state["web_install_enabled"] or state.get("candidate")!=request["target"]:
                        raise ValueError("Host installation policy denies request")
                    signed_operation(state,action)
            elif state.get("state") in ("preparing","applying","checking"):
                clear_failure(state)
                state.update(state="interrupted", message="Previous operation was interrupted. Review host logs before retry.")
            elif state.get("state") not in ("prepared","interrupted") and now-state.get("last_check",0)>=43200:
                candidate_check(state)
        except (OSError, ValueError, TypeError, subprocess.SubprocessError):
            state.update(failure_status(state.get("operation_phase",phase)))
            # Bound retry frequency, do not automatically retry installation.
            state["last_check"]=now
        state.pop("operation_phase",None)
        publish(state)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
