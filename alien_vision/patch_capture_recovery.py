"""Bounded capture recovery; never read FFmpeg stdout from two threads.

The captured frame reader owns stdout. The watchdog may terminate/reap the
child but must not call communicate() while that reader is blocked in read().
No changes to camera firmware, stream URLs, resolution or recordings.
"""
import ast
from pathlib import Path

HELPER = '''
def stop_detect_reader(process, reader, logger):
    """Stop the child, then join its sole stdout reader. Never spawn over it."""
    if process is not None:
        try:
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=8)
            except sp.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        except (OSError, sp.TimeoutExpired):
            logger.error("Detection FFmpeg did not stop; recovery deferred.")
            return False
    if reader is not None and reader.is_alive():
        reader.join(timeout=5)
        if reader.is_alive():
            logger.error("Detection reader still active; recovery deferred.")
            return False
    if process is not None and process.stdout is not None:
        try:
            process.stdout.close()
        except OSError:
            pass
    return True
'''

def patch(s):
    def once(a,b):
        nonlocal s
        if s.count(a)!=1:
            raise RuntimeError("Unexpected capture source: "+a[:80])
        s=s.replace(a,b,1)
    once("class CameraWatchdog(threading.Thread):",HELPER+"\n\nclass CameraWatchdog(threading.Thread):")
    a=s.index("        if terminate:\n",s.index("    def reset_capture_thread("))
    b=s.index("        # Update reconnects",a)
    s=s[:a]+'''        # Terminate even when the reader died first. Do not drain stdout:
        # only the capture reader may read the pipe.
        if not stop_detect_reader(self.ffmpeg_detect_process, self.capture_thread, self.logger):
            self._send_detect_status("offline", datetime.now().timestamp())
            return
        self.camera_fps.value = 0
        self.skipped_fps.value = 0

'''+s[b:]
    a=s.index("        # Wait for old capture thread to fully exit",s.index("    def reset_capture_thread("))
    b=s.index("        self.logger.error(\n",a)
    s=s[:a]+s[b:]
    once("            if not self.capture_thread.is_alive():\n", "            if self.ffmpeg_detect_process is None or self.ffmpeg_detect_process.poll() is not None or self.capture_thread is None or not self.capture_thread.is_alive():\n")
    # Explicit camera disable/enable and config reload must also respect the
    # single reader invariant. Keep references if shutdown is incomplete.
    a=s.index("        if self.capture_thread is not None and self.capture_thread.is_alive():",s.index("    def stop_all_ffmpeg("))
    b=s.index("        for p in self.ffmpeg_other_processes[:]:",a)
    s=s[:a]+'''        if stop_detect_reader(self.ffmpeg_detect_process, self.capture_thread, self.logger):
            self.ffmpeg_detect_process = None
            self.capture_thread = None
        self.camera_fps.value = 0
        self.skipped_fps.value = 0
'''+s[b:]
    once("    def start_ffmpeg_detect(self):\\n        ffmpeg_cmd = [",'''    def start_ffmpeg_detect(self):
        if (self.capture_thread is not None and self.capture_thread.is_alive()) or (
            self.ffmpeg_detect_process is not None and self.ffmpeg_detect_process.poll() is None
        ):
            self.logger.error("Previous detection reader or process still active; recovery deferred.")
            return
        ffmpeg_cmd = [''')
    # Timestamp only a complete frame, not an attempted blocking read.
    once("            current_frame.value = datetime.now().timestamp()\n            frame_name =", "            frame_name =")
    once("            frame_rate.update()\n", "            current_frame.value = datetime.now().timestamp()\n            frame_rate.update()\n")
    # A new reader starts with a grace timestamp, avoiding immediate stale watchdog detection.
    once('        self.current_frame = Value("d", 0.0)\n','        self.current_frame = Value("d", datetime.now().timestamp())\n')
    ast.parse(s)
    return s

if __name__=="__main__":
    p=Path("/opt/frigate/frigate/video/ffmpeg.py")
    p.write_text(patch(p.read_text()))
