"""Shared local OpenVINO detector and normalized Supervision outputs."""
from pathlib import Path
import time
from core import MODELS, parse_ssd
from provision import MANIFEST, verify

def load_detector(model_path, device, confidence):
    import cv2
    import numpy as np
    import openvino as ov
    import supervision as sv
    model_path = Path(model_path)
    from coco_model import NAME,load
    if model_path.stem==NAME: return load(model_path,device,confidence)
    from rfdetr_model import NAME as RF_NAME,load as rf_load
    if model_path.stem==RF_NAME:return rf_load(model_path,device,confidence)
    size, labels = MODELS[model_path.stem]
    weights = model_path.with_suffix(".bin")
    for spec in MANIFEST[model_path.stem]:
        if not verify(model_path.parent / spec["file"], spec):
            raise ValueError("Model missing or unverified")
    runtime = ov.Core()
    if device not in runtime.available_devices:
        raise ValueError("Requested device unavailable")
    model = runtime.read_model(str(model_path), str(weights))
    if len(model.inputs) != 1 or len(model.outputs) != 1 or list(model.input(0).shape) != [1,3,size,size]:
        raise ValueError("Unexpected model input")
    dtype = model.input(0).element_type.to_dtype()
    settings = {"PERFORMANCE_HINT":"LATENCY","NUM_STREAMS":"1"}
    if device == "CPU":
        settings["INFERENCE_NUM_THREADS"] = "2"
    compiled = runtime.compile_model(model, device, settings)
    cv2.setNumThreads(1)
    def detect(bgr):
        h,w = bgr.shape[:2]
        if not (1 <= w <= 4096 and 1 <= h <= 4096 and w*h <= 8294400):
            raise ValueError("Image too large")
        tensor = cv2.resize(bgr,(size,size)).transpose(2,0,1)[None].astype(dtype)
        started = time.monotonic()
        raw = compiled([np.ascontiguousarray(tensor)])[compiled.output(0)]
        ms = (time.monotonic()-started)*1000
        if raw.ndim != 4 or raw.shape[:2] != (1,1) or raw.shape[-1] != 7:
            raise ValueError("Unexpected SSD output")
        rows = parse_ssd(raw.reshape(-1,7), labels, confidence)
        det = sv.Detections(
            xyxy=np.asarray([b for _,_,b in rows],dtype=np.float32).reshape(-1,4),
            confidence=np.asarray([s for _,s,_ in rows],dtype=np.float32),
            class_id=np.asarray([next(k for k,v in labels.items() if v==c) for c,_,_ in rows],dtype=int))
        if len(det):
            det = det.with_nms(threshold=.6)
        result = [{"class":labels[int(c)],"confidence":float(s),"box":list(map(float,b))}
                  for b,s,c in zip(det.xyxy,det.confidence,det.class_id)]
        return result, round(ms,2)
    return detect, labels
