"""Opt-in local HD face acquisition with bounded, asynchronous sampling.

Never export frames. Only the camera's existing loopback recording restream
is eligible. Matching is a conservative heuristic, not identity verification.
"""
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import threading
import tempfile
import time
from urllib.parse import urlsplit

import cv2
import numpy as np

log = logging.getLogger(__name__)
PATH = Path("/config/av_face_hd.json")
DEFAULT = {"source": "detect", "min_side": 64, "min_sharpness": 35}
STREAM = re.compile(r"[A-Za-z0-9_.-]{1,128}\Z")
MAX_AGE = 1.0
MAX_FRAME_PIXELS = 12_000_000
# Volatile aggregate diagnostics only: no images, object IDs, names or stream URLs.
DIAG = Path("/tmp/av-face-hd-diagnostics.json")
_DIAG_LOCK = threading.Lock()
_DIAG_ROWS = {}
_DIAG_LAST = 0.0

def diagnostic(camera, reason, **numbers):
    global _DIAG_LAST
    with _DIAG_LOCK:
        row = _DIAG_ROWS.setdefault(camera, {"counts": {}})
        row["counts"][reason] = row["counts"].get(reason, 0) + 1
        row["last_reason"] = reason
        row["last_at"] = int(time.time())
        row.update(numbers)
        now = time.monotonic()
        if now - _DIAG_LAST < 2 and reason not in ("accepted","capture_error"):
            return
        _DIAG_LAST = now
        tmp = None
        try:
            fd, tmp = tempfile.mkstemp(prefix=".av-face-diag-", dir=DIAG.parent)
            with os.fdopen(fd,"w") as f:
                json.dump(_DIAG_ROWS,f)
            os.replace(tmp, DIAG)
        except OSError:
            pass
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.unlink(tmp)
                except OSError:
                    pass

def diagnostics():
    try:
        data=json.loads(DIAG.read_text())
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}

def prefs(camera):
    try:
        raw = json.loads(PATH.read_text()).get(camera, {})
        return validate(raw)
    except (OSError, ValueError, TypeError, AttributeError):
        return dict(DEFAULT)

def validate(raw):
    if not isinstance(raw,dict) or set(raw)!=set(DEFAULT):
        raise ValueError("Invalid face settings")
    if raw["source"] not in ("detect","hd"):
        raise ValueError("Invalid source")
    if type(raw["min_side"]) is not int or not 32<=raw["min_side"]<=256:
        raise ValueError("Invalid minimum face size")
    if type(raw["min_sharpness"]) is not int or not 0<=raw["min_sharpness"]<=500:
        raise ValueError("Invalid sharpness")
    return dict(raw)

def recording_stream(camera):
    # Only use a distinct, already-configured record input on local go2rtc.
    try:
        inputs=camera.ffmpeg.inputs
        rec=[i for i in inputs if "record" in i.roles]
        det=[i for i in inputs if "detect" in i.roles]
        if len(rec)!=1 or len(det)!=1 or rec[0].path==det[0].path:
            return None
        u=urlsplit(str(rec[0].path))
        if (u.scheme!="rtsp" or u.hostname not in ("127.0.0.1","localhost") or
            u.port!=8554 or u.username or u.password or u.query or u.fragment):
            return None
        name=u.path.removeprefix("/")
        if not STREAM.fullmatch(name):
            return None
        return name
    except (AttributeError,ValueError,TypeError):
        return None

def quality(crop, settings):
    if crop is None or crop.size==0 or min(crop.shape[:2])<settings["min_side"]:
        return False
    gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray,cv2.CV_64F).var())>=settings["min_sharpness"]

def mapped_person(low, high, box):
    """Match the person ROI at corresponding coordinates; reject shifts and ambiguous geometry."""
    lh,lw=low.shape[:2]; hh,hw=high.shape[:2]
    if min(lh,lw,hh,hw)<=0 or hh*hw>MAX_FRAME_PIXELS:
        return None
    if hw<lw*1.25 or hh<lh*1.25:
        return None
    if abs((hw/hh)/(lw/lh)-1)>0.035:
        return None
    try:
        x1,y1,x2,y2=map(int,box)
    except (ValueError,TypeError):
        return None
    if not (0<=x1<x2<=lw and 0<=y1<y2<=lh) or min(x2-x1,y2-y1)<16:
        return None
    low_roi=low[y1:y2,x1:x2]
    ax,ay,bx,by=round(x1*hw/lw),round(y1*hh/lh),round(x2*hw/lw),round(y2*hh/lh)
    roi=high[ay:by,ax:bx]
    if roi.size==0:
        return None
    a=cv2.cvtColor(low_roi,cv2.COLOR_BGR2GRAY)
    b=cv2.cvtColor(cv2.resize(roi,(x2-x1,y2-y1),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
    if a.std()<10 or b.std()<10:
        return None
    similarity=float(cv2.matchTemplate(a,b,cv2.TM_CCOEFF_NORMED)[0,0])
    if not np.isfinite(similarity) or similarity<0.85:
        return None
    # Compare upper half as well, so static background alone is less persuasive.
    a_top=a[:max(8,a.shape[0]//2)]
    b_top=b[:a_top.shape[0]]
    if min(a_top.std(),b_top.std())<8:
        return None
    sim_top=float(cv2.matchTemplate(a_top,b_top,cv2.TM_CCOEFF_NORMED)[0,0])
    if not np.isfinite(sim_top) or sim_top<0.85:
        return None
    return roi

class Capture:
    """One FFmpeg worker per recognizer, no blocking network calls on recognition thread."""
    def __init__(self):
        self.lock=threading.Lock()
        self.busy=False
        self.last={}
        self.result=None

    def _capture(self,camera,stream,binary,request_id):
        img=None
        started=time.monotonic()
        try:
            p=subprocess.run([binary,"-nostdin","-hide_banner","-loglevel","error",
                "-threads","1","-rtsp_transport","tcp","-timeout","2500000",
                "-protocol_whitelist","rtsp,tcp,rtp","-i","rtsp://127.0.0.1:8554/"+stream,
                "-map","0:v:0","-an","-sn","-dn","-frames:v","1","-threads","1",
                "-c:v","mjpeg","-q:v","2","-f","image2pipe","pipe:1"],
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=4,check=True)
            if 0<len(p.stdout)<=12_000_000:
                frame=cv2.imdecode(np.frombuffer(p.stdout,np.uint8),cv2.IMREAD_COLOR)
                if frame is not None and frame.shape[0]*frame.shape[1]<=MAX_FRAME_PIXELS:
                    img=frame
        except (OSError,subprocess.SubprocessError,cv2.error) as error:
            diagnostic(camera,"capture_error",capture_error=type(error).__name__)
            log.debug("HD face capture unavailable for %s",camera)
        finally:
            with self.lock:
                self.result=(camera,stream,request_id,time.monotonic(),img) if img is not None else None
                self.busy=False
            diagnostic(camera,"capture_received" if img is not None else "capture_failed",capture_ms=round((time.monotonic()-started)*1000),**({"hd_width":img.shape[1],"hd_height":img.shape[0]} if img is not None else {}))

    def sample(self,camera,stream,binary,request_id):
        now=time.monotonic()
        with self.lock:
            if self.result:
                c,s,rid,ts,img=self.result
                if now-ts>MAX_AGE:
                    self.result=None
                    diagnostic(c,"capture_expired")
                elif (c,s,rid)==(camera,stream,request_id):
                    self.result=None
                    return img
            # A fresh result is reserved for its original tracked object.
            if self.busy or self.result is not None or now-self.last.get(camera,0)<2.0:
                return None
            self.last[camera]=now
            self.busy=True
            diagnostic(camera,"capture_requested")
            try:
                threading.Thread(target=self._capture,args=(camera,stream,binary,request_id),daemon=True).start()
            except RuntimeError:
                self.busy=False
        return None

def unique_face_box(detector, roi, threshold):
    """Redetect one and only one face in the matched high-resolution person crop."""
    if detector is None or roi is None or roi.size==0:
        return None
    h,w=roi.shape[:2]
    scale=min(1.,1080/max(h,w))
    image=roi if scale==1. else cv2.resize(roi,(max(1,round(w*scale)),max(1,round(h*scale))))
    detector.setInputSize((image.shape[1],image.shape[0]))
    result=detector.detect(image)[1]
    if result is None:
        return None
    matches=[row for row in result if float(row[-1])>=threshold]
    if len(matches)!=1:
        return None
    x,y,bw,bh=map(float,matches[0][:4])
    a,b=max(0,int(x/scale)),max(0,int(y/scale))
    c,d=min(w,int((x+bw)/scale)),min(h,int((y+bh)/scale))
    return (a,b,c,d) if a<c and b<d else None

def select_hd(capture, config, camera, obj, frame, detector, settings):
    diagnostic(camera,"person_update")
    timestamp=obj.get("frame_time")
    if isinstance(timestamp,(int,float)) and abs(time.time()-timestamp)>1.5:
        diagnostic(camera,"stale_detection",frame_age_ms=round(abs(time.time()-timestamp)*1000))
        return None
    stream=recording_stream(config.cameras[camera])
    if not stream or not obj.get("box"):
        diagnostic(camera,"stream_or_box_missing")
        return None
    img=capture.sample(camera,stream,config.ffmpeg.ffmpeg_path,str(obj["id"]))
    if img is None:
        return None
    try:
        low=cv2.cvtColor(frame,cv2.COLOR_YUV2BGR_I420)
        roi=mapped_person(low,img,obj["box"])
        if roi is None:
            diagnostic(camera,"person_region_mismatch",detect_width=low.shape[1],detect_height=low.shape[0])
            return None
        if detector is None:
            diagnostic(camera,"detector_not_ready")
            return None
        box=unique_face_box(detector,roi,config.face_recognition.detection_threshold)
        if box is None:
            diagnostic(camera,"no_unique_face")
            return None
        a,b,c,d=box
        face=roi[b:d,a:c]
        if not quality(face,settings):
            diagnostic(camera,"quality_rejected",face_width=face.shape[1],face_height=face.shape[0])
            return None
        # Independently corroborate the actual face region in the detection frame.
        # This is a geometric/appearance check, not a second identity classifier.
        x1,y1,x2,y2=map(int,obj["box"])
        low_roi=low[y1:y2,x1:x2]
        lh,lw=low_roi.shape[:2]; hh,hw=roi.shape[:2]
        ax,ay,bx,by=round(a*lw/hw),round(b*lh/hh),round(c*lw/hw),round(d*lh/hh)
        reference=low_roi[ay:by,ax:bx]
        if min(reference.shape[:2])<12:
            diagnostic(camera,"reference_too_small")
            return None
        gray=cv2.cvtColor(reference,cv2.COLOR_BGR2GRAY)
        match=cv2.cvtColor(cv2.resize(face,(reference.shape[1],reference.shape[0]),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        if min(gray.std(),match.std())<8:
            diagnostic(camera,"reference_low_contrast")
            return None
        score=float(cv2.matchTemplate(gray,match,cv2.TM_CCOEFF_NORMED)[0,0])
        if not np.isfinite(score) or score<0.80:
            diagnostic(camera,"face_region_mismatch")
            return None
        diagnostic(camera,"accepted",face_width=face.shape[1],face_height=face.shape[0])
        return face
    except (cv2.error,ValueError,TypeError) as error:
        diagnostic(camera,"processing_error",processing_error=type(error).__name__)
        return None
