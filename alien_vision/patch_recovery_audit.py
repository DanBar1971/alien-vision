"""Instrument existing watchdog recovery decisions; fail build on source drift."""
import ast
from pathlib import Path


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected capture runtime: "+old[:100])
    return source.replace(old,new,1)


def patch_capture(source):
    source=once(source,"from frigate.util.restart_backoff import RestartBackoff",
                "from frigate.util.restart_backoff import RestartBackoff\nfrom frigate.util.av_recovery_audit import RecoveryAudit")
    source=once(source,"        detection_frame,\n        stop_event,\n    ):",
                "        detection_frame,\n        stop_event,\n        recovery_sink=None,\n    ):")
    source=once(source,"        self.detection_frame = detection_frame\n",
                "        self.detection_frame = detection_frame\n        self._av_recovery = RecoveryAudit(recovery_sink)\n")
    source=once(source,"            updates = self._check_config_updates()\n",
                "            updates = self._check_config_updates()\n            self._av_recovery.publish(self.config.enabled)\n")
    for call,indent,reason in (
        ("self.reset_capture_thread(terminate=False)",20,"detect_process_or_reader_exit"),
        ("self.reset_capture_thread(drain_output=False)",24,"detect_fps_overflow"),
        ("self.reset_capture_thread()",20,"detect_frame_timeout"),
    ):
        anchor=" "*indent+call+"\n"
        source=once(source,anchor," "*indent+'self._av_recovery.record("'+reason+'")\n'+anchor)
    source=once(source,"                        backoff.failed(retry_now)\n                        p[\"process\"] = start_or_restart_ffmpeg(",
                "                        backoff.failed(retry_now)\n"
                "                        self._av_recovery.record(\"record_cache_stale\" if cache_stale else \"record_valid_stale\" if valid_stale else \"record_invalid_stale\")\n"
                "                        p[\"process\"] = start_or_restart_ffmpeg(")
    source=once(source,"                backoff.failed(retry_now)\n\n                p[\"logpipe\"].dump()",
                "                backoff.failed(retry_now)\n"
                "                self._av_recovery.record(\"record_process_exit\" if \"record\" in p[\"roles\"] else \"other_process_exit\")\n\n"
                "                p[\"logpipe\"].dump()")
    source=once(source,"            self.camera_metrics.detection_frame,\n            self.stop_event,\n        )",
                "            self.camera_metrics.detection_frame,\n            self.stop_event,\n"
                "            recovery_sink=getattr(self.camera_metrics, \"av_recovery_audit\", None),\n        )")
    ast.parse(source)
    return source


def patch_metrics(source):
    return once(source,'        self.av_detection_audit = manager.dict()\n',
                '        self.av_detection_audit = manager.dict()\n        self.av_recovery_audit = manager.dict()\n')


def patch_stats(source):
    return once(source,'            **connection_quality,\n        }\n',
                '            **connection_quality,\n        }\n'
                '        try:\n'
                '            recovery = getattr(camera_stats, "av_recovery_audit", None)\n'
                '            sample = recovery.get("snapshot") if recovery is not None else None\n'
                '            if isinstance(sample, dict):\n'
                '                stats["cameras"][name]["av_recovery_audit"] = sample\n'
                '        except Exception:\n'
                '            pass\n')


if __name__=="__main__":
    root=Path("/opt/frigate/frigate")
    files={root/"video/ffmpeg.py":patch_capture,
           root/"camera/__init__.py":patch_metrics,
           root/"stats/util.py":patch_stats}
    updated={path:fn(path.read_text()) for path,fn in files.items()}
    for value in updated.values():
        ast.parse(value)
    for path,value in updated.items():
        path.write_text(value)
