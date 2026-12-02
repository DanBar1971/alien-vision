"""Non-blocking exponential restart pacing for individual FFmpeg processes."""


class RestartBackoff:
    """Track retry deadlines on a monotonic clock, reset after stable operation."""

    def __init__(self, base: float, maximum: float = 60.0, stable: float = 120.0):
        self.base = max(1.0, float(base))
        self.maximum = max(self.base, float(maximum))
        self.stable = max(1.0, float(stable))
        self.delay = self.base
        self.next_retry = 0.0
        self.healthy_since: float | None = None

    def ready(self, now: float) -> bool:
        return now >= self.next_retry

    def failed(self, now: float) -> None:
        self.unhealthy()
        self.next_retry = now + self.delay
        self.delay = min(self.maximum, self.delay * 2)

    def unhealthy(self) -> None:
        self.healthy_since = None

    def healthy(self, now: float) -> None:
        if self.healthy_since is None:
            self.healthy_since = now
        elif now - self.healthy_since >= self.stable:
            self.delay = self.base
            self.next_retry = 0.0
