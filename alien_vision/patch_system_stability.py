"""Exact-anchor patch against the pinned 0.18.3 runtime image."""
import ast
from pathlib import Path

def replace(source, old, new):
    if source.count(old)!=1:
        raise ValueError("Unexpected upstream source: "+old[:100])
    return source.replace(old,new,1)

def patch_media(s):
    s=replace(s,"from frigate.api.defs.tags import Tags","from frigate.api.defs.tags import Tags\nfrom frigate.api.av_ptz_info import get_ptz_info")
    s=replace(s,"        # Schedule get_camera_info in the OnvifController's event loop\n        future = asyncio.run_coroutine_threadsafe(\n            request.app.onvif.get_camera_info(camera_name), request.app.onvif.loop\n        )\n        result = future.result()","        result = await get_ptz_info(request.app.onvif, camera_name)")
    # Small, isolated upstream security backport #25083.
    s=replace(s,'"/{camera_name}/plus/{frame_time}", dependencies=[Depends(require_camera_access)]','"/{camera_name}/plus/{frame_time}", dependencies=[Depends(require_role(["admin"]))]')
    return s

def patch_review(s):
    s=replace(s,"import threading\n","import threading\nimport time\n")
    s=replace(s,"from frigate.review.types import SeverityEnum","from frigate.review.types import SeverityEnum\nfrom frigate.review.av_review_gate import automatic_review_allowed")
    s=replace(s,"                CameraConfigUpdateEnum.enabled,\n                CameraConfigUpdateEnum.record,","                CameraConfigUpdateEnum.enabled,\n                CameraConfigUpdateEnum.detect,\n                CameraConfigUpdateEnum.record,")
    s=replace(s,"    def run(self) -> None:\n        while not self.stop_event.is_set():","    def run(self) -> None:\n        av_cutoffs = {}\n        while not self.stop_event.is_set():")
    s=replace(s,'            if "record" in updated_topics:\n','            for camera in updated_topics.get("detect", []):\n                av_cutoffs[camera] = time.time()\n                if camera in self.config.cameras and not self.config.cameras[camera].detect.enabled:\n                    self.forcibly_end_segment(camera)\n            for camera in updated_topics.get("remove", []):\n                av_cutoffs.pop(camera, None)\n\n            if "record" in updated_topics:\n')
    s=replace(s,"            current_segment = self.active_review_segments.get(camera)\n","            if not automatic_review_allowed(self.config.cameras[camera], topic, frame_time, av_cutoffs.get(camera, 0)):\n                continue\n\n            current_segment = self.active_review_segments.get(camera)\n")
    return s

def patch_audio(s):
    # Only the PCM audio detector output; never rewrite recorded audio/video.
    return replace(s,'            "-f",\n            f"{AUDIO_FORMAT}",','            "-af",\n            f"aresample={AUDIO_SAMPLE_RATE},asetpts=N/SR/TB",\n            "-f",\n            f"{AUDIO_FORMAT}",')

def patch_onvif(s):
    s=replace(s,'                    logger.warning(f"ONVIF initialization failed for {camera_name}")','                    logger.warning(f"ONVIF initialization failed for {camera_name}")\n                    self.failed_cams[camera_name] = {"retry_attempts": attempts + 1, "last_attempt": time.time(), "last_error": "initialization failed"}')
    # Never wait forever for an ONVIF thread on app shutdown.
    s=replace(s,"        def stop_and_cleanup():\n            try:\n                self.loop.stop()\n            except Exception as e:\n                logger.error(f\"Error during loop cleanup: {e}\")\n\n        # Schedule stop and cleanup in the loop thread\n        self.loop.call_soon_threadsafe(stop_and_cleanup)\n\n        self.loop_thread.join()",
"""        async def shutdown_onvif():
            current = asyncio.current_task()
            pending = [task for task in asyncio.all_tasks() if task is not current]
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.wait(pending, timeout=2)
            closing = [asyncio.create_task(self._close_camera(name)) for name in list(self.cams)]
            if closing:
                _, remaining = await asyncio.wait(closing, timeout=2)
                for task in remaining:
                    task.cancel()

        try:
            asyncio.run_coroutine_threadsafe(shutdown_onvif(), self.loop).result(timeout=5)
        except Exception:
            logger.warning("ONVIF cleanup exceeded its shutdown budget")
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.loop_thread.join(timeout=3)
            if self.loop_thread.is_alive():
                logger.warning("ONVIF thread did not stop in time")""")
    return s

def patch_logger(s):
    return replace(s,"exec logutil-service /dev/shm/logs/go2rtc",
        '''# Preserve the supervised logger PID; filter userinfo before it reaches the log.
exec logutil-service /dev/shm/logs/go2rtc < <(sed -u -E 's#((rtsps?|dvrips?|https?)://)[^[:space:]"]*@#\\1[redacted]@#g')''')

TARGETS={"api/media.py":patch_media,"review/maintainer.py":patch_review,"events/audio.py":patch_audio,"ptz/onvif.py":patch_onvif}
if __name__=="__main__":
    root=Path("/opt/frigate/frigate")
    # Validate all patches before changing the image.
    results={}
    for name,fn in TARGETS.items():
        p=root/name
        out=fn(p.read_text())
        ast.parse(out)
        results[p]=out
    log=Path("/etc/s6-overlay/s6-rc.d/go2rtc-log/run")
    results[log]=patch_logger(log.read_text())
    for path,out in results.items():
        path.write_text(out)
