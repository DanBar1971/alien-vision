import unittest
from av_speed_lab import estimate,homography
P=[[0,0],[1,0],[1,1],[0,1]]
class SpeedLabTests(unittest.TestCase):
    def test_projection(self):
        self.assertEqual(homography(P,10,20)((.5,.5)),(5,10))
        self.assertIsNone(homography(P,10,20)((1.1,.5)))
    def test_speed(self):
        frames=[{"t_s":i*.2,"tracks":[{"class":"vehicle","track_id":1,"epoch":0,"box":[.4,0,.6,.1+i*.1]}]} for i in range(5)]
        r=estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)
        self.assertEqual(r["estimates"][-1]["speed_kmh"],36)
        frames[3]["t_s"]=5
        self.assertFalse(estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)["estimates"])
    def test_reject(self):
        for points in (P[::-1]+[P[0]],[[0,0],[1,1],[0,1],[1,0]]):
            with self.assertRaises(ValueError):homography(points,10,20)
        with self.assertRaises(ValueError):estimate({"summary":{"kind":"video"},"frames":[]},P,10,20,False)
        with self.assertRaises(ValueError):estimate({"summary":{"kind":"snapshot"},"frames":[]},P,10,20,True)
if __name__=="__main__":unittest.main()
