"""Download only the pinned Intel FP16 artifacts; never at inference time."""
import hashlib
import json
from pathlib import Path
import sys
import ssl
import time
import urllib.error
import urllib.request

MANIFEST = json.loads(Path(__file__).with_name("model-manifest.json").read_text())

def verify(path, spec):
    if not path.is_file() or path.stat().st_size != spec["size"]:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha384").hexdigest() == spec["sha384"]

def download(path, spec):
    """Retry temporary transport failures only, preserving every artifact check."""
    temp = path.with_suffix(path.suffix + ".part")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(spec["url"], timeout=45) as response:
                if response.geturl() != spec["url"]:
                    raise ValueError("Unexpected redirect")
                with temp.open("wb") as out:
                    remaining = spec["size"]
                    while remaining:
                        chunk = response.read(min(remaining, 65536))
                        if not chunk:
                            raise ValueError("Truncated model")
                        out.write(chunk)
                        remaining -= len(chunk)
                    if response.read(1):
                        raise ValueError("Oversized model")
            if not verify(temp, spec):
                raise ValueError("Model checksum mismatch")
            temp.replace(path)
            return
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if (attempt == 2 or isinstance(getattr(error, "reason", None), ssl.SSLError)
                    or isinstance(error, urllib.error.HTTPError)
                    and error.code not in (408, 429, 500, 502, 503, 504)):
                raise
            print("Temporary download failure, retrying", path.name, flush=True)
        finally:
            temp.unlink(missing_ok=True)
        time.sleep(2 ** (attempt + 1))


def install(root):
    root.mkdir(parents=True, exist_ok=True)
    for model, specs in MANIFEST.items():
        for spec in specs:
            path = root / spec["file"]
            if verify(path, spec):
                continue
            download(path, spec)
    print("Verified", len(MANIFEST), "Intel model pairs")

if __name__ == "__main__":
    install(Path(sys.argv[1]))
