"""Exact-anchor patch for the pinned Frigate face processing implementation."""
import ast
from pathlib import Path

def patch(s):
    def replace(a,b):
        nonlocal s
        if s.count(a)!=1:
            raise ValueError("Unexpected upstream face source: "+a[:80])
        s=s.replace(a,b,1)
    replace("from frigate.const import FACE_DIR, MODEL_CACHE_DIR",
            "from frigate.const import FACE_DIR, MODEL_CACHE_DIR\nfrom frigate.api.av_face_hd import Capture, prefs, select_hd, quality, diagnostic")
    replace("        self.face_config = config.face_recognition\n",
            "        self.face_config = config.face_recognition\n        self.av_hd_capture = Capture()\n")
    # Keep upstream tracking, recognition thresholds, event publication and history.
    replace("        if self.requires_face_detection:\n",
            """        av_settings = prefs(camera)
        if av_settings["source"] == "hd":
            face_frame = select_hd(self.av_hd_capture, self.config, camera, obj_data, frame, self.face_detector, av_settings)
            if face_frame is None:
                diagnostic(camera, "fallback_detect")
        else:
            face_frame = None
        av_hd_used = face_frame is not None
        if av_hd_used:
            diagnostic(camera, "hd_used")
        elif self.requires_face_detection:
""")
    replace("        res = self.recognizer.classify(face_frame)\n\n        if not res:\n", """        res = self.recognizer.classify(face_frame)

        if av_settings["source"] == "hd":
            diagnostic(camera, ("hd_" if av_hd_used else "fallback_") + ("classified" if res else "classifier_no_result"))
        if not res:
""")
    # Preserve the legacy detection mode, including its original thresholds.
    ast.parse(s)
    return s

if __name__=="__main__":
    p=Path("/opt/frigate/frigate/data_processing/real_time/face.py")
    p.write_text(patch(p.read_text()))
