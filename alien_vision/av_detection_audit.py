"""Fixed-size aggregate vehicle detection audit; no images, boxes or IDs."""
import time

CLASSES = ("car","truck","bus","motorcycle","bicycle","bike","vehicle","van")
REASONS = ("outside_frame","not_tracked","min_area","max_area","min_score",
           "min_ratio","max_ratio","mask","accepted")
INTERVAL = 5.0


class DetectionAudit:
    def __init__(self, sink):
        self.sink = sink
        self.reset()

    def reset(self):
        self.started_at = time.time()
        self.last_frame_at = None
        self.last_region_at = None
        self.frames = 0
        self.frames_with_regions = 0
        self.regions = 0
        self.counts = {label:{reason:0 for reason in REASONS} for label in CLASSES}
        self.next_publish = 0.0

    def record(self, label, reason):
        if self.sink is not None and label in self.counts and reason in REASONS:
            self.counts[label][reason] += 1

    def region(self):
        if self.sink is not None:
            self.regions += 1
            self.last_region_at = time.time()

    def frame(self, regions):
        if self.sink is not None:
            self.frames += 1
            self.frames_with_regions += int(regions > 0)
            self.last_frame_at = time.time()

    def publish(self, enabled):
        if self.sink is None:
            return
        now = time.monotonic()
        if now < self.next_publish:
            return
        self.next_publish = now + INTERVAL
        # Single manager write per five seconds; never block waiting for a
        # consumer or persist any per-candidate evidence.
        try:
            self.sink["snapshot"] = {
                "schema":"av.detection.audit.v1","started_at":self.started_at,
                "sample_at":time.time(),"last_frame_at":self.last_frame_at,
                "last_region_at":self.last_region_at,
                "frames":self.frames,"frames_with_regions":self.frames_with_regions,
                "regions":self.regions,"detection_enabled":bool(enabled),
                "classes":{label:dict(counts) for label,counts in self.counts.items()},
            }
        except (OSError, EOFError, BrokenPipeError, ValueError):
            # Diagnostics must not interrupt detection if IPC is shutting down.
            pass
