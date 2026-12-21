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
    def test_reverse_low_fps_and_bounded_missing_sample(self):
        def run(times,ys):
            frames=[{"t_s":t,"tracks":[{"class":"vehicle","track_id":1,"epoch":0,"box":[.4,0,.6,y]}] if y is not None else []} for t,y in zip(times,ys)]
            return estimate({"summary":{"kind":"video"},"frames":frames},P,3,50,True)
        reverse=run([0,.52,1.04,1.56,2.08],[.8,.7,.6,.5,.4])
        self.assertAlmostEqual(reverse["estimates"][-1]["speed_kmh"],34.6,places=1)
        self.assertEqual(reverse["diagnostics"]["reason"],"ok")
        gap=run([0,.2,.4,.6,.8],[.8,.76,None,.68,.64])
        self.assertEqual(gap["estimates"][-1]["speed_kmh"],36)
        self.assertEqual(gap["direction_counts"]["total"],0)
        broken=run([0,.2,.4,1.5,1.7],[.8,.76,.72,.68,.64])
        self.assertFalse(broken["estimates"])
        self.assertEqual(broken["diagnostics"]["reason"],"insufficient_continuity")
        self.assertEqual(broken["diagnostics"]["timestamp_resets"],1)
    def test_empty_reasons(self):
        q=[[.1,.1],[.9,.1],[.9,.9],[.1,.9]]
        def run(objects,tracks):
            return estimate({"summary":{"kind":"video"},"frames":[{"t_s":0,"objects":objects,"tracks":tracks}]},q,3,50,True)["diagnostics"]
        self.assertEqual(run([],[])["reason"],"no_vehicle_detections")
        self.assertEqual(run([{"class":"car"}],[])["reason"],"no_vehicle_tracks")
        outside=run([{"class":"car"}],[{"class":"car","track_id":1,"epoch":0,"box":[.01,.01,.05,.05]}])
        self.assertEqual(outside["reason"],"outside_calibration")
        self.assertEqual(outside["outside_samples"],1)
        short=run([{"class":"car"}],[{"class":"car","track_id":1,"epoch":0,"box":[.4,.4,.6,.6]}])
        self.assertEqual(short["reason"],"insufficient_continuity")
        self.assertEqual(short["longest_window_samples"],1)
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
    def test_insufficient_temporal_coverage(self):
        for rate, complete in [(1.5, True), (4, False)]:
            window = {"sample_fps":rate, "coverage_complete":complete}
            with self.assertRaises(ValueError):
                estimate({"summary":{"kind":"video","window":window},"frames":[]},P,3,20,True)

    def test_ambiguous_track_breaks_measurement_and_crossing(self):
        def track(y):
            return {"class":"vehicle","track_id":1,"epoch":0,"box":[.4,0,.6,y]}
        frames=[{"t_s":i*.2,"tracks":[track(y)]} for i,y in enumerate([.3,.4,.55,.6,.7])]
        frames[2]["tracks"].append(track(.15))
        result=estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)
        self.assertFalse(result["estimates"])
        self.assertEqual(result["direction_counts"]["total"],0)
        self.assertEqual(result["diagnostics"]["ambiguous_track_samples"],1)
        self.assertEqual(result["diagnostics"]["longest_window_samples"],2)
        frames[2]["tracks"]=[track(.55),{**track(.55),"box":[.6,0,.4,.55]}]
        result=estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)
        self.assertEqual(result["diagnostics"]["invalid_track_samples"],1)
        self.assertEqual(result["diagnostics"]["ambiguous_track_samples"],1)
        self.assertFalse(result["estimates"])

    def test_invalid_boxes_and_frames_do_not_create_crossings(self):
        def frame(i,y):
            return {"t_s":i*.2,"tracks":[{"class":"vehicle","track_id":1,"epoch":0,"box":[.4,0,.6,y]}]}
        for bad in ([.6,0,.4,.55],[.4,.7,.6,.55],[-.1,0,.6,.55],[.4,0,.6,1.1],
                    [.4,0,.4,.55],[.4,0,.6,float("nan")]):
            frames=[frame(i,y) for i,y in enumerate([.3,.4,.55,.6,.7])]
            frames[2]["tracks"][0]["box"]=bad
            r=estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)
            self.assertEqual(r["diagnostics"]["invalid_track_samples"],1)
            self.assertEqual(r["direction_counts"]["total"],0)
            self.assertFalse(r["estimates"])
        frames=[frame(i,y) for i,y in enumerate([.3,.4,.55,.6,.7])]
        frames[2]=None
        r=estimate({"summary":{"kind":"video"},"frames":frames},P,10,20,True)
        self.assertEqual(r["diagnostics"]["invalid_frames"],1)
        self.assertFalse(r["estimates"])
        self.assertEqual(r["direction_counts"]["total"],0)

    def test_coverage_metadata_fail_closed(self):
        for window in ({}, {"coverage_complete":1,"sample_fps":5},
                       {"coverage_complete":True,"sample_fps":float("nan")},
                       {"coverage_complete":True,"sample_fps":11}):
            with self.assertRaises(ValueError):
                estimate({"summary":{"kind":"video","window":window},"frames":[]},P,10,20,True)

    def test_reject(self):
        for points in (P[::-1]+[P[0]],[[0,0],[1,1],[0,1],[1,0]]):
            with self.assertRaises(ValueError):homography(points,10,20)
        with self.assertRaises(ValueError):estimate({"summary":{"kind":"video"},"frames":[]},P,10,20,False)
        with self.assertRaises(ValueError):estimate({"summary":{"kind":"snapshot"},"frames":[]},P,10,20,True)
if __name__=="__main__":unittest.main()
