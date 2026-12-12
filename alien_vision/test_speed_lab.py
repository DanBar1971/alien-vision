import unittest
from av_speed_lab import estimate,homography
P=[[0,0],[1,0],[1,1],[0,1]]
class SpeedLabTests(unittest.TestCase):
    def test_projection(self):
        self.assertEqual(homography(P,10,20)((.5,.5)),(5,10))
        self.assertIsNone(homography(P,10,20)((1.1,.5)))
        q=homography([[.15,.2],[.65,.18],[.9,.9],[.05,.8]],10,20)
        for u,v in [(0,10),(10,10),(5,5)]:
            xy=q.inverse(u,v)
            self.assertAlmostEqual(q(xy)[0],u)
            self.assertAlmostEqual(q(xy)[1],v)
    def test_speed(self):
        frames=[{"t_s":i*.2,"tracks":[{"class":"vehicle","track_id":1,"epoch":0,"box":[.4,0,.6,.1+i*.1]}]} for i in range(5)]
        r=estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)
        self.assertEqual(r["estimates"][-1]["speed_kmh"],36)
        frames[3]["t_s"]=5
        self.assertFalse(estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)["estimates"])
    def test_direction_counts_and_jitter(self):
        def run(ys,gap_at=None,epoch_at=None):
            frames=[]
            for i,y in enumerate(ys):
                frames.append({"t_s":i*.2+(2 if gap_at is not None and i>=gap_at else 0),"tracks":[{"class":"vehicle","track_id":1,"epoch":int(epoch_at is not None and i>=epoch_at),"box":[.4,0,.6,y]}] if y is not None else []})
            return estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)["direction_counts"]
        a=run([.3,.4,.49,.5,.51,.6,.7,.4,.3])
        self.assertEqual(a["total"],1)
        self.assertEqual(a["image_line"],[[0,.5],[1,.5]])
        self.assertEqual(a["by_class"]["vehicle"]["1-2_to_3-4"],1)
        self.assertEqual(run([.7,.6,.4,.3])["by_class"]["vehicle"]["3-4_to_1-2"],1)
        self.assertEqual(run([.49,.51,.49,.51,.49])["total"],0)
        self.assertEqual(run([.3,.4,None,.6,.7])["total"],0)
        self.assertEqual(run([.3,.4,.6,.7],gap_at=2)["total"],0)
        self.assertEqual(run([.3,.4,.6,.7],epoch_at=2)["total"],0)
    def test_reject(self):
        for points in (P[::-1]+[P[0]],[[0,0],[1,1],[0,1],[1,0]]):
            with self.assertRaises(ValueError):homography(points,10,20)
        with self.assertRaises(ValueError):estimate({"summary":{"kind":"video"},"frames":[]},P,10,20,False)
        with self.assertRaises(ValueError):estimate({"summary":{"kind":"snapshot"},"frames":[]},P,10,20,True)
if __name__=="__main__":unittest.main()
