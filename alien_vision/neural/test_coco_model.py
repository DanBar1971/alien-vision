import os
from pathlib import Path
import unittest
from coco_model import parse_outputs,NAME,EXPOSED

class CocoTests(unittest.TestCase):
    def test_sparse_coco_classes(self):
        rows=parse_outputs([[.1,.2,.3,.4]]*6,[.9]*6,[1,2,3,4,17,18],6,.45)
        self.assertEqual([x["class"] for x in rows],["person","bike","car","motorcycle","cat","dog"])
        self.assertEqual(rows[0]["box"],[.2,.1,.4,.3])
    def test_invalid(self):
        self.assertEqual(parse_outputs([[.1,.2,.3,.4]]*3,[.9,.2,.9],[12,18,float("nan")],3,.45),[])
    @unittest.skipUnless(os.environ.get("AV_NEURAL_TEST_MODELS"),"No provisioned models")
    def test_real_model(self):
        import numpy as np
        from detector import load_detector
        detect,labels=load_detector(Path(os.environ["AV_NEURAL_TEST_MODELS"])/(NAME+".onnx"),"CPU",.45)
        rows,ms=detect(np.zeros((320,640,3),dtype=np.uint8))
        self.assertGreaterEqual(ms,0)
        self.assertIn("dog",labels.values())
        self.assertTrue(all(x["class"] in EXPOSED for x in rows))
