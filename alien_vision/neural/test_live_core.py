import unittest
from live_core import Sample, LatestFrame, TrackClock, stream_url, reconnect_delay

class LiveTests(unittest.TestCase):
    def test_local_alias(self):
        self.assertEqual(stream_url("Norte_sub"),"rtsp://127.0.0.1:8554/Norte_sub")
        for bad in ("rtsp://other/a","../a","a?b","a/b","a@b","",None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):stream_url(bad)
    def test_latest_only(self):
        m=LatestFrame()
        for i in range(1000): self.assertTrue(m.put(i))
        self.assertEqual(m.dropped,999)
        self.assertEqual(m.get(0),999)
        self.assertIsNone(m.get(0))
        m.put(2);m.clear();self.assertEqual(m.dropped,1000)
        m.close();self.assertFalse(m.put(3));self.assertIsNone(m.get(0))
    def test_clock(self):
        c=TrackClock()
        self.assertEqual(c.observe(Sample(None,1,1,1),1.1),(True,True))
        self.assertEqual(c.observe(Sample(None,1.2,1.2,1),1.3),(True,False))
        self.assertEqual(c.observe(Sample(None,1.4,.1,1),1.5),(True,True))
        self.assertEqual(c.epoch,2)
        self.assertEqual(c.observe(Sample(None,2,2,2),2.1),(True,True))
        self.assertEqual(c.epoch,3)
        self.assertEqual(c.observe(Sample(None,2.1,2.1,1),2.2),(False,False))
    def test_stale_and_missing(self):
        c=TrackClock()
        self.assertEqual(c.observe(Sample(None,1,0,1),3),(False,False))
        self.assertEqual(c.observe(Sample(None,2,None,1),2.1),(True,True))
        self.assertEqual(c.observe(Sample(None,2.2,None,1),2.3),(True,False))
        self.assertEqual(c.observe(Sample(None,2.3,1,1),2.4),(True,True))
        self.assertEqual(c.observe(Sample(None,2.4,float("nan"),1),2.5),(False,False))
        self.assertEqual(c.observe(Sample(None,2.2,1.2,1),2.6),(False,False))
    def test_backoff(self):
        self.assertEqual([reconnect_delay(n) for n in range(1,8)],[.5,1,2,4,8,15,15])

if __name__=="__main__":unittest.main()
