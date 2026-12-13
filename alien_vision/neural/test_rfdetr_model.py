import os
from pathlib import Path
import unittest
try:import numpy as np
except ImportError:np=None
import rfdetr_model as r

class RFDETRTests(unittest.TestCase):
    @unittest.skipIf(np is None,"NumPy runtime test")
    def test_sparse_labels_and_boxes(self):
        boxes=np.array([[[.5,.5,.4,.2],[.2,.2,.1,.1],[.5,.5,.1,.1]]],dtype=np.float32)
        logits=np.full((1,3,91),-20,dtype=np.float32)
        logits[0,0,18]=9
        logits[0,1,3]=8
        logits[0,2,12]=10
        rows=r.parse_outputs(boxes,logits,.5)
        self.assertEqual([x["class"] for x in rows],["dog","car"])
        np.testing.assert_allclose(rows[0]["box"],[.3,.4,.7,.6],atol=1e-6)
        logits[0,0,18]=float("nan")
        self.assertEqual([x["class"] for x in r.parse_outputs(boxes,logits,.5)],["car"])
        with self.assertRaises(ValueError):r.parse_outputs(boxes,logits[:,:,:80],.5)
    def test_metadata_contract(self):
        unused={12,26,29,30,45,66,68,69,71,83}
        labels={str(i):"other" for i in range(1,91) if i not in unused}
        for k,v in r.LABELS.items():labels[str(k)]="bicycle" if v=="bike" else v.replace("_"," ")
        c={"id2label":labels};p={"size":{"width":384,"height":384},"do_normalize":False,"do_pad":False,"do_resize":True,"do_rescale":True,"rescale_factor":1/255}
        r.check_metadata(c,p)
        labels["18"]="umbrella"
        with self.assertRaises(ValueError):r.check_metadata(c,p)
    @unittest.skipUnless(os.environ.get("AV_RFDETR_TEST_MODELS"),"Real RF-DETR candidate not requested")
    def test_real_cpu(self):
        import time
        path=Path(os.environ["AV_RFDETR_TEST_MODELS"])/r.FILE
        tick=time.monotonic()
        from detector import load_detector
        detect,labels=load_detector(path,"CPU",.45)
        init=time.monotonic()-tick
        for image in (np.zeros((360,640,3),dtype=np.uint8),np.full((240,320,3),128,dtype=np.uint8)):
            rows,ms=detect(image)
            self.assertGreaterEqual(ms,0)
            for row in rows:
                self.assertIn(row["class"],labels.values())
                self.assertTrue(all(0<=v<=1 for v in row["box"]))
        import resource
        print(f"RF-DETR real CPU smoke: initialization={init:.2f}s inference={ms:.2f}ms peak_rss_mib={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.1f}")
if __name__=="__main__":unittest.main()
