"""Read-only, bounded OSD capability probe using existing ONVIF sessions."""
import asyncio
import threading

LOCK = threading.Lock()

def value(obj, key):
    return obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None)

async def read_osd(controller, name):
    state = controller.cams.get(name)
    if not state or not state.get("init"):
        return {"status": "not_ready", "profiles": []}
    media = await state["onvif"].create_media_service()
    profiles = await media.GetProfiles()
    result = []
    seen = set()
    for profile in (profiles or [])[:16]:
        config = value(profile, "VideoSourceConfiguration")
        token = value(config, "token")
        if not isinstance(token, str) or token in seen:
            continue
        seen.add(token)
        if len(seen) > 4:
            break
        item = {"profile": str(value(profile, "Name") or "Perfil")[:80], "osds": [], "options": False}
        try:
            overlays = await media.GetOSDs({"ConfigurationToken": token})
        except Exception:
            item["status"] = "unavailable"
            result.append(item)
            continue
        for overlay in (overlays or [])[:16]:
            text = value(overlay, "TextString")
            item["osds"].append({"type": str(value(text, "Type") or value(overlay, "Type") or "")[:40],
                                 "text": str(value(text, "PlainText") or "")[:120]})
        item["status"] = "readable"
        try:
            options = await media.GetOSDOptions({"ConfigurationToken": token})
            item["options"] = options is not None
        except Exception:
            pass
        result.append(item)
    return {"status": "readable" if any(v["status"]=="readable" for v in result) else "unavailable",
            "profiles": result}

def probe(controller, name):
    if not LOCK.acquire(blocking=False):
        return {"status": "busy", "profiles": []}
    future = None
    try:
        future = asyncio.run_coroutine_threadsafe(asyncio.wait_for(read_osd(controller,name), timeout=10),controller.loop)
        return future.result(timeout=12)
    except Exception:
        if future is not None:
            future.cancel()
        return {"status": "unavailable", "profiles": []}
    finally:
        LOCK.release()
