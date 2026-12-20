"""Patch only the known YOLOX confidence defect in the pinned NVR runtime.

The release Docker build context is alien_vision/, not the upstream source
tree. Verify the patch on the actual installed detector before packaging.
"""
import ast
from pathlib import Path
from types import SimpleNamespace
import numpy as np

OLD = """            conf_mask = (image_pred[:, 4] * class_conf.squeeze() >= 0.3).squeeze()
            # Detections ordered as (x1, y1, x2, y2, obj_conf, class_conf, class_pred)
            predictions = np.concatenate(
                (image_pred[:, :5], class_conf, class_pred), axis=1
            )"""
NEW = """            combined_conf = image_pred[:, 4] * class_conf[:, 0]
            conf_mask = combined_conf >= 0.3
            # Detections ordered as (x1, y1, x2, y2, obj_conf, combined_conf, class_pred)
            predictions = np.concatenate(
                (image_pred[:, :5], combined_conf[:, None], class_pred), axis=1
            )"""

def patch(source):
    if source.count(NEW) == 1 and OLD not in source:
        return source
    if source.count(OLD) != 1 or NEW in source:
        raise ValueError("Unexpected YOLOX runtime; review pinned upstream before release")
    return source.replace(OLD, NEW, 1)

def verify(source):
    # Execute the actual patched detector method with a deterministic fake
    # runner. No model downloads, GPU requirement or camera access.
    tree = ast.parse(source)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "OvDetector")
    methods = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in ("process_yolo", "detect_raw")]
    assert len(methods) == 2
    types = SimpleNamespace(**{x:x for x in ("dfine","rfdetr","ssd","yolonas","yologeneric","yolox")})
    ns = {"np":np, "ModelTypeEnum":types}
    exec(compile(ast.Module(body=methods,type_ignores=[]), "<runtime-yolox>", "exec"), ns)
    def detect(rows):
        tensor = np.array([rows], dtype=np.float32)
        d = SimpleNamespace(model_invalid=False,ov_model_type="yolox",num_classes=2,
                            h=100,w=100,grids=np.zeros((1,len(rows),2),np.float32),
                            expanded_strides=np.ones((1,len(rows),1),np.float32))
        d.runner = SimpleNamespace(get_input_names=lambda:["input"],run=lambda _: [tensor.copy()])
        d.process_yolo = lambda *a:ns["process_yolo"](d,*a)
        return ns["detect_raw"](d, None)
    a = [20,20,2,2,.4,.95,.1]  # class score .95 but combined .38
    b = [50,50,2,2,.9,.1,.7]  # combined .63; must come first
    c = [30,30,2,2,.2,.99,.1] # below combined cutoff
    out = detect([a,b,c])
    assert out.shape == (20,6)
    np.testing.assert_allclose(out[:2,1],[.63,.38],atol=1e-6)
    np.testing.assert_array_equal(out[:2,0],[1,0])
    assert not out[2:].any()
    single = detect([a])
    np.testing.assert_allclose(single[0,1],.38,atol=1e-6)
    assert not single[1:].any()
    assert not detect([c]).any()
    print("PASS: actual packaged YOLOX confidence, ranking, single and rejected predictions")

if __name__ == "__main__":
    path = Path("/opt/frigate/frigate/detectors/plugins/openvino.py")
    source = patch(path.read_text())
    verify(source)
    path.write_text(source)
