import math
import unittest
from core import MODELS, SpeedWindow, parse_ssd

class CoreTests(unittest.TestCase):
    def test_ssd_labels(self):
        rows=[[0,0,.8,.1,.2,.3,.4],[0,1,.9,.1,.2,.3,.4]]
        self.assertEqual([x[0] for x in parse_ssd(rows,MODELS["person-vehicle-bike-detection-2001"][1],.5)],["vehicle","person"])
        self.assertEqual([x[0] for x in parse_ssd(rows,MODELS["person-vehicle-bike-detection-crossroad-0078"][1],.5)],["person"])
    def test_reject_invalid(self):
        rows=[[-1,0,.9,0,0,1,1],[0,0,.1,0,0,1,1],[0,0,.9,1,0,0,1],[0,99,.9,0,0,1,1],[0,0,math.nan,0,0,1,1]]
        self.assertEqual(parse_ssd(rows,{0:"vehicle"},.5),[])
    def test_speed(self):
        w=SpeedWindow()
        for i in range(3):
            self.assertIsNone(w.add(i*.2,(i*2,0)))
        self.assertAlmostEqual(w.add(.6,(6,0)),36)
    def test_gap_and_reversal(self):
        w=SpeedWindow()
        w.add(0,(0,0)); w.add(.2,(2,0))
        self.assertIsNone(w.add(2,(20,0)))
        self.assertEqual(len(w.samples),1)
        self.assertIsNone(w.add(1,(10,0)))
        self.assertEqual(len(w.samples),1)
    def test_stationary(self):
        w=SpeedWindow()
        for i in range(4):
            value=w.add(i*.2,(1,1))
        self.assertEqual(value,0)

if __name__=="__main__":
    unittest.main()
