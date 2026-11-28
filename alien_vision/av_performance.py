"""Read-only NEXO diagnostics and bounded, explicit NAS archive jobs."""
import hashlib
import os
import re
import shutil
import stat
import tempfile
import threading
import time
from pathlib import Path

MEDIA = Path("/av_media")
SOURCE = MEDIA / "alien_vision" / "recordings"
NETWORK_FS = {"cifs", "smb3", "nfs", "nfs4"}
MAX_FILES = 32
MAX_BYTES = 128 * 1024 * 1024
RESERVE = 256 * 1024 * 1024
RATE = 8 * 1024 * 1024
LOCK = threading.Lock()
JOB = {"state": "idle", "copied": 0, "bytes": 0, "conflicts": 0, "skipped": 0}


def unescape_mount(value):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), value)


def mounts(lines, root=MEDIA):
    result = {}
    for line in lines:
        left, sep, right = line.partition(" - ")
        fields, tail = left.split(), right.split()
        if not sep or len(fields) < 6 or not tail or tail[0] not in NETWORK_FS:
            continue
        target = Path(unescape_mount(fields[4]))
        try:
            rel = target.relative_to(root)
        except ValueError:
            continue
        if not rel.parts or rel.parts[0] == "alien_vision":
            continue
        result[str(rel)] = (target, fields[0], fields[2], tail[0])
    return result


def current_mounts():
    with open("/proc/self/mountinfo", encoding="utf-8") as handle:
        return mounts(handle)


def validate_mount(name, expected=None):
    item = current_mounts().get(name)
    if not item or (expected is not None and item != expected):
        raise RuntimeError("NAS mount unavailable or changed")
    path = item[0]
    if path.resolve() != path or not path.is_dir():
        raise RuntimeError("Invalid NAS mount")
    if SOURCE.exists() and SOURCE.stat().st_dev == path.stat().st_dev:
        raise RuntimeError("NAS and recordings use the same device")
    return item


def job_status():
    with LOCK:
        return dict(JOB)


def update_job(**values):
    with LOCK:
        JOB.update(values)


def health(stats):
    stats = stats or {}
    fields = ("camera_fps", "process_fps", "skipped_fps", "detection_fps",
              "detection_enabled", "connection_quality", "stalls_last_hour",
              "reconnects_last_hour", "ffmpeg_cpu", "expected_fps")
    cameras = {name: {k: v.get(k) for k in fields}
               for name, v in stats.get("cameras", {}).items()}
    detectors = {name: {k: v.get(k) for k in ("inference_speed", "cpu", "mem")}
                 for name, v in stats.get("detectors", {}).items()}
    service = stats.get("service", {})
    system = stats.get("cpu_usages", {}).get("frigate.full_system", {})
    storage = service.get("storage", {}).get("/media/frigate/recordings", {})
    db = Path("/config/frigate.db")
    try:
        db_bytes = db.stat().st_size
    except OSError:
        db_bytes = None
    return {"schema": "nexo.alien_vision.health.v1", "version": "0.1.4",
            "sample_timestamp": service.get("last_updated"), "uptime": service.get("uptime"),
            "camera_count": len(cameras), "cameras": cameras, "detectors": detectors,
            "system": {"cpu_percent": system.get("cpu"), "memory_percent": system.get("mem")},
            "storage": {k: storage.get(k) for k in ("total", "free", "used")},
            "database_bytes": db_bytes, "nas_mounts": [
                {"name": name, "filesystem": item[3]}
                for name, item in sorted(current_mounts().items())],
            "archive": job_status()}


def candidates():
    if not SOURCE.is_dir() or SOURCE.is_symlink():
        raise RuntimeError("Recordings directory unavailable")
    cutoff = time.time() - 120
    for folder, dirs, names in os.walk(SOURCE, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not (Path(folder) / d).is_symlink())
        for name in sorted(names):
            src = Path(folder) / name
            if src.suffix.lower() != ".mp4":
                continue
            try:
                info = src.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISREG(info.st_mode) and info.st_mtime < cutoff:
                yield src, info


def safe_directory(root, relative):
    current = root
    for part in relative.parts:
        if part in ("", ".", ".."):
            raise RuntimeError("Invalid archive path")
        current = current / part
        current.mkdir(exist_ok=True)
        if current.is_symlink() or not current.is_dir():
            raise RuntimeError("Unsafe archive directory")
    return current


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_verified(src, info, target, check_mount):
    check_mount()
    if target.exists() or target.is_symlink():
        return False
    fd, tmp_name = tempfile.mkstemp(prefix=".av-", suffix=".part", dir=target.parent)
    tmp = Path(tmp_name)
    started = time.monotonic()
    count = 0
    h = hashlib.sha256()
    try:
        with os.fdopen(fd, "wb") as out, src.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
                out.write(chunk)
                count += len(chunk)
                if count > info.st_size:
                    raise RuntimeError("Source changed during copy")
                delay = count / RATE - (time.monotonic() - started)
                if delay > 0:
                    time.sleep(delay)
            out.flush()
            os.fsync(out.fileno())
        latest = src.stat()
        if (count != info.st_size or latest.st_size != info.st_size
                or latest.st_mtime_ns != info.st_mtime_ns):
            raise RuntimeError("Source changed during copy")
        if digest(tmp) != h.hexdigest():
            raise RuntimeError("Archive verification failed")
        check_mount()
        # A single archive worker owns this destination. Never intentionally
        # replace an existing recording. Keep temporary files on the NAS.
        if target.exists() or target.is_symlink():
            return False
        os.rename(tmp, target)
        return True
    finally:
        if tmp.exists():
            tmp.unlink()


def archive_worker(name, dry_run):
    copied = total = conflicts = skipped = planned = 0
    try:
        item = validate_mount(name)
        root = item[0]
        check = lambda: validate_mount(name, item)
        for src, info in candidates():
            if planned >= MAX_FILES or total + info.st_size > MAX_BYTES:
                break
            relative = Path("ALIEN_VISION") / "recordings" / src.relative_to(SOURCE)
            target = root / relative
            if target.is_symlink() or target.exists():
                if target.is_symlink() or not target.is_file() or target.stat().st_size != info.st_size:
                    conflicts += 1
                else:
                    skipped += 1
                continue
            check()
            if shutil.disk_usage(root).free < RESERVE + info.st_size:
                raise RuntimeError("Insufficient NAS free space")
            planned += 1
            total += info.st_size
            if not dry_run:
                directory = safe_directory(root, relative.parent)
                if copy_verified(src, info, directory / relative.name, check):
                    copied += 1
                else:
                    conflicts += 1
            update_job(copied=copied, bytes=total, conflicts=conflicts, skipped=skipped, planned=planned)
        update_job(state="complete", copied=copied, bytes=total, conflicts=conflicts,
                   skipped=skipped, planned=planned, finished=int(time.time()))
    except Exception:
        # Never return paths, credentials or arbitrary exception text.
        update_job(state="error", error="Archive interrupted; check NAS mount, permissions and available space.",
                   finished=int(time.time()))


def start_archive(name, dry_run=True):
    validate_mount(name)
    with LOCK:
        if JOB.get("state") == "running":
            raise RuntimeError("Archive already running")
        JOB.clear()
        JOB.update(state="running", dry_run=dry_run, copied=0, bytes=0,
                   conflicts=0, skipped=0, planned=0, started=int(time.time()))
    try:
        threading.Thread(target=archive_worker, args=(name, dry_run), daemon=True).start()
    except Exception:
        update_job(state="error", error="Unable to start archive")
        raise
    return job_status()
