"""Bounded developer prototype: local go2rtc only, never automatic startup."""
import argparse
import ctypes
import json
import math
import os
from pathlib import Path
import resource
import signal
import threading
import time
from core import MODELS
from live_core import Sample, LatestFrame, TrackClock, stream_url, reconnect_delay

def setup():
    parent=os.getppid()
    libc=ctypes.CDLL(None,use_errno=True)
    if parent==1 or libc.prctl(1,signal.SIGKILL,0,0,0)!=0 or os.getppid()!=parent:
        raise RuntimeError("Parent-death guard unavailable")
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"): os.environ[k]="2"

def decode(url,mailbox,stop,stats):
    import av
    generation=0
    failures=0
    while not stop.is_set():
        generation+=1
        started=time.monotonic()
        stats["state"]="connecting"
        try:
            # Only loopback RTSP. FFmpeg socket timeouts plus an external
            # production watchdog are required; this prototype has a hard alarm.
            with av.open(url,format="rtsp",mode="r",timeout=(5.,5.),options={"rtsp_transport":"tcp","allowed_media_types":"video","max_delay":"500000"}) as source:
                if not source.streams.video: raise ValueError("No video")
                stream=source.streams.video[0]
                stream.thread_count=2
                for frame in source.decode(stream):
                    if stop.is_set(): return
                    if frame.width*frame.height>8294400 or max(frame.width,frame.height)>4096:
                        raise ValueError("Unsupported resolution")
                    pts=float(frame.pts*frame.time_base) if frame.pts is not None and frame.time_base is not None else None
                    if pts is not None and not math.isfinite(pts): continue
                    stats["state"]="streaming"
                    stats["received"]+=1
                    if not mailbox.put(Sample(frame,time.monotonic(),pts,generation)): return
        except Exception:
            # Never include transport errors which could contain private URLs.
            pass
        mailbox.clear()
        if stop.is_set(): break
        stats["reconnects"]+=1
        stats["state"]="reconnecting"
        failures=1 if time.monotonic()-started>15 else failures+1
        stop.wait(reconnect_delay(failures))

def process(a):
    import numpy as np
    import supervision as sv
    from trackers import ByteTrackTracker
    from detector import load_detector
    detect,_=load_detector(a.model,a.device,a.confidence)
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,lambda *_:stop.set())
    mailbox=LatestFrame()
    clock=TrackClock()
    stats={"state":"starting","received":0,"reconnects":0}
    def trackers():
        return {c:ByteTrackTracker(frame_rate=a.fps,track_activation_threshold=a.confidence) for c in a.classes}
    tr=trackers()
    worker=threading.Thread(target=decode,args=(stream_url(a.stream),mailbox,stop,stats),daemon=True)
    started=time.monotonic();last=0.;last_report=0.;processed=0
    worker.start()
    try:
        while not stop.is_set() and time.monotonic()-started<a.seconds:
            now=time.monotonic()
            if now-last<1/a.fps:
                stop.wait(min(.1,1/a.fps-(now-last)));continue
            sample=mailbox.get(.25)
            now=time.monotonic()
            if sample is None:
                if now-last_report>=1:
                    print(json.dumps({"state":stats["state"],"frames":processed,"dropped":mailbox.dropped,"reconnects":stats["reconnects"],"objects":[],"tracks":[]}),flush=True)
                    last_report=now
                continue
            accepted,reset=clock.observe(sample,now)
            if not accepted: continue
            if reset: tr=trackers()
            last=now
            image=sample.frame.to_ndarray(format="bgr24")
            rows,ms=detect(image)
            rows=[r for r in rows if r["class"] in a.classes]
            tracks=[]
            for label,t in tr.items():
                group=[r for r in rows if r["class"]==label]
                ds=sv.Detections(xyxy=np.asarray([r["box"] for r in group],dtype=np.float32).reshape(-1,4)*np.array([image.shape[1],image.shape[0],image.shape[1],image.shape[0]],dtype=np.float32),confidence=np.asarray([r["confidence"] for r in group],dtype=np.float32),class_id=np.zeros(len(group),dtype=int))
                got=t.update(ds)
                if got.tracker_id is not None:
                    for box,tid in zip(got.xyxy,got.tracker_id):
                        if int(tid)>=0: tracks.append({"class":label,"track_id":int(tid),"epoch":clock.epoch,"box":list(map(float,box/np.array([image.shape[1],image.shape[0],image.shape[1],image.shape[0]])))})
            processed+=1
            last_report=time.monotonic()
            fresh=last_report-sample.received<=clock.max_age
            print(json.dumps({"state":"streaming" if fresh else "stale","source_pts_s":sample.pts,"epoch":clock.epoch,"inference_ms":ms,"frames":processed,"actual_fps":round(processed/max(.001,last_report-started),2),"dropped":mailbox.dropped,"reconnects":stats["reconnects"],"objects":rows if fresh else [],"tracks":tracks if fresh else []},allow_nan=False),flush=True)
    finally:
        stop.set();mailbox.close();worker.join(timeout=6)
        if worker.is_alive(): raise RuntimeError("Decoder did not stop")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stream",required=True,help="Existing local go2rtc alias, not a URL")
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--device",choices=("CPU","GPU"),default="CPU")
    p.add_argument("--confidence",type=float,default=.45)
    p.add_argument("--fps",type=int,default=5)
    p.add_argument("--seconds",type=int,default=60)
    p.add_argument("--classes",nargs="+",choices=("vehicle","person","bike"),default=["vehicle","person","bike"])
    a=p.parse_args()
    stream_url(a.stream)
    if a.model.stem not in MODELS or a.model.suffix!=".xml" or not .1<=a.confidence<=.9 or not 2<=a.fps<=10 or not 1<=a.seconds<=120:
        p.error("Outside prototype limits")
    setup();signal.alarm(a.seconds+45)
    process(a)

if __name__=="__main__":main()
