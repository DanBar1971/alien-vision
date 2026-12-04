"""Portable encrypted configuration only; never restores a running NVR."""
import argparse
import base64
import getpass
import hashlib
import io
import json
import os
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

LIMIT = 8 * 1024 * 1024
FILE_LIMIT = 1024 * 1024
AAD = b"ALIEN-VISION-MIGRATION-1"
FILES = frozenset({
    "config.yml", "config.yaml", "av_agents.json", "av_dispatch.json",
    "av_ptz.json", "av_lights.json", "av_patrol.json", "av_patrol_control.json",
    "av_known_plates.json", "av_audio.json", "av_camera_voices.json",
    "av_sound_preferences.json",
})
OPTIONS = frozenset({"frigate_compatibility", "nexo_health_enabled", "nas_mount",
                     "nas_schedule_enabled", "nas_schedule_time", "nas_retention_days"})

def key(password, salt):
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        raise ValueError("Invalid passphrase")
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode("utf-8"))

def read_regular(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size > FILE_LIMIT:
            raise ValueError("Not a bounded regular file")
        data = f.read(FILE_LIMIT + 1)
        if len(data) > FILE_LIMIT:
            raise ValueError("File too large")
        return data

def collect(root=Path("/config"), options=Path("/data/options.json")):
    root = Path(root)
    result = {}
    for name in sorted(FILES):
        path = root / name
        if path.exists() or path.is_symlink():
            result[name] = read_regular(path)
    if len({"config.yml", "config.yaml"} & result.keys()) != 1:
        raise ValueError("Expected exactly one native config")
    if options.exists() or options.is_symlink():
        obj = json.loads(read_regular(options))
        if not isinstance(obj, dict):
            raise ValueError("Invalid options")
        result["portable-options.json"] = json.dumps({k:v for k,v in obj.items() if k in OPTIONS}).encode()
    return result

def pack(files, password):
    if not files or not set(files) <= FILES | {"portable-options.json"}:
        raise ValueError("Unexpected configuration file")
    if len({"config.yml", "config.yaml"} & files.keys()) != 1:
        raise ValueError("Missing or duplicate native configuration")
    if any(len(v) > FILE_LIMIT for v in files.values()):
        raise ValueError("File too large")
    doc = {"format": 1, "files": {n: {"sha256": hashlib.sha256(v).hexdigest(),
            "data": base64.b64encode(v).decode("ascii")} for n,v in files.items()}}
    raw = json.dumps(doc, separators=(",", ":")).encode()
    if len(raw) > LIMIT:
        raise ValueError("Bundle too large")
    salt, nonce = os.urandom(16), os.urandom(12)
    cipher = AESGCM(key(password, salt)).encrypt(nonce, raw, AAD)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as z:
        z.writestr("alien-vision-v1.enc", salt + nonce + cipher)
    return out.getvalue()

def unpack(blob, password):
    if len(blob) > LIMIT + 4096:
        raise ValueError("Bundle too large")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        entries = z.infolist()
        if len(entries) != 1 or entries[0].filename != "alien-vision-v1.enc":
            raise ValueError("Invalid archive")
        info = entries[0]
        if info.compress_type != zipfile.ZIP_STORED or not 44 <= info.file_size <= LIMIT+44:
            raise ValueError("Invalid encrypted payload")
        data = z.read(info)
    raw = AESGCM(key(password, data[:16])).decrypt(data[16:28], data[28:], AAD)
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("format") != 1 or not isinstance(doc.get("files"), dict):
        raise ValueError("Unsupported format")
    files = {}
    for n,item in doc["files"].items():
        if n not in FILES | {"portable-options.json"}:
            raise ValueError("Unexpected file")
        v = base64.b64decode(item["data"], validate=True)
        if len(v) > FILE_LIMIT or hashlib.sha256(v).hexdigest() != item["sha256"]:
            raise ValueError("File validation failed")
        if n.endswith(".json"):
            obj = json.loads(v)
            if not isinstance(obj, dict):
                raise ValueError("Invalid configuration object")
            if n == "portable-options.json" and not set(obj) <= OPTIONS:
                raise ValueError("Unexpected portable option")
        files[n] = v
    if len({"config.yml","config.yaml"} & files.keys()) != 1:
        raise ValueError("Expected one native configuration")
    return files

def inspect(files):
    from ruamel.yaml import YAML
    native = files.get("config.yml", files.get("config.yaml"))
    y = YAML(typ="safe")
    y.allow_duplicate_keys = False
    cfg = y.load(native.decode("utf-8"))
    if not isinstance(cfg, dict) or not isinstance(cfg.get("cameras", {}), dict):
        raise ValueError("Invalid camera configuration")
    return {"files": sorted(files), "cameras": len(cfg.get("cameras", {})),
            "requires_review": ["FFmpeg / GPU / Coral", "MQTT / HA identity",
                                "NAS / storage", "HA-only services / secrets"]}

def prepare(files, target):
    """Write a private staging tree, never merge/overwrite active files."""
    inspect(files)
    target = Path(target)
    target.mkdir(mode=0o700, parents=False, exist_ok=False)
    try:
        config = target / "config"
        config.mkdir(mode=0o700)
        for name,value in files.items():
            dest = target / "portable-options.json" if name == "portable-options.json" else config / name
            fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd,"wb") as f:
                f.write(value)
        # Portable options deliberately not installed as /data/options.json.
        return inspect(files)
    except Exception:
        shutil.rmtree(target)
        raise

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["inspect","prepare"])
    p.add_argument("bundle", type=Path)
    p.add_argument("--target", type=Path)
    a = p.parse_args()
    if a.command == "prepare" and not a.target:
        p.error("--target required")
    try:
        with a.bundle.open("rb") as f:
            blob = f.read(LIMIT+4097)
        files = unpack(blob, getpass.getpass("Palavra-passe: "))
        result = prepare(files,a.target) if a.command == "prepare" else inspect(files)
        print(json.dumps(result, ensure_ascii=False))
    except Exception:
        raise SystemExit("Pacote recusado: palavra-passe, formato, conteúdo ou destino inválido.")

if __name__ == "__main__":
    main()
