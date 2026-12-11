import unittest
from unittest.mock import Mock
from patch_mqtt_stats_retain import patch, OLD, NEW

class RetainTest(unittest.TestCase):
    def test_only_stats_retained(self):
        src = "def receive(self, topic, payload):\n    if True:\n        if True:\n" + OLD + "\n"
        ns = {}
        exec(patch(src), ns)
        receiver = Mock()
        for topic in ("stats", "events", "camera/snapshot", "nexo/health"):
            ns["receive"](receiver, topic, "{}")
            receiver.publish.assert_called_with(topic, "{}", retain=(topic == "stats"))
    def test_anchor_must_be_unique(self):
        for bad in ("", OLD+"\n"+OLD):
            with self.assertRaises(ValueError):
                patch(bad)
if __name__ == "__main__":
    unittest.main()
