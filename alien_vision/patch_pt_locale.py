"""Apply reviewed PT-PT UI strings to the pinned upstream web bundle.

Only value strings are modified. Locale keys, interpolation placeholders,
HTML tags and API identifiers remain unchanged. No YAML/config is accessed.
"""
import json
import re
import sys
from pathlib import Path

ALLOWED = {
    "common.json", "components/dialog.json", "views/settings.json",
    "views/faceLibrary.json", "views/events.json",
    "config/global.json", "config/cameras.json", "views/classificationModel.json",
}
REQUIRED = {
    ("common.json", ("menu", "restart")),
    ("components/dialog.json", ("restart", "title")),
    ("components/dialog.json", ("restart", "description")),
    ("views/settings.json", ("enrichments", "licensePlateRecognition", "title")),
    ("config/global.json", ("face_recognition", "label")),
    ("config/global.json", ("face_recognition", "enabled", "label")),
    ("config/cameras.json", ("face_recognition", "label")),
    ("views/classificationModel.json", ("menu", "objects")),
    ("views/classificationModel.json", ("noModels", "object", "title")),
}

def placeholders(s):
    return sorted(re.findall(r"\{\{[^}]+\}\}", s))

def tags(s):
    return sorted(re.findall(r"</?[A-Za-z][^>]*>", s))

def apply(root, overlay):
    root = Path(root)
    if set(overlay) != ALLOWED:
        raise ValueError("Unexpected locale namespaces")
    found = set()
    changed = skipped = 0
    pending = []
    for name, rows in overlay.items():
        path = root / name
        data = json.loads(path.read_text(encoding="utf-8"))
        seen = set()
        english = None
        for row in rows:
            keys, value = tuple(row["keys"]), row["value"]
            if not keys or keys in seen or not isinstance(value, str):
                raise ValueError("Invalid or duplicate locale entry")
            seen.add(keys)
            parent = data
            try:
                for key in keys[:-1]:
                    parent = parent[key]
                old = parent[keys[-1]]
            except (KeyError, TypeError):
                if not row.get("add_missing"):
                    skipped += 1
                    continue
                if english is None:
                    english = json.loads((root.parent / "en" / name).read_text(encoding="utf-8"))
                fallback = english
                try:
                    for key in keys:
                        fallback = fallback[key]
                except (KeyError, TypeError):
                    skipped += 1
                    continue
                if (not isinstance(fallback, str) or placeholders(fallback) != placeholders(value)
                        or tags(fallback) != tags(value)):
                    raise ValueError("English fallback schema mismatch: " + name + " " + ".".join(keys))
                parent = data
                for key in keys[:-1]:
                    parent = parent.setdefault(key, {})
                    if not isinstance(parent, dict):
                        raise ValueError("Locale key collision: " + name + " " + ".".join(keys))
                if keys[-1] in parent:
                    raise ValueError("Locale key collision: " + name + " " + ".".join(keys))
                parent[keys[-1]] = value
                changed += 1
                found.add((name, keys))
                continue
            if (not isinstance(old, str) or placeholders(old) != placeholders(value)
                    or tags(old) != tags(value)):
                raise ValueError("Locale schema mismatch: " + name + " " + ".".join(keys))
            if old != value:
                parent[keys[-1]] = value
                changed += 1
            found.add((name, keys))
        pending.append((path, data))
    if not REQUIRED.issubset(found):
        raise ValueError("Required PT-PT menu keys not found")
    for path, data in pending:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"ALIEN VISION: PT-PT {len(found)} verified entries, {changed} changes, {skipped} absent optional entries")
    return len(found), changed, skipped

if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/opt/frigate/web/locales/pt")
    source = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).with_name("pt_pt_overrides.json")
    apply(root, json.loads(source.read_text(encoding="utf-8")))
