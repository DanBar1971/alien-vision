"""Bounded developer prototype: local go2rtc only, never automatic startup."""
import argparse
import base64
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
                    stats["last_received"]=time.monotonic()
                    if not mailbox.put(Sample(frame,time.monotonic(),pts,generation)): return
        except Exception:
            # Never include transport errors which could contain private URLs.
            stats["decoder_errors"]+=1
        mailbox.clear()
        if stop.is_set(): break
        stats["reconnects"]+=1
        stats["state"]="reconnecting"
        failures=1 if time.monotonic()-started>15 else failures+1
        stop.wait(reconnect_delay(failures))

def process(a):
    import cv2
    import numpy as np
    import supervision as sv
    from trackers import ByteTrackTracker
    from detector import load_detector
    init=time.monotonic()
    try:detect,_=load_detector(a.model,a.device,a.confidence)
    except Exception:
        save_error(a,'model_init');raise
    initialization_ms=round((time.monotonic()-init)*1000,2)
    from collections import deque
    latency=deque(maxlen=150);recent=deque(maxlen=150);first_ms=None
    cpu_start=time.process_time();wall_start=time.monotonic()
    stop=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,lambda *_:stop.set())
    mailbox=LatestFrame()
    clock=TrackClock()
    stats={"state":"starting","received":0,"reconnects":0,"decoder_errors":0,"last_received":None}
    def trackers():
        return {c:ByteTrackTracker(frame_rate=a.fps,track_activation_threshold=a.confidence) for c in a.classes}
    tr=trackers()
    worker=threading.Thread(target=decode,args=(stream_url(a.stream),mailbox,stop,stats),daemon=True)
    started=time.monotonic();last=0.;last_report=0.;processed=0;last_preview=0.;last_fresh=started
    worker.start()
    stall_started=None;stall_count=0;stall_seconds=0.;stale_frames=0
    def health(now):
        return {"decoder_errors":stats["decoder_errors"],"stall_count":stall_count,"stall_seconds":round(stall_seconds+(now-stall_started if stall_started is not None else 0),2),"seconds_since_frame":round(max(0,now-(stats["last_received"] or started)),2),"session_fps":round(processed/max(.001,now-started),2),"stale_frames":stale_frames}
    try:
        while not stop.is_set() and time.monotonic()-started<a.seconds:
            now=time.monotonic()
            if now-last<1/a.fps:
                stop.wait(min(.1,1/a.fps-(now-last)));continue
            sample=mailbox.get(.25)
            now=time.monotonic()
            gap=now-(stats["last_received"] or started)
            if gap>=2 and stall_started is None:stall_started=now;stall_count+=1
            elif gap<2 and stall_started is not None:stall_seconds+=now-stall_started;stall_started=None
            if now-last_fresh>35:
                save_error(a,"no_frames");raise RuntimeError("No fresh stream frames for 35 seconds")
            if sample is None:
                if now-last_report>=1:
                    print(json.dumps({"state":stats["state"] if stats["state"]!="streaming" else "waiting","actual_fps":0,**health(now),"frames":processed,"received_frames":stats["received"],"dropped":mailbox.dropped,"reconnects":stats["reconnects"],"objects":[],"tracks":[]}),flush=True)
                    last_report=now
                continue
            accepted,reset=clock.observe(sample,now)
            if not accepted: stale_frames+=1;continue
            if reset: tr=trackers()
            last=now
            image=sample.frame.to_ndarray(format="bgr24")
            try:rows,ms=detect(image)
            except Exception:
                save_error(a,'inference');raise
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
            if first_ms is None:first_ms=ms
            else:latency.append(ms)
            recent.append(last_report)
            while recent and last_report-recent[0]>10:recent.popleft()
            measured_fps=round((len(recent)-1)/max(.001,recent[-1]-recent[0]),2) if len(recent)>1 else None
            fresh=last_report-sample.received<=clock.max_age
            result={"state":"streaming" if fresh else "stale",**health(last_report),"source_pts_s":sample.pts,"epoch":clock.epoch,"inference_ms":ms,"frames":processed,"actual_fps":measured_fps,"initialization_ms":initialization_ms,"first_inference_ms":first_ms,"steady_p50_ms":round(float(np.percentile(latency,50)),2) if latency else None,"steady_p95_ms":round(float(np.percentile(latency,95)),2) if latency else None,"worker_cpu_percent":round(100*(time.process_time()-cpu_start)/max(.001,last_report-wall_start),1),"peak_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),"received_frames":stats["received"],"dropped":mailbox.dropped,"reconnects":stats["reconnects"],"objects":rows if fresh else [],"tracks":tracks if fresh else []}
            if fresh:last_fresh=last_report
            if fresh and last_report-last_preview>=.5:
                h,w=image.shape[:2];scale=min(1.,720/max(w,h))
                preview=cv2.resize(image,(max(1,round(w*scale)),max(1,round(h*scale))))
                ok,jpg=cv2.imencode(".jpg",preview,[cv2.IMWRITE_JPEG_QUALITY,75])
                if ok and jpg.nbytes<=200000:
                    result["jpeg"]=base64.b64encode(jpg.tobytes()).decode("ascii")
                    result["preview_received"]=sample.received
                    last_preview=last_report
            print(json.dumps(result,allow_nan=False,separators=(",",":")),flush=True)
        if processed==0 and not stop.is_set():save_error(a,"no_frames");raise RuntimeError("No decoded frames")
    finally:
        stop.set();mailbox.close();worker.join(timeout=6)
        if worker.is_alive(): raise RuntimeError("Decoder did not stop")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--error-file",type=Path)
    p.add_argument("--stream",required=True,help="Existing local go2rtc alias, not a URL")
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--device",choices=("CPU","GPU"),default="CPU")
    p.add_argument("--confidence",type=float,default=.45)
    p.add_argument("--fps",type=int,default=5)
    p.add_argument("--seconds",type=int,default=60)
    p.add_argument("--classes",nargs="+",default=["vehicle","person","bike"])
    a=p.parse_args()
    stream_url(a.stream)
    from coco_model import NAME,EXPOSED
    from rfdetr_model import NAME as RF_NAME
    allowed=set(EXPOSED if a.model.stem in (NAME,RF_NAME) else ("vehicle","person","bike"))
    valid_model=(a.model.stem in MODELS and a.model.suffix==".xml") or (a.model.stem in (NAME,RF_NAME) and a.model.suffix==".onnx")
    if not valid_model or not set(a.classes)<=allowed or not a.classes or len(set(a.classes))!=len(a.classes) or not .1<=a.confidence<=.9 or not 2<=a.fps<=10 or not 1<=a.seconds<=1800:
        p.error("Outside prototype limits")
    setup();signal.alarm(a.seconds+45)
    process(a)

def save_error(a,code):
    p=getattr(a,"error_file",None)
    if p is not None:p.write_text(json.dumps({"code":code}))

if __name__=="__main__":main()
