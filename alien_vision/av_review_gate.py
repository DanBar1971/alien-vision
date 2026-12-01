"""ALIEN VISION privacy: detector OFF pauses automatic review, not recording."""
def automatic_review_allowed(camera_config, topic, frame_time, cutoff=0):
    # Explicit externally-created manual events retain their upstream semantics.
    if topic=="api":
        return True
    if topic in ("video","audio","lpr"):
        return bool(camera_config.detect.enabled) and frame_time>=cutoff
    return True
