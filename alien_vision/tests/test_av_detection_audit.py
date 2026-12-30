import unittest
from unittest.mock import patch
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_detection_audit as a


class AuditTests(unittest.TestCase):
    def test_fixed_scope_and_reset(self):
        sink={}
        with patch.object(a.time,"monotonic",return_value=10),patch.object(a.time,"time",return_value=100):
            audit=a.DetectionAudit(sink)
            audit.record("car","min_area")
            audit.record("person","accepted")
            audit.record("private","accepted")
            audit.record("car","unknown")
            audit.region()
            audit.frame(1)
            audit.publish(True)
            first=sink["snapshot"]
            self.assertEqual(first["classes"]["car"]["min_area"],1)
            self.assertEqual(set(first["classes"]),set(a.CLASSES))
            audit.record("car","accepted")
            audit.publish(True)
            self.assertEqual(sink["snapshot"],first)
        with patch.object(a.time,"monotonic",return_value=16),patch.object(a.time,"time",return_value=106):
            audit.publish(True)
            self.assertEqual(sink["snapshot"]["classes"]["car"]["accepted"],1)
            audit.reset()
            audit.publish(False)
            self.assertFalse(sink["snapshot"]["detection_enabled"])
            self.assertEqual(sink["snapshot"]["regions"],0)
            self.assertEqual(sink["snapshot"]["classes"]["car"]["accepted"],0)

    def test_no_sink_or_ipc_shutdown(self):
        class Broken:
            def __setitem__(self,k,v):
                raise OSError("closed")
        for sink in (None,Broken()):
            audit=a.DetectionAudit(sink)
            audit.record("car","accepted")
            audit.frame(0)
            audit.publish(True)
