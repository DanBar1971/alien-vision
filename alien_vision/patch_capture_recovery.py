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
    once("    def start_ffmpeg_detect(self):\n        ffmpeg_cmd = [",'''    def start_ffmpeg_detect(self):
        if (self.capture_thread is not None and self.capture_thread.is_alive()) or (
            self.ffmpeg_detect_process is not None and self.ffmpeg_detect_process.poll() is None
        ):
            self.logger.error("Previous detection reader or process still active; recovery deferred.")
            return
        ffmpeg_cmd = [''')
    # Timestamp only a complete frame, not an attempted blocking read.
    once("            current_frame.value = datetime.now().timestamp()\n            frame_name =", "            frame_name =")
    once("            frame_rate.update()\n", "            current_frame.value = datetime.now().timestamp()\n            frame_rate.update()\n")
    # An incomplete read with a still-running child must not spin and flood logs.
    once("                    break\n\n                continue\n\n            current_frame.value", 
         "                    break\n\n                if stop_event.wait(0.25):\n                    break\n                continue\n\n            current_frame.value")
    # A rejected slot was never handed to the consumer. Reuse it instead
    # of wrapping the ring and overwriting a frame still waiting in the queue.
    once("                skipped_eps.update()\n",
         "                skipped_eps.update()\n                continue\n")
    # A new reader starts with a grace timestamp, avoiding immediate stale watchdog detection.
    once('        self.current_frame = Value("d", 0.0)\n','        self.current_frame = Value("d", datetime.now().timestamp())\n')
    ast.parse(s)
    verify_capture_heartbeat(s)
    return s

def verify_capture_heartbeat(source):
    """Execute the actual patched capture function with synthetic read failures."""
    import queue
    from types import SimpleNamespace as N
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == "capture_frames")
    tree = ast.Module(body=[ast.ImportFrom(module="__future__",
                     names=[ast.alias(name="annotations")], level=0), node], type_ignores=[])
    now = [100.0]
    heartbeat = N(value=100.0)
    stop = N(value=False)
    seen, queued, waits, slots = [], [], [], []
    def read(size):
        seen.append(heartbeat.value)
        now[0] += 1
        return b"x" if len(seen) < 3 else b"x" * size
    def wait(delay):
        waits.append(delay)
        return stop.value
    def put(item, block):
        slots.append(item[0])
        if 2 <= len(slots) <= 5:
            raise queue.Full
        queued.append(item)
        stop.value = len(slots) == 6
    class EPS:
        def start(self): pass
        def eps(self): return 0
        def update(self): pass
    noop = lambda *args: None
    subscriber = N(check_for_updates=noop, stop=noop)
    env = {"datetime": N(now=lambda: N(timestamp=lambda: now[0])),
           "EventsPerSecond": EPS, "queue": queue,
           "CameraConfigUpdateSubscriber": lambda *args: subscriber,
           "CameraConfigUpdateEnum": N(enabled=True),
           "logger": N(debug=noop, error=noop)}
    exec(compile(ast.fix_missing_locations(tree), "<capture-heartbeat-fixture>", "exec"), env)
    env["capture_frames"](
        N(stdout=N(read=read), poll=lambda: None), N(name="fixture", enabled=True),
        2, 0, (2, 2), N(write=lambda name: memoryview(bytearray(4)), close=noop),
        N(put=put), N(value=0), N(value=0), heartbeat,
        N(is_set=lambda: stop.value, wait=wait))
    assert seen == [100.0, 100.0, 100.0, 103.0, 104.0, 105.0, 106.0, 107.0], seen
    assert waits == [0.25, 0.25], waits
    assert heartbeat.value == 108.0, heartbeat.value
    # Preserve the packaged runtime's complete-frame timestamp.
    assert slots == ["fixture_frame0"] + ["fixture_frame1"] * 5, slots
    assert queued == [("fixture_frame0", 103.0), ("fixture_frame1", 108.0)], queued


if __name__=="__main__":
    p=Path("/opt/frigate/frigate/video/ffmpeg.py")
    p.write_text(patch(p.read_text()))
