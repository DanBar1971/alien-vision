import ast
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"alien_vision"))
import av_recovery_audit as a
import patch_recovery_audit as p


class RecoveryTests(unittest.TestCase):
    def test_counts_only_approved_reasons_and_bounded_publication(self):
        sink={}
        with patch.object(a.time,"monotonic",return_value=10),patch.object(a.time,"time",return_value=100):
            audit=a.RecoveryAudit(sink)
            audit.record("detect_frame_timeout")
            audit.record("unknown private input")
            audit.publish(True)
            first=sink["snapshot"]
            self.assertEqual(first["attempts"]["detect_frame_timeout"],1)
            self.assertEqual(set(first["attempts"]),set(a.REASONS))
            self.assertEqual(first["last_reason"],"detect_frame_timeout")
            audit.record("record_process_exit")
            audit.publish(True)
            self.assertEqual(sink["snapshot"],first)
        with patch.object(a.time,"monotonic",return_value=16),patch.object(a.time,"time",return_value=106):
            audit.publish(False)
            self.assertEqual(sink["snapshot"]["attempts"]["record_process_exit"],1)
            self.assertFalse(sink["snapshot"]["camera_enabled"])
            self.assertNotIn("unknown private",str(sink))

    def test_ipc_failure_is_nonfatal(self):
        class Broken:
            def __setitem__(self,k,v):
                raise OSError("closed")
        audit=a.RecoveryAudit(Broken())
        audit.record("record_cache_stale")
        audit.publish(True)

    def test_native_source_instrumentation_preserves_restart_calls(self):
        source=(ROOT/"frigate/video/ffmpeg.py").read_text()
        changed=p.patch_capture(source)
        def calls(s):
            return [ast.dump(x,include_attributes=False) for x in ast.walk(ast.parse(s))
                    if isinstance(x,ast.Call) and
                    (isinstance(x.func,ast.Attribute) and x.func.attr in ("reset_capture_thread","failed")
                     or isinstance(x.func,ast.Name) and x.func.id=="start_or_restart_ffmpeg")]
        self.assertEqual(calls(source),calls(changed))
        self.assertEqual(changed.count("self._av_recovery.record("),5)
        self.assertIn("self._av_recovery.publish(self.config.enabled)",changed)
        with self.assertRaises(ValueError):
            p.patch_capture(changed)
