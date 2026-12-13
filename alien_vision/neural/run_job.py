"""One bounded local job. No network inputs or user-controlled paths."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import resource
import signal
import time

def limits():
    # Parent death stops an orphaned inference process; verify race after prctl.
    parent = os.getppid()
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or parent == 1 or os.getppid() != parent:
        raise RuntimeError("Cannot establish parent death guard")
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_CPU, (150,160))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8*1024*1024,8*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    signal.alarm(175)
    for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[key]="2"
    os.environ["MPLBACKEND"]="Agg"

def process(a):
    import av
    import cv2
    import numpy as np
    import supervision as sv
    from PIL import Image
    from trackers import ByteTrackTracker
    from detector import load_detector
    start=time.monotonic()
    try:detect, labels = load_detector(a.model, a.device, a.confidence)
    except Exception:
        save_error(a,'model_init');raise
    initialization_ms=round((time.monotonic()-start)*1000,2)
    results=[]
    repeated=[]
    def filtered(image,t,trackers=None,epoch=0):
        try:rows,ms=detect(image)
        except Exception:
            save_error(a,'inference');raise
        rows=[r for r in rows if r["class"] in a.classes]
        tracks=[]
        if trackers is not None:
            h,w=image.shape[:2]
            for label,tr in trackers.items():
                group=[r for r in rows if r["class"]==label]
                boxes=np.asarray([r["box"] for r in group],dtype=np.float32).reshape(-1,4)
                boxes*=np.array([w,h,w,h],dtype=np.float32)
                ds=sv.Detections(xyxy=boxes,confidence=np.asarray([r["confidence"] for r in group],dtype=np.float32),class_id=np.zeros(len(group),dtype=int))
                got=tr.update(ds)
                if got.tracker_id is None:
                    continue
                for box,tid in zip(got.xyxy,got.tracker_id):
                    if int(tid)<0:
                        continue
                    tracks.append({"class":label,"track_id":int(tid),"epoch":epoch,"box":list(map(float,box/np.array([w,h,w,h])))})
        results.append({"t_s":round(t,4),"inference_ms":ms,"objects":rows,"tracks":tracks})
    if a.kind=="snapshot":
        Image.MAX_IMAGE_PIXELS=8294400
        with Image.open(a.input,formats=["JPEG"]) as image:
            if image.width*image.height>8294400 or max(image.size)>4096:
                raise ValueError("Image too large")
            bgr=cv2.cvtColor(np.array(image.convert("RGB")),cv2.COLOR_RGB2BGR)
        filtered(bgr,0.)
        if getattr(a,'benchmark',False):
            for i in range(12):
                try:_,ms=detect(bgr)
                except Exception:
                    save_error(a,'inference');raise
                repeated.append(ms)
    else:
        def make_trackers():
            return {c:ByteTrackTracker(frame_rate=a.fps,track_activation_threshold=a.confidence) for c in a.classes}
        trackers=make_trackers()
        epoch=0
        with av.open(str(a.input),format="mov",mode="r",options={"protocol_whitelist":"file","enable_drefs":"0"}) as source:
            if len(source.streams.video)!=1:
                raise ValueError("Expected one video stream")
            stream=source.streams.video[0]
            stream.thread_count=2
            if stream.codec_context.width*stream.codec_context.height>8294400 or max(stream.codec_context.width,stream.codec_context.height)>4096:
                raise ValueError("Video too large")
            origin=last=None
            for frame in source.decode(stream):
                if time.monotonic()-start>160:
                    raise TimeoutError("Inference timeout")
                if frame.pts is None or frame.time_base is None:
                    continue
                t=float(frame.pts*frame.time_base)
                if origin is None: origin=t
                t-=origin
                if t>30 or len(results)>=300: break
                if last is not None and t<last:
                    raise ValueError("Nonmonotonic source timestamps")
                if last is not None and t-last<1/a.fps-1e-6: continue
                if last is not None and t-last>.75:
                    trackers=make_trackers();epoch+=1
                last=t
                if frame.width*frame.height>8294400 or max(frame.width,frame.height)>4096:
                    raise ValueError("Video frame too large")
                filtered(frame.to_ndarray(format="bgr24"),t,trackers,epoch)
    if not results: raise ValueError("No decodable frames")
    ids={(r["class"],r["epoch"],r["track_id"]) for f in results for r in f["tracks"]}
    times=repeated or [f['inference_ms'] for f in results[1:]]
    summary={"kind":a.kind,"model":a.model.stem,"device":a.device,"frames":len(results),
             "mean_inference_ms":round(sum(f["inference_ms"] for f in results)/len(results),2),
             "wall_seconds":round(time.monotonic()-start,2),"observed_tracks":len(ids),
             "initialization_ms":initialization_ms,"first_inference_ms":results[0]["inference_ms"],
             "steady_samples":len(times),"steady_p50_ms":round(float(np.percentile(times,50)),2) if times else None,
             "steady_p95_ms":round(float(np.percentile(times,95)),2) if times else None,
             "note":"Experimental detections; not a measured precision or vehicle count."}
    a.output.write_text(json.dumps({"summary":summary,"frames":results},allow_nan=False),encoding="utf-8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--error-file",type=Path)
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--kind",choices=("snapshot","video"),required=True)
    p.add_argument("--device",choices=("CPU","GPU"),required=True)
    p.add_argument("--confidence",type=float,required=True)
    p.add_argument("--fps",type=int,required=True)
    p.add_argument("--classes",nargs="+",required=True)
    p.add_argument("--benchmark",action="store_true")
    a=p.parse_args()
    if a.benchmark and a.kind!="snapshot": p.error("Benchmark requires a snapshot")
    if not .1<=a.confidence<=.9 or not 2<=a.fps<=10:
        p.error("Outside bounds")
    from coco_model import NAME,EXPOSED
    from rfdetr_model import NAME as RF_NAME
    allowed=set(EXPOSED if a.model.stem in (NAME,RF_NAME) else ("person","vehicle","bike"))
    if not a.classes or not set(a.classes)<=allowed or len(set(a.classes))!=len(a.classes):p.error("Unsupported classes")
    limits()
    try:process(a)
    except Exception:
        if a.error_file and not a.error_file.exists():save_error(a,'media')
        raise

def save_error(a,code):
    p=getattr(a,'error_file',None)
    if p is not None:p.write_text(json.dumps({'code':code}))

if __name__=="__main__":
    main()
