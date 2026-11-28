"""Round-trip YAML import and isolated paths; no credentials are logged."""
from io import StringIO
from pathlib import Path
import os
import tempfile
from datetime import datetime, timezone
from collections.abc import MutableMapping
from ruamel.yaml import YAML

MAX_BYTES = 1024 * 1024

def isolate_yaml(text, *, require_cameras=True):
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Invalid size")
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.allow_duplicate_keys = False
    doc = yaml.load(text)
    if not isinstance(doc, MutableMapping):
        raise ValueError("Expected YAML mapping")
    cams = doc.get("cameras", {})
    if not isinstance(cams, MutableMapping) or (require_cameras and not cams):
        raise ValueError("Expected cameras mapping")
    for key in ("database", "mqtt"):
        if key not in doc or doc[key] is None:
            doc[key] = {}
        if not isinstance(doc[key], MutableMapping):
            raise ValueError("Expected section mapping")
    doc["database"]["path"] = "/config/frigate.db"
    doc["mqtt"]["topic_prefix"] = "alien_vision"
    doc["mqtt"]["client_id"] = "alien_vision"
    if require_cameras:
        # Keep imported options intact except explicit isolation.
        # MQTT stays disabled on import if it was disabled before.
        pass
    out = StringIO()
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.dump(doc, out)
    return out.getvalue(), len(cams)

def atomic_write(path, text):
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix=".av-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
        dfd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def backup_current(path):
    path = Path(path)
    if not path.exists():
        return
    folder = path.parent / "av_config_backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    atomic_write(folder / (name + ".yml"), path.read_text(encoding="utf-8"))

def startup():
    root = Path("/config")
    current = root / "config.yml"
    alt = root / "config.yaml"
    if current.exists() and alt.exists():
        raise ValueError("Both config.yml and config.yaml exist")
    if alt.exists():
        current = alt
    if current.exists():
        raw = current.read_text(encoding="utf-8")
        normalized, _ = isolate_yaml(raw, require_cameras=False)
        # Compare semantic data to avoid rewriting unchanged native config.
        parser = YAML(typ="safe")
        if parser.load(raw) != parser.load(normalized):
            backup_current(current)
            atomic_write(current, normalized)
    else:
        atomic_write(current, "mqtt:\n  enabled: false\n  topic_prefix: alien_vision\n  client_id: alien_vision\ndatabase:\n  path: /config/frigate.db\ncameras: {}\n")

if __name__ == "__main__":
    try:
        startup()
    except Exception:
        raise SystemExit("[ALIEN VISION] Configuration isolation failed. Check private YAML and restore from av_config_backups.")
