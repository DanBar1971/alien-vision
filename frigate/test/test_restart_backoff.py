"""Unit tests for FFmpeg retry pacing."""

import unittest

from frigate.util.restart_backoff import RestartBackoff


class TestRestartBackoff(unittest.TestCase):
    def test_increasing_bounded_delay(self):
        retry = RestartBackoff(10)
        now = 100.0
        for delay in (10, 20, 40, 60, 60):
            self.assertTrue(retry.ready(now))
            retry.failed(now)
            self.assertFalse(retry.ready(now + delay - 0.1))
            now += delay
        self.assertTrue(retry.ready(now))

    def test_stable_recovery_resets_delay(self):
        retry = RestartBackoff(10)
        retry.failed(100)
        retry.failed(110)
        retry.healthy(140)
        retry.healthy(259)
        self.assertEqual(retry.delay, 40)
        retry.healthy(260)
        self.assertEqual(retry.delay, 10)
        self.assertTrue(retry.ready(260))

    def test_unhealthy_breaks_stability(self):
        retry = RestartBackoff(10)
        retry.failed(100)
        retry.healthy(120)
        retry.unhealthy()
        retry.healthy(230)
        retry.healthy(240)
        self.assertEqual(retry.delay, 20)

    def test_roles_are_independent(self):
        detect, record = RestartBackoff(10), RestartBackoff(10)
        detect.failed(100)
        self.assertFalse(detect.ready(101))
        self.assertTrue(record.ready(101))

    def test_respects_configured_retry_interval(self):
        retry = RestartBackoff(90)
        retry.failed(100)
        self.assertFalse(retry.ready(189))
        self.assertTrue(retry.ready(190))
