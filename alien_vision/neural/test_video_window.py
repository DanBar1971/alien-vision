"""Regression cases for bounded sampling without loading a detector."""
from fractions import Fraction
from types import SimpleNamespace
import time
import unittest

from run_job import VideoRangeError, sample_video, video_window


class VideoWindowTests(unittest.TestCase):
    def samples(self, window, count=732):
        frames = (SimpleNamespace(pts=1200+i, time_base=Fraction(1,12)) for i in range(count))
        return [t for t, _ in sample_video(frames, window, time.monotonic())]

    def test_tail_with_and_without_rate_limit(self):
        for fps, count in [(4,244), (5,300), (10,300)]:
            plan = video_window(61, fps)
            samples = self.samples(plan)
            self.assertEqual(len(samples), count)
            self.assertTrue(plan["coverage_complete"])
            self.assertTrue(any(34 <= t < 40 for t in samples))
            self.assertGreater(samples[-1],60.5)
            self.assertTrue(all(b>a for a,b in zip(samples,samples[1:])))

    def test_interval_preserves_media_timestamps(self):
        plan = video_window(61, 5, 33.25, 45.25)
        samples = self.samples(plan)
        self.assertEqual(len(samples),60)
        self.assertAlmostEqual(samples[0],33.25)
        self.assertTrue(all(33.25<=s<45.25 for s in samples))
        self.assertEqual(plan["mode"],"interval")
        seeked = [SimpleNamespace(pts=pts, time_base=Fraction(1,12))
                  for pts in range(1200+30*12,1200+48*12)]
        self.assertEqual(samples,[t for t,_ in sample_video(seeked,plan,time.monotonic(),100)])

    def test_internal_gap_is_not_complete_coverage(self):
        plan = video_window(61, 4)
        frames = (SimpleNamespace(pts=t, time_base=Fraction(1,4))
                  for t in range(244) if not 120 <= t < 140)
        list(sample_video(frames, plan, time.monotonic()))
        self.assertEqual(plan["largest_gap_s"], 5.25)
        self.assertFalse(plan["coverage_complete"])

    def test_partial_or_invalid_timeline(self):
        plan = video_window(61,5)
        self.samples(plan,360)
        self.assertFalse(plan["coverage_complete"])
        for begin, end in ((-1,2),(1,1),(3,2),(1,63),(0,float("nan")),(0,float("inf"))):
            with self.assertRaises(VideoRangeError):
                video_window(61,5,begin,end)
        with self.assertRaises(VideoRangeError):
            self.samples(video_window(61,5,40,47),360)
        frames = [SimpleNamespace(pts=t,time_base=1) for t in (0,2,1)]
        with self.assertRaises(VideoRangeError):
            list(sample_video(frames,plan,time.monotonic()))
