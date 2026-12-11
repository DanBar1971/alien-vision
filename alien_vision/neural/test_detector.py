"""Run real pinned IR models on synthetic images after provisioning; no accuracy claims."""
import os
from pathlib import Path
import unittest

class DetectorTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("AV_NEURAL_TEST_MODELS"),"No provisioned test models")
    def test_real_model_pairs(self):
        import numpy as np
        from detector import load_detector
        from core import MODELS
        root=Path(os.environ["AV_NEURAL_TEST_MODELS"])
        for name in MODELS:
            with self.subTest(model=name):
                detect,labels=load_detector(root/(name+".xml"),"CPU",.45)
                objects,ms=detect(np.zeros((360,640,3),dtype=np.uint8))
                self.assertIsInstance(objects,list)
                self.assertGreaterEqual(ms,0)
                for obj in objects:
                    self.assertIn(obj["class"],labels.values())
                    self.assertEqual(len(obj["box"]),4)

if __name__=="__main__": unittest.main()
