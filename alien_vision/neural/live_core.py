"""Pure live pipeline primitives; no camera or network access."""
from dataclasses import dataclass
import math
import re
import threading
import time

def stream_url(name):
    """Only configured aliases should reach this function; no arbitrary URLs."""
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",name):
        raise ValueError("Invalid local stream alias")
    return "rtsp://127.0.0.1:8554/"+name

@dataclass(frozen=True)
class Sample:
    frame: object
    received: float
    pts: float | None
    generation: int

class LatestFrame:
    """One pending frame. Producer never waits for inference."""
    def __init__(self):
        self._cv=threading.Condition()
        self._item=None
        self.closed=False
        self.dropped=0
    def put(self,item):
        with self._cv:
            if self.closed: return False
            if self._item is not None: self.dropped+=1
            self._item=item
            self._cv.notify()
            return True
    def get(self,timeout):
        with self._cv:
            self._cv.wait_for(lambda:self.closed or self._item is not None,timeout)
            item,self._item=self._item,None
            return item
    def clear(self):
        with self._cv:
            if self._item is not None: self.dropped+=1
            self._item=None
    def close(self):
        with self._cv:
            self.closed=True
            self._item=None
            self._cv.notify_all()

class TrackClock:
    """Reject stale observations; reset identities on source discontinuities."""
    def __init__(self,max_age=1.5,max_gap=2.0):
        self.max_age=max_age
        self.max_gap=max_gap
        self.last=None
        self.epoch=0
    def observe(self,sample,now):
        if not math.isfinite(now) or not math.isfinite(sample.received) or not 0<=now-sample.received<=self.max_age:
            return False,False
        if sample.pts is not None and not math.isfinite(sample.pts):
            return False,False
        old=self.last
        if old is not None and sample.generation<old.generation:
            return False,False
        reset=old is None or sample.generation!=old.generation
        if old is not None and not reset:
            if sample.received<=old.received: return False,False
            reset=sample.received-old.received>self.max_gap
            if old.pts is None or sample.pts is None:
                # Missing PTS is acceptable for detection, not metric speed.
                reset=reset or (old.pts is None)!=(sample.pts is None)
            else:
                reset=reset or not 0<sample.pts-old.pts<=self.max_gap
        if reset: self.epoch+=1
        self.last=sample
        return True,reset

def reconnect_delay(failures):
    return min(15., .5*2**min(max(0,failures-1),5))
