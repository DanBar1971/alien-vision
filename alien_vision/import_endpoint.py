# ALIEN VISION extension, appended to the existing Frigate app router.
from frigate.api.av_import import isolate_yaml as av_isolate_yaml
from frigate.api.av_import import atomic_write as av_atomic_write
from frigate.api.av_import import backup_current as av_backup_current
from pathlib import Path as AVPath
from threading import Lock as AVLock

_av_import_lock = AVLock()

@router.post("/alien-vision/import", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_import(body: Any = Body(media_type="text/plain")):
    with _av_import_lock:
        try:
            if not isinstance(body, bytes):
                raise ValueError("Expected plain text")
            text, count = av_isolate_yaml(body.decode("utf-8-sig"))
            # Reuse Frigate's own schema and go2rtc restrictions.
            FrigateConfig.parse_yaml(text)
            path = AVPath(find_config_file())
            if path.parent != AVPath("/config") or path.name not in ("config.yml", "config.yaml"):
                raise ValueError("Unexpected config path")
            old = path.read_text(encoding="utf-8") if path.exists() else ""
            if _restricted_go2rtc_response(old, text) is not None:
                return JSONResponse(status_code=400, content={"success": False, "message": "Restricted go2rtc source or option. Review in native editor."})
            av_backup_current(path)
            av_atomic_write(path, text)
            return JSONResponse(content={"success": True, "cameras": count, "message": "Saved. Restart ALIEN VISION from Home Assistant."})
        except Exception:
            # Never include raw YAML, camera URLs, passwords or exception values.
            return JSONResponse(status_code=400, content={"success": False, "message": "Import rejected or unable to save. Check the original YAML in the native Frigate editor; existing config has not been intentionally replaced."})
