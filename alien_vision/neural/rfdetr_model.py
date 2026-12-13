"""Pinned RF-DETR Nano ONNX community export. No torch or cloud inference.

The graph and its preprocessing contract must pass the release checks before
exposing this candidate. See NOTICE.rfdetr-model for provenance.
"""
import hashlib
import json
import math
from pathlib import Path
import urllib.request

from coco_model import LABELS, EXPOSED

NAME="rf-detr-nano-coco"
FILE=NAME+".onnx"
REVISION="eae21cee0687a91bcf9fa071605c48d7705d2d91"
BASE="https://huggingface.co/onnx-community/rfdetr_nano-ONNX/resolve/"+REVISION+"/"
SHA256="9cbac6b11ce34a03034e4d5a24cfac5f18632fd6761d1311dd640232088d7fee"
MAX_BYTES=120*1024*1024
SIZE=384
CLASS_COUNT=91
TOP_K=300

def verified(path):
    if not path.is_file() or not 1<=path.stat().st_size<=MAX_BYTES:return False
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()==SHA256

def read_metadata(name):
    with urllib.request.urlopen(BASE+name,timeout=30) as r:
        if not r.geturl().startswith("https://"):raise ValueError("Non-TLS metadata redirect")
        raw=r.read(128*1024+1)
    if len(raw)>128*1024:raise ValueError("Oversized metadata")
    return json.loads(raw)

def check_metadata(config,processor):
    # COCO uses sparse category IDs, including background ID 0. Check the
    # actual immutable export configuration: 80 named categories distributed
    # across IDs 1..90 (the metadata omits unused indices and background).
    labels=config.get("id2label")
    if not isinstance(labels,dict) or len(labels)!=80 or not all(k.isdecimal() and 1<=int(k)<CLASS_COUNT for k in labels):
        raise ValueError("Unexpected RF-DETR class table: "+json.dumps(labels,sort_keys=True))
    for k,v in LABELS.items():
        expected="bicycle" if v=="bike" else v.replace("_"," ")
        if labels.get(str(k))!=expected:raise ValueError("RF-DETR label mismatch: "+str(k))
    if processor.get("size")!={"height":SIZE,"width":SIZE} or processor.get("do_normalize") is not False or processor.get("do_rescale") is not True or processor.get("do_pad") is not False or processor.get("do_resize") is not True or not math.isclose(processor.get("rescale_factor",0),1/255,rel_tol=1e-8):
        raise ValueError("Unexpected RF-DETR preprocessing contract: "+json.dumps(processor,sort_keys=True))

def provision(root):
    root.mkdir(parents=True,exist_ok=True)
    check_metadata(read_metadata("config.json"),read_metadata("preprocessor_config.json"))
    path=root/FILE
    if verified(path):return
    tmp=path.with_suffix(".part")
    try:
        with urllib.request.urlopen(BASE+"onnx/model.onnx",timeout=60) as r,tmp.open("wb") as out:
            if not r.geturl().startswith("https://"):raise ValueError("Non-TLS model redirect")
            total=0
            while True:
                chunk=r.read(65536)
                if not chunk:break
                total+=len(chunk)
                if total>MAX_BYTES:raise ValueError("Oversized RF-DETR model")
                out.write(chunk)
        if not verified(tmp):raise ValueError("RF-DETR artifact hash mismatch")
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)

def parse_outputs(boxes,logits,threshold):
    import numpy as np
    boxes=np.asarray(boxes);logits=np.asarray(logits)
    if boxes.ndim!=3 or boxes.shape[0]!=1 or boxes.shape[2]!=4 or logits.shape!=(1,boxes.shape[1],CLASS_COUNT) or not 1<=boxes.shape[1]<=1000:
        raise ValueError("Unexpected RF-DETR output shapes")
    logits=logits[0].astype(np.float32)
    # Focal-loss class logits: rank all query/class pairs, then select the
    # supported subset. Never use a contiguous 80-class COCO remapping.
    valid=np.isfinite(logits)
    scores=np.where(valid,1/(1+np.exp(-np.clip(logits,-80,80))),-1.)
    flat=scores.reshape(-1)
    order=np.argsort(-flat,kind="stable")[:TOP_K]
    result=[]
    for i in order:
        q,c=divmod(int(i),CLASS_COUNT)
        score=float(flat[i])
        if c not in LABELS or not threshold<=score<=1:continue
        x,y,w,h=map(float,boxes[0,q])
        if not all(map(math.isfinite,(x,y,w,h))) or w<=0 or h<=0:continue
        box=[max(0.,min(1.,v)) for v in (x-w/2,y-h/2,x+w/2,y+h/2)]
        if box[2]>box[0] and box[3]>box[1]:
            result.append({"class":LABELS[c],"confidence":score,"box":box})
    return result

def load(path,device,confidence):
    import time
    import cv2
    import numpy as np
    import openvino as ov
    from PIL import Image
    if not verified(path):raise ValueError("Unverified RF-DETR model")
    runtime=ov.Core()
    if device not in runtime.available_devices:raise ValueError("Requested device unavailable")
    model=runtime.read_model(str(path))
    inputs={}
    for port in model.inputs:
        names=port.get_names()
        found=names & {"pixel_values","pixel_mask"}
        if len(found)!=1:raise ValueError("Unexpected RF-DETR input")
        name=next(iter(found))
        if name in inputs:raise ValueError("Duplicate RF-DETR input")
        inputs[name]=port
    if "pixel_values" not in inputs:raise ValueError("Missing RF-DETR pixels")
    model.reshape({port:[1,3,SIZE,SIZE] if name=="pixel_values" else [1,SIZE,SIZE] for name,port in inputs.items()})
    settings={"PERFORMANCE_HINT":"LATENCY","NUM_STREAMS":"1"}
    if device=="CPU":
        settings["INFERENCE_NUM_THREADS"]="2"
        # Compare with the pinned FP32 ONNX reference; avoid implicit BF16 inference.
        settings["INFERENCE_PRECISION_HINT"]="f32"
    compiled=runtime.compile_model(model,device,settings)
    ports={}
    for name in ("logits","pred_boxes"):
        choices=[port for port in compiled.outputs if name in port.get_names()]
        if len(choices)!=1:raise ValueError("Unexpected RF-DETR output "+name)
        ports[name]=choices[0]
    pixel=compiled.input("pixel_values")
    if pixel.element_type.to_dtype() not in (np.float32,np.float16):raise ValueError("Unexpected RF-DETR image dtype")
    mask=compiled.input("pixel_mask") if "pixel_mask" in inputs else None
    cv2.setNumThreads(1)
    def detect(bgr):
        h,w=bgr.shape[:2]
        if not 1<=w<=4096 or not 1<=h<=4096 or w*h>8294400:raise ValueError("Image too large")
        # Match the export processor resample=2 (Pillow bilinear), including downsampling.
        rgb=np.asarray(Image.fromarray(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)).resize((SIZE,SIZE),Image.Resampling.BILINEAR))
        tensor=np.ascontiguousarray((rgb.astype(np.float32)/255).transpose(2,0,1)[None].astype(pixel.element_type.to_dtype()))
        values={pixel:tensor}
        if mask is not None:values[mask]=np.ones((1,SIZE,SIZE),dtype=mask.element_type.to_dtype())
        tick=time.monotonic();raw=compiled(values);ms=(time.monotonic()-tick)*1000
        return parse_outputs(raw[ports["pred_boxes"]],raw[ports["logits"]],confidence),round(ms,2)
    return detect,LABELS

if __name__=="__main__":
    import sys
    provision(Path(sys.argv[1]))
