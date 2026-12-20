"""One bounded local job. No network inputs or user-controlled paths."""
import argparse
import ctypes
import json
import math
import os
from pathlib import Path
import resource
import signal
import time

MAX_SAMPLES = 300


class VideoRangeError(ValueError):
    """The requested span cannot be sampled reliably."""


def video_window(duration: float, fps: int, start: float = 0, end: float | None = None) -> dict:
    """Plan a bounded sample across the requested extent, in source seconds."""
    finish = duration if end is None else end
    if not all(math.isfinite(x) for x in (duration, start, finish, fps)):
        raise VideoRangeError("Invalid timeline")
    if not 0 <= start < finish <= duration + 0.001 or start >= duration or not 2 <= fps <= 10:
        raise VideoRangeError("Outside video")
    finish = min(finish, duration)
    span = finish - start
    rate = min(float(fps), MAX_SAMPLES / span)
    return {
        "mode": "full" if start == 0 and end is None else "interval",
        "video_duration_s": round(duration, 6),
        "start_s": start,
        "end_s": finish,
        "requested_fps": fps,
        "sample_fps": rate,
        "sample_limit": MAX_SAMPLES,
    }


def sample_video(frames, window: dict, started: float, origin: float | None = None):
    """Select by source PTS. Keep original times for overlays and speed estimates."""
    begin, finish = window["start_s"], window["end_s"]
    rate = window["sample_fps"]
    previous = last_sample = None
    count = 0
    next_slot = 0
    largest_gap = 0.0
    for frame in frames:
        if time.monotonic() - started > 160:
            raise TimeoutError("Inference timeout")
        if frame.pts is None or frame.time_base is None:
            continue
        stamp = float(frame.pts * frame.time_base)
        if origin is None:
            origin = stamp
        t = stamp - origin
        if not math.isfinite(t) or (previous is not None and t < previous):
            raise VideoRangeError("Invalid presentation times")
        previous = t
        if t >= finish - 1e-7:
            break
        if t < begin - 1e-7:
            continue
        # Pick the first frame of each time slot rather than accumulating
        # rounding drift when camera FPS is not divisible by requested FPS.
        slot = math.floor((t - begin) * rate + 1e-6)
        if slot < next_slot or slot >= MAX_SAMPLES:
            continue
        next_slot = slot + 1
        count += 1
        if last_sample is not None:
            largest_gap = max(largest_gap, t - last_sample)
        last_sample = t
        if count == 1:
            window["first_t_s"] = round(t, 4)
        yield t, frame
    if last_sample is None:
        raise VideoRangeError("Empty interval")
    window["last_t_s"] = round(last_sample, 4)
    window["samples"] = count
    window["largest_gap_s"] = round(largest_gap, 4)
    window["coverage_complete"] = (
        window["first_t_s"] - begin <= max(0.75, 1 / rate)
        and largest_gap <= max(0.75, 1 / rate + 0.25)
        and finish - last_sample <= max(0.75, 1 / rate + 0.25)
    )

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
        epoch=0
        with av.open(str(a.input),format="mov",mode="r",options={"protocol_whitelist":"file","enable_drefs":"0"}) as source:
            if len(source.streams.video)!=1:
                raise ValueError("Expected one video stream")
            stream=source.streams.video[0]
            stream.thread_count=2
            if stream.codec_context.width*stream.codec_context.height>8294400 or max(stream.codec_context.width,stream.codec_context.height)>4096:
                raise ValueError("Video too large")
            duration = (float(stream.duration * stream.time_base) if stream.duration
                        else (source.duration or 0) / av.time_base)
            window = video_window(duration, a.fps, getattr(a, "start_s", 0), getattr(a, "end_s", None))
            tracking_rate = max(1, round(window["sample_fps"]))
            def make_trackers():
                return {c:ByteTrackTracker(frame_rate=tracking_rate,track_activation_threshold=a.confidence) for c in a.classes}
            trackers = make_trackers()
            origin = None
            if window["start_s"] and stream.start_time is not None:
                origin = float(stream.start_time * stream.time_base)
                source.seek(stream.start_time + int(window["start_s"] / stream.time_base),
                            stream=stream, backward=True, any_frame=False)
            last=None
            for t,frame in sample_video(source.decode(stream), window, start, origin):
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
    if a.kind == "video":
        summary["window"] = window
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
    p.add_argument("--start-s",type=float,default=0)
    p.add_argument("--end-s",type=float)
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
    except VideoRangeError:
        save_error(a,"video_range")
        raise
    except TimeoutError:
        save_error(a,"timeout")
        raise
    except Exception:
        if a.error_file and not a.error_file.exists():save_error(a,'media')
        raise

def save_error(a,code):
    p=getattr(a,'error_file',None)
    if p is not None:p.write_text(json.dumps({'code':code}))

if __name__=="__main__":
    main()
