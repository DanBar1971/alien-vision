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
    # Trace the pre-classifier exits in BOTH modes, without storing faces or names.
    replace('        if not self.config.cameras[camera].face_recognition.enabled:', '        if obj_data.get("label") == "person":\n            diagnostic(camera, "person_received")\n        if not self.config.cameras[camera].face_recognition.enabled:')
    replace('            logger.debug(f"Face recognition disabled for camera {camera}, skipping")','            diagnostic(camera, "camera_disabled")\n            logger.debug(f"Face recognition disabled for camera {camera}, skipping")')
    replace('                logger.debug(f"No person box available for {id}")','                diagnostic(camera, "person_box_missing")\n                logger.debug(f"No person box available for {id}")')
    replace('                logger.debug("Detected no faces for person object.")','                diagnostic(camera, "detect_no_face")\n                logger.debug("Detected no faces for person object.")')
    replace('            if area(face_box) < self.config.cameras[camera].face_recognition.min_area:', '            if area(face_box) < self.config.cameras[camera].face_recognition.min_area:\n                diagnostic(camera, "detect_face_too_small", face_area=int(area(face_box)), min_area=self.config.cameras[camera].face_recognition.min_area)')
    replace('                logger.debug("No attributes to parse.")','                diagnostic(camera, "detect_no_attributes")\n                logger.debug("No attributes to parse.")')
    replace('                logger.debug(f"No face attributes found for {id}")','                diagnostic(camera, "detect_no_face_attribute")\n                logger.debug(f"No face attributes found for {id}")')
    replace('                logger.debug(f"Invalid face box {face}")','                diagnostic(camera, "detect_invalid_face_box")\n                logger.debug(f"Invalid face box {face}")')
    replace('            logger.debug(f"Empty face crop for {id}")','            diagnostic(camera, "empty_face_crop")\n            logger.debug(f"Empty face crop for {id}")')
    replace('        if av_settings["source"] == "hd":\n            diagnostic(camera, ("hd_" if av_hd_used else "fallback_") + ("classified" if res else "classifier_no_result"))','        diagnostic(camera, ("hd_" if av_hd_used else "fallback_" if av_settings["source"] == "hd" else "detect_") + ("classified" if res else "classifier_no_result"))')
    replace('        if weighted_score >= self.face_config.recognition_threshold:', '        diagnostic(camera, "recognition_threshold_met" if weighted_score >= self.face_config.recognition_threshold else "recognition_below_threshold")\n        if weighted_score >= self.face_config.recognition_threshold:')
    # Preserve the legacy detection mode, including its original thresholds.
    ast.parse(s)
    return s

if __name__=="__main__":
    p=Path("/opt/frigate/frigate/data_processing/real_time/face.py")
    p.write_text(patch(p.read_text()))
