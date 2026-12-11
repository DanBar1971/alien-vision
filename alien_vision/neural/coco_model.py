"""Pinned ONNX Model Zoo SSD MobileNet V1, COCO sparse category IDs."""
import hashlib
from pathlib import Path
import math
import urllib.request

NAME="ssd-mobilenet-v1-coco"
FILE=NAME+".onnx"
URL="https://huggingface.co/onnxmodelzoo/ssd_mobilenet_v1_12/resolve/main/ssd_mobilenet_v1_12.onnx"
SHA256="b8fba5e404077d4048d27fcd1667e85e27e192eb9bf51e696c46a3acd7d21058"
SIZE=29461455
# COCO category IDs are sparse, not zero-based contiguous YOLO indices.
LABELS={1:"person",2:"bike",3:"car",4:"motorcycle",5:"airplane",6:"bus",7:"train",8:"truck",9:"boat",10:"traffic_light",11:"fire_hydrant",13:"stop_sign",14:"parking_meter",15:"bench",16:"bird",17:"cat",18:"dog",19:"horse",20:"sheep",21:"cow",22:"elephant",23:"bear",24:"zebra",25:"giraffe",27:"backpack",28:"umbrella",31:"handbag",32:"tie",33:"suitcase",34:"frisbee",35:"skis",36:"snowboard",37:"sports_ball",38:"kite",39:"baseball_bat",40:"baseball_glove",41:"skateboard",42:"surfboard",43:"tennis_racket",44:"bottle",46:"wine_glass",47:"cup",48:"fork",49:"knife",50:"spoon",51:"bowl",52:"banana",53:"apple",54:"sandwich",55:"orange",56:"broccoli",57:"carrot",58:"hot_dog",59:"pizza",60:"donut",61:"cake",62:"chair",63:"couch",64:"potted_plant",65:"bed",67:"dining_table",70:"toilet",72:"tv",73:"laptop",74:"mouse",75:"remote",76:"keyboard",77:"cell_phone",78:"microwave",79:"oven",80:"toaster",81:"sink",82:"refrigerator",84:"book",85:"clock",86:"vase",87:"scissors",88:"teddy_bear",89:"hair_drier",90:"toothbrush"}
# Expose the useful surveillance categories only, not the full COCO list.
EXPOSED=("person","bike","car","motorcycle","bus","truck","bird","cat","dog","horse","sheep","cow","umbrella","backpack","suitcase","boat","train")
LABELS={k:v for k,v in LABELS.items() if v in EXPOSED}

def verified(path):
    if not path.is_file() or path.stat().st_size!=SIZE: return False
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()==SHA256

def provision(root):
    root.mkdir(parents=True,exist_ok=True)
    path=root/FILE
    if verified(path):return
    tmp=path.with_suffix(".part")
    try:
        # Hugging Face may redirect to its artifact CDN; content is pinned by
        # exact size and SHA256. No account/token, no requests during inference.
        with urllib.request.urlopen(URL,timeout=60) as r,tmp.open("wb") as out:
            if not r.geturl().startswith("https://"):raise ValueError("Non-TLS artifact redirect")
            left=SIZE
            while left:
                chunk=r.read(min(left,65536))
                if not chunk:raise ValueError("Truncated model")
                out.write(chunk);left-=len(chunk)
            if r.read(1):raise ValueError("Oversized model")
        if not verified(tmp):raise ValueError("COCO artifact hash mismatch")
        tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)

def parse_outputs(boxes,scores,classes,count,threshold):
    result=[]
    if not math.isfinite(float(count)):raise ValueError("Invalid detection count")
    for box,score,cls in zip(boxes[:max(0,int(count))],scores,classes):
        score,cls=float(score),float(cls)
        if not math.isfinite(cls) or not math.isfinite(score) or cls!=int(cls) or int(cls) not in LABELS or not threshold<=score<=1:continue
        y1,x1,y2,x2=map(float,box)
        if not all(map(math.isfinite,(x1,y1,x2,y2))):continue
        b=[max(0.,min(1.,x)) for x in (x1,y1,x2,y2)]
        if b[2]>b[0] and b[3]>b[1]:result.append({"class":LABELS[int(cls)],"confidence":score,"box":b})
    return result

def load(path,device,confidence):
    import time
    import cv2
    import numpy as np
    import openvino as ov
    if not verified(path):raise ValueError("Unverified COCO model")
    runtime=ov.Core()
    if device not in runtime.available_devices:raise ValueError("Requested device unavailable")
    model=runtime.read_model(str(path))
    if len(model.inputs)!=1:raise ValueError("Unexpected COCO inputs")
    model.reshape({model.input(0):[1,300,300,3]})
    settings={"PERFORMANCE_HINT":"LATENCY","NUM_STREAMS":"1"}
    if device=="CPU":settings["INFERENCE_NUM_THREADS"]="2"
    compiled=runtime.compile_model(model,device,settings)
    # Resolve exact semantic names with or without the TensorFlow :0 suffix.
    ports={}
    for name in ("detection_boxes","detection_scores","detection_classes","num_detections"):
        candidates=[p for p in compiled.outputs if any(n.removesuffix(":0")==name for n in p.get_names())]
        if len(candidates)!=1:
            raise ValueError(f"Unexpected output {name}; actual ports: {[sorted(p.get_names()) for p in compiled.outputs]}")
        ports[name]=candidates[0]
    def detect(bgr):
        h,w=bgr.shape[:2]
        if not 1<=w<=4096 or not 1<=h<=4096 or w*h>8294400:raise ValueError("Image too large")
        tensor=cv2.cvtColor(cv2.resize(bgr,(300,300)),cv2.COLOR_BGR2RGB)[None].astype(np.uint8)
        tick=time.monotonic();raw=compiled([np.ascontiguousarray(tensor)]);ms=(time.monotonic()-tick)*1000
        boxes=np.asarray(raw[ports["detection_boxes"]]).reshape(-1,4)
        scores=np.asarray(raw[ports["detection_scores"]]).reshape(-1)
        classes=np.asarray(raw[ports["detection_classes"]]).reshape(-1)
        count=np.asarray(raw[ports["num_detections"]]).reshape(-1)[0]
        return parse_outputs(boxes,scores,classes,count,confidence),round(ms,2)
    return detect,LABELS

if __name__=="__main__":
    import sys
    provision(Path(sys.argv[1]))
