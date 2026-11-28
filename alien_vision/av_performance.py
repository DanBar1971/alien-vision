"""Read-only NEXO diagnostics and bounded, explicit NAS archive jobs."""
import hashlib
import os
import re
import stat
import uuid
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
    try:
        shares = [{"name": name, "filesystem": item[3]}
                  for name, item in sorted(current_mounts().items())]
    except OSError:
        shares = []
    return {"schema": "nexo.alien_vision.health.v1", "version": "0.1.4",
            "sample_timestamp": service.get("last_updated"), "uptime": service.get("uptime"),
            "camera_count": len(cameras), "cameras": cameras, "detectors": detectors,
            "system": {"cpu_percent": system.get("cpu"), "memory_percent": system.get("mem")},
            "storage": {k: storage.get(k) for k in ("total", "free", "used")},
            "database_bytes": db_bytes, "nas_mounts": shares,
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


def archive_directory(root_fd, relative, create):
    """Use directory descriptors, never follow symlinks or cross a mount."""
    fd = os.dup(root_fd)
    device = os.fstat(root_fd).st_dev
    try:
        for part in relative.parts:
            if part in ("", ".", ".."):
                raise RuntimeError("Invalid archive path")
            if create:
                try:
                    os.mkdir(part, dir_fd=fd)
                except FileExistsError:
                    pass
            try:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    return None
                raise
            if os.fstat(child).st_dev != device:
                os.close(child)
                raise RuntimeError("Unexpected nested mount")
            os.close(fd)
            fd = child
        result, fd = fd, None
        return result
    finally:
        if fd is not None:
            os.close(fd)


def existing_file(fd, name):
    if fd is None:
        return None
    try:
        return os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return None


def copy_verified(src, info, fd, name, check_mount):
    check_mount()
    if existing_file(fd, name) is not None:
        return False
    tmp = ".av-" + uuid.uuid4().hex + ".part"
    out_fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    started = time.monotonic()
    count = 0
    h = hashlib.sha256()
    try:
        with os.fdopen(out_fd, "wb") as out:
            in_fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(in_fd, "rb") as stream:
                before = os.fstat(stream.fileno())
                if (before.st_ino, before.st_size, before.st_mtime_ns) != (info.st_ino, info.st_size, info.st_mtime_ns):
                    raise RuntimeError("Source changed before copy")
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(chunk)
                    out.write(chunk)
                    count += len(chunk)
                    if count > info.st_size:
                        raise RuntimeError("Source changed during copy")
                    delay = count / RATE - (time.monotonic() - started)
                    if delay > 0:
                        time.sleep(delay)
                after = os.fstat(stream.fileno())
                if count != info.st_size or after.st_mtime_ns != info.st_mtime_ns or after.st_size != info.st_size:
                    raise RuntimeError("Source changed during copy")
            out.flush()
            os.fsync(out.fileno())
        verified = hashlib.sha256()
        with os.fdopen(os.open(tmp, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd), "rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                verified.update(chunk)
        if verified.digest() != h.digest():
            raise RuntimeError("Archive verification failed")
        check_mount()
        # Atomic, no-overwrite publication. If the NAS does not support
        # hard links, fail closed; never fall back to overwriting a file.
        try:
            os.link(tmp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        except FileExistsError:
            return False
        return True
    finally:
        try:
            os.unlink(tmp, dir_fd=fd)
        except FileNotFoundError:
            pass


def archive_worker(name, dry_run):
    copied = total = conflicts = skipped = planned = 0
    root_fd = None
    try:
        item = validate_mount(name)
        root = item[0]
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        def check():
            validate_mount(name, item)
            if root.stat().st_dev != os.fstat(root_fd).st_dev:
                raise RuntimeError("NAS mount changed")
        check()
        for src, info in candidates():
            if planned >= MAX_FILES:
                break
            if info.st_size > MAX_BYTES:
                skipped += 1
                continue
            if total + info.st_size > MAX_BYTES:
                break
            relative = Path("ALIEN_VISION") / "recordings" / src.relative_to(SOURCE)
            check()
            directory = archive_directory(root_fd, relative.parent, False)
            try:
                existing = existing_file(directory, relative.name)
            finally:
                if directory is not None:
                    os.close(directory)
            if existing is not None:
                if not stat.S_ISREG(existing.st_mode) or existing.st_size != info.st_size:
                    conflicts += 1
                else:
                    skipped += 1
                continue
            free = os.fstatvfs(root_fd)
            if free.f_bavail * free.f_frsize < RESERVE + info.st_size:
                raise RuntimeError("Insufficient NAS free space")
            planned += 1
            total += info.st_size
            if not dry_run:
                directory = archive_directory(root_fd, relative.parent, True)
                try:
                    if copy_verified(src, info, directory, relative.name, check):
                        copied += 1
                    else:
                        conflicts += 1
                finally:
                    os.close(directory)
            update_job(copied=copied, bytes=total, conflicts=conflicts, skipped=skipped, planned=planned)
        update_job(state="complete", copied=copied, bytes=total, conflicts=conflicts,
                   skipped=skipped, planned=planned, finished=int(time.time()))
    except Exception:
        # Never return paths, credentials or arbitrary exception text.
        update_job(state="error", error="Archive interrupted; check NAS mount, permissions, hard-link support and available space.",
                   finished=int(time.time()))
    finally:
        if root_fd is not None:
            os.close(root_fd)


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
