"""Exact-anchor patch for the pinned upstream recording API."""
from pathlib import Path
import ast

ROOT = Path("/opt/frigate/frigate/api")
TARGETS = {"record.py": ("recordings_summary", "recordings", "no_recordings"), "media.py": ("vod_ts",)}

def patch(source, names):
    if "from frigate.api.av_record_worker import background_record_query" in source:
        raise ValueError("Already patched")
    ast.parse(source)
    for name in names:
        anchor = "async def " + name + "("
        if source.count(anchor) != 1:
            raise ValueError("Unexpected recording endpoint: " + name)
        node = next(n for n in ast.parse(source).body if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
        if any(isinstance(n, (ast.Await, ast.AsyncFor, ast.AsyncWith, ast.Yield, ast.YieldFrom)) for n in ast.walk(node)):
            raise ValueError("Endpoint is not synchronous internally: " + name)
        source = source.replace(anchor, "@background_record_query\ndef " + name + "(", 1)
    # Insert import after module docstring, before decorators.
    tree = ast.parse(source)
    pos = tree.body[0].end_lineno
    lines = source.splitlines(keepends=True)
    lines.insert(pos, "\nfrom frigate.api.av_record_worker import background_record_query\n")
    result = "".join(lines)
    ast.parse(result)
    return result

if __name__ == "__main__":
    for name, targets in TARGETS.items():
        path = ROOT / name
        path.write_text(patch(path.read_text(), targets))
