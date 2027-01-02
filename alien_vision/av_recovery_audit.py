"""Bounded watchdog decision evidence. No images, commands, URLs or log strings."""
import time

REASONS = ("detect_process_or_reader_exit","detect_fps_overflow","detect_frame_timeout",
           "record_cache_stale","record_valid_stale","record_invalid_stale",
           "record_process_exit","other_process_exit")


class RecoveryAudit:
    def __init__(self, sink):
        self.sink = sink
        self.started_at = time.time()
        self.counts = dict.fromkeys(REASONS, 0)
        self.last_reason = None
        self.last_attempt_at = None
        self.next_publish = 0.0

    def record(self, reason):
        if self.sink is None or reason not in self.counts:
            return
        self.counts[reason] += 1
        self.last_reason = reason
        self.last_attempt_at = time.time()

    def publish(self, enabled):
        if self.sink is None:
            return
        now = time.monotonic()
        if now < self.next_publish:
            return
        self.next_publish = now + 5.0
        try:
            self.sink["snapshot"] = {
                "schema":"av.recovery.audit.v1",
                "started_at":self.started_at,"sample_at":time.time(),
                "camera_enabled":bool(enabled),"attempts":dict(self.counts),
                "last_reason":self.last_reason,"last_attempt_at":self.last_attempt_at,
            }
        except Exception:
            # Telemetry must not change watchdog decisions or retry behavior.
            pass
