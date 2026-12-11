"""Pure functions for anonymous detection and speed estimation."""
from collections import deque
from math import hypot, isfinite

MODELS = {
    "person-vehicle-bike-detection-2001": (384, {0: "vehicle", 1: "person", 2: "bike"}),
    "person-vehicle-bike-detection-2002": (512, {0: "vehicle", 1: "person", 2: "bike"}),
    "person-vehicle-bike-detection-crossroad-0078": (1024, {1: "person", 2: "vehicle", 3: "bike"}),
}

def parse_ssd(rows, labels, threshold):
    result = []
    for row in rows:
        image, label, score, x1, y1, x2, y2 = map(float, row)
        if not all(map(isfinite, (image, label, score, x1, y1, x2, y2))):
            continue
        if image != 0 or label != int(label) or int(label) not in labels or not threshold <= score <= 1:
            continue
        box = tuple(max(0., min(1., v)) for v in (x1, y1, x2, y2))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        result.append((labels[int(label)], score, box))
    return result

class SpeedWindow:
    """Ground positions in metres, source timestamps in seconds."""
    def __init__(self):
        self.samples = deque()
    def reset(self):
        self.samples.clear()
    def add(self, t, xy):
        if not all(map(isfinite, (t, *xy))):
            self.reset()
            return None
        if self.samples and not 0 < t - self.samples[-1][0] <= .5:
            self.reset()
        self.samples.append((t, xy))
        while self.samples and t - self.samples[0][0] > 1.5:
            self.samples.popleft()
        if len(self.samples) < 4:
            return None
        t0, p0 = self.samples[0]
        if t - t0 < .5:
            return None
        # Net displacement, not sum of jittery frame-to-frame distances.
        speed = 3.6 * hypot(xy[0]-p0[0], xy[1]-p0[1]) / (t-t0)
        return round(speed, 1) if isfinite(speed) else None
