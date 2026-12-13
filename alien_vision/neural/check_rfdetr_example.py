"""CI-only public example from the pinned export's model card.

No private images, no external inference. Download temporary JPEG input and
exercise the same bounded worker used by the web UI, not a mock detector.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
from rfdetr_model import FILE

URL="https://huggingface.co/datasets/Xenova/transformers.js-docs/resolve/main/cats.jpg"

def main(root):
    with tempfile.TemporaryDirectory(prefix="av-rfdetr-ci-") as tmp:
        folder=Path(tmp);image=folder/"example.jpg";output=folder/"result.json"
        with urllib.request.urlopen(URL,timeout=30) as resp:
            if not resp.geturl().startswith("https://"):raise ValueError("Non-TLS fixture")
            content=resp.read(4*1024*1024+1)
        if not 0<len(content)<=4*1024*1024:raise ValueError("Invalid fixture size")
        image.write_bytes(content)
        command=[sys.executable,str(Path(__file__).with_name("run_job.py")),"--model",str(root/FILE),"--input",str(image),"--output",str(output),"--kind","snapshot","--device","CPU","--confidence",".45","--fps","5","--classes","cat","dog","car","--benchmark"]
        subprocess.run(command,check=True,timeout=180)
        data=json.loads(output.read_text());summary=data["summary"]
        assert summary["model"]=="rf-detr-nano-coco" and summary["steady_samples"]==12
        cats=[r for r in data["frames"][0]["objects"] if r["class"]=="cat"]
        assert cats,"Expected a cat detection on the documented model-card example; worker objects: "+json.dumps(data["frames"][0]["objects"])[:4000]
        print("RF-DETR public example SHA256",hashlib.sha256(content).hexdigest())
        print("RF-DETR snapshot worker:",json.dumps({"cat_candidates":len(cats),"best_cat_confidence":max(r["confidence"] for r in cats),"initialization_ms":summary["initialization_ms"],"steady_p50_ms":summary["steady_p50_ms"],"steady_p95_ms":summary["steady_p95_ms"]}))

if __name__=="__main__":main(Path(sys.argv[1]))
