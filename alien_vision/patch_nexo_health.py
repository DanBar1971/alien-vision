"""Patch only the known upstream stats emission point; fail closed on drift."""
from pathlib import Path

ANCHOR = '                self.requestor.send_data("stats", json.dumps(stats))'
BEFORE = """                try:
                    from frigate.api.av_nexo_health import augment_intel_gpu
                    augment_intel_gpu(self.config, stats)
                except Exception:
                    logger.warning("ALIEN VISION Intel GPU collection unavailable")
"""
HOOK = """
                try:
                    from frigate.api.av_monitor import capture
                    capture(stats)
                except Exception:
                    logger.warning("ALIEN VISION resource sample unavailable")
                try:
                    from frigate.api.av_nexo_health import publish_health
                    publish_health(self, stats)
                except Exception:
                    logger.warning("ALIEN VISION NEXO health unavailable; normal stats unchanged")
"""
def patch(source):
    if source.count(ANCHOR) != 1 or "av_nexo_health" in source:
        raise ValueError("Unexpected Frigate stats emitter; refusing patch")
    return source.replace(ANCHOR, BEFORE + ANCHOR + HOOK, 1)

if __name__ == "__main__":
    path = Path("/opt/frigate/frigate/stats/emitter.py")
    path.write_text(patch(path.read_text(encoding="utf-8")), encoding="utf-8")
