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


# Performance Manager: explicit allowlist, no camera credentials or media.
from frigate.api.av_performance import health as av_health
from frigate.api.av_performance import start_archive as av_start_archive
from frigate.api.av_performance import start_scheduler as av_start_scheduler


@router.on_event("startup")
def alien_vision_scheduler_startup():
    av_start_scheduler()
    av_dispatch_start()
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1":av_patrol_start()
from fastapi import Request as AVRequest


@router.get("/alien-vision/health", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_health(request: AVRequest):
    data = av_health(request.app.stats_emitter.get_latest_stats())
    from frigate.api.av_monitor import summary
    try:
        data["monitor"] = summary()
    except Exception:
        data["monitor"] = {"unavailable": True}
    return JSONResponse(content=data)


@router.post("/alien-vision/archive", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_archive(body: dict = Body(...)):
    if set(body) != {"mount", "dry_run"} or not isinstance(body["mount"], str) or type(body["dry_run"]) is not bool:
        return JSONResponse(status_code=400, content={"success": False, "message": "Invalid archive request"})
    try:
        job = av_start_archive(body["mount"], body["dry_run"])
        return JSONResponse(status_code=202, content={"success": True, "archive": job})
    except (RuntimeError, OSError):
        return JSONResponse(status_code=409, content={"success": False, "message": "NAS unavailable, unsafe or archive already running"})


# Authenticated local agent registry; explicit diagnostics only.
from frigate.api.av_agent_registry import read as av_read_agents, write as av_write_agents, probe as av_probe_agent

@router.get("/alien-vision/agents", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_agents(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_read_agents())
    except (OSError, ValueError):
        return JSONResponse(status_code=500, content={"success": False, "message": "Registry unavailable"})

@router.put("/alien-vision/agents", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_agents_save(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_write_agents(body))
    except (ValueError, TypeError):
        return JSONResponse(status_code=400, content={"success": False, "message": "Invalid local server configuration"})
    except OSError:
        return JSONResponse(status_code=500, content={"success": False, "message": "Registry unavailable"})

@router.post("/alien-vision/agents/test", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_agents_test(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_probe_agent(body))
    except (ValueError, TypeError):
        return JSONResponse(status_code=400, content={"ok": False, "message": "Guarda uma configuração de servidor válida primeiro."})
    except OSError:
        return JSONResponse(status_code=500, content={"ok": False, "message": "Registo indisponível."})

# Vehicle event dispatcher: opt-in camera allowlist, no facial forwarding.
from frigate.api.av_dispatch import public as av_dispatch_public, save as av_dispatch_save, start as av_dispatch_start

@router.get("/alien-vision/agents/dispatch", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_dispatch_get(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_dispatch_public(request.app.frigate_config.cameras))
    except (ValueError,OSError):
        return JSONResponse(status_code=500,content={"message":"Estado do encaminhamento indisponível."})

@router.post("/alien-vision/agents/dispatch-camera", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_dispatch_camera(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api import av_dispatch
    try:return JSONResponse(content=av_dispatch.save_camera(body,request.app.frigate_config.cameras),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.put("/alien-vision/agents/dispatch", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_dispatch_save(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_dispatch_save(body,request.app.frigate_config.cameras))
    except (ValueError,TypeError):
        return JSONResponse(status_code=400,content={"message":"Seleciona câmaras válidas e servidor OCR registado."})
    except OSError:
        return JSONResponse(status_code=500,content={"message":"Não foi possível guardar."})

# Per-camera manual PTZ axes, saved independently of native YAML.
from frigate.ptz.av_ptz import public as av_ptz_public, save as av_ptz_save

from os import environ as av_environ

def av_standalone_settings_denied(request: AVRequest):
    # This applies only to the opt-in Linux image, never the existing HA image.
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1":
        return False
    return (not request.app.frigate_config.auth.enabled
            or request.headers.get("remote-user", "") in ("", "anonymous")
            or request.headers.get("remote-role") != "admin")


@router.get("/alien-vision/ptz", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_ptz_get(request: AVRequest, speed_safety: bool = False):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    cameras = request.app.frigate_config.cameras
    data = av_ptz_public(cameras)
    if speed_safety:
        from frigate.api import av_camera_profiles
        from frigate.ptz.av_ptz import speed_eligible
        if av_environ.get("ALIEN_VISION_STANDALONE") == "1":
            from frigate.api.av_local_patrol import control_public
        else:
            from frigate.api.av_patrol import control_public
        try:
            profiles = av_camera_profiles.read()
            for row in data["cameras"]:
                name = row["name"]
                tracking = getattr(cameras[name].onvif, "autotracking", None)
                profile = profiles.get(name, {})
                row["physical_type"] = profile.get("type", "auto")
                row["speed_eligible"] = speed_eligible(
                    row["mode"], profile, control_public(name, cameras),
                    bool(getattr(tracking, "enabled", False)),
                )
        except (ValueError, OSError, AttributeError, TypeError):
            return JSONResponse(status_code=503,content={"message":"Não foi possível confirmar as câmaras fixas."})
    return JSONResponse(content=data,headers={"Cache-Control":"no-store"})

@router.put("/alien-vision/ptz", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_ptz_save(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_ptz_save(body,request.app.frigate_config.cameras))
    except (ValueError,TypeError):
        return JSONResponse(status_code=400,content={"message":"Configuração PTZ inválida."})
    except OSError:
        return JSONResponse(status_code=500,content={"message":"Não foi possível guardar."})

@router.get("/alien-vision/live-tracks", dependencies=[Depends(require_role(["admin"]))])
async def alien_vision_live_tracks(request: AVRequest, camera: str):
    """Read live metadata only after authorizing the entire visible camera set."""
    import asyncio
    from frigate.api.auth import require_camera_access
    from frigate.api.av_live_tracks import collect, select

    headers = {"Cache-Control": "private, no-store"}
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403, content={}, headers=headers)
    config = request.app.frigate_config
    try:
        names = select(camera, config.cameras)
    except ValueError:
        return JSONResponse(status_code=400, content={}, headers=headers)
    for name in names:
        await require_camera_access(name, request=request)
    processor = getattr(request.app, "detected_frames_processor", None)
    data = await asyncio.to_thread(collect, config, processor, names)
    return JSONResponse(content=data, headers=headers)


# Read-only zone statistics for one authorized camera; no image or identity data.
@router.get("/alien-vision/zone-counts", dependencies=[Depends(require_role(["admin"]))])
async def alien_vision_zone_counts(request: AVRequest, camera: str, hours: int = 24, view: str = "vehicles", category: str = "all"):
    from frigate.api.auth import require_camera_access
    from frigate.api.av_zone_counts import validate, query
    import asyncio
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    cameras = request.app.frigate_config.cameras
    try:
        validate(camera,hours,view,category,cameras)
    except ValueError as e:
        return JSONResponse(status_code=400,content={"message":str(e)})
    await require_camera_access(camera,request=request)
    try:
        result = await asyncio.to_thread(query,camera,hours,view,category,cameras)
        return JSONResponse(content=result,headers={"Cache-Control":"no-store"})
    except (ValueError,OSError):
        return JSONResponse(status_code=503,content={"message":"Histórico de zonas indisponível."})

# Explicit, local-only event-linked OCR crops. No automatic forwarding.
@router.post("/alien-vision/plate-frames", dependencies=[Depends(require_role(["admin"]))])
async def alien_vision_plate_frames(request: AVRequest, body: dict = Body(...)):
    from frigate.api.auth import require_camera_access
    from frigate.api.av_plate_multiframe import validate_request, prepare
    import asyncio
    if av_standalone_settings_denied(request) or request.headers.get("x-csrf-token") != "1":
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    config = request.app.frigate_config
    try:
        event_id,camera = validate_request(body,config.cameras)
    except ValueError as e:
        return JSONResponse(status_code=400,content={"message":str(e)})
    await require_camera_access(camera,request=request)
    try:
        result = await asyncio.to_thread(prepare,event_id,camera,config)
        return JSONResponse(content=result,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})
    except ValueError as e:
        return JSONResponse(status_code=400,content={"message":str(e)})
    except OSError:
        return JSONResponse(status_code=503,content={"message":"Gravação local indisponível."})

# Local vehicle library; no images or personal identity inference.
from frigate.api.av_plates import public as av_plates_public, change as av_plates_change

@router.get("/alien-vision/plates", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_plates_get(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:return JSONResponse(content=av_plates_public())
    except (ValueError,OSError):return JSONResponse(status_code=500,content={"message":"Biblioteca indisponível."})

@router.put("/alien-vision/plates", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_plates_save(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request) or (body.get("action")=="confirm" and request.headers.get("x-csrf-token")!="1"):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:return JSONResponse(content=av_plates_change(body))
    except (ValueError,TypeError) as e:return JSONResponse(status_code=400,content={"message":str(e)})
    except OSError:return JSONResponse(status_code=500,content={"message":"Não foi possível guardar."})

# Explicitly mapped HA white-light modes, no alarm or arbitrary service proxy.
from frigate.api.av_lights import public as av_lights_public, save as av_lights_save, command as av_lights_command

@router.get("/alien-vision/lights", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lights_get(request: AVRequest, camera: str | None = None):
    if av_standalone_settings_denied(request):return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:return JSONResponse(content=av_lights_public(request.app.frigate_config.cameras,camera))
    except (ValueError,OSError):return JSONResponse(status_code=503,content={"message":"Controlo de luz indisponível."})

@router.put("/alien-vision/lights", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lights_save(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:return JSONResponse(content=av_lights_save(body,request.app.frigate_config.cameras))
    except (ValueError,TypeError) as e:return JSONResponse(status_code=400,content={"message":str(e)})
    except OSError:return JSONResponse(status_code=500,content={"message":"Não foi possível guardar."})

@router.post("/alien-vision/lights", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lights_command(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:return JSONResponse(content=av_lights_command(body,request.app.frigate_config.cameras))
    except (ValueError,TypeError) as e:return JSONResponse(status_code=400,content={"message":str(e)})
    except OSError:return JSONResponse(status_code=503,content={"message":"Controlo indisponível."})

# Object learning through the existing authenticated local NEXO agent.
from frigate.api.av_objects import connection_setup as av_object_setup, request as av_object_request

@router.get("/alien-vision/objects", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_objects_get(request: AVRequest, ip: str = ""):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:return JSONResponse(content=av_object_request(ip) if ip else av_object_setup())
    except (ValueError,OSError) as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/objects", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_objects_post(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        if set(body)!={"ip","request"}:raise ValueError("Pedido inválido.")
        if isinstance(body["request"],dict) and body["request"].get("action")=="validate" and request.headers.get("x-csrf-token")!="1":
            return JSONResponse(status_code=403,content={"message":"Explicit authenticated validation required."})
        return JSONResponse(content=av_object_request(body["ip"],body["request"]),headers={"Cache-Control":"no-store"})
    except (ValueError,OSError) as e:return JSONResponse(status_code=400,content={"message":str(e)})

# PTZ patrol, limited to verified exterior HA camera entities.
from frigate.api.av_patrol import public as av_patrol_public, save as av_patrol_save, pause as av_patrol_pause, start as av_patrol_start, control_public as av_patrol_control, toggle as av_patrol_toggle

@router.get("/alien-vision/patrol", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_patrol_get(request: AVRequest, camera: str | None = None, scope: str | None = None):
    if av_standalone_settings_denied(request):return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:
        cameras=request.app.frigate_config.cameras
        if av_environ.get("ALIEN_VISION_STANDALONE")=="1":
            from frigate.api import av_local_patrol as local
            return JSONResponse(content=local.control_public(camera,cameras) if camera else local.public(cameras,request.app.onvif,scope))
        return JSONResponse(content=av_patrol_control(camera,cameras) if camera else av_patrol_public(cameras))
    except (ValueError,OSError):return JSONResponse(status_code=503,content={"message":"Rondas indisponíveis."})

@router.put("/alien-vision/patrol", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_patrol_save(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:
        if av_environ.get("ALIEN_VISION_STANDALONE")=="1":
            from frigate.api import av_local_patrol as local
            return JSONResponse(content=local.save(body,request.app.frigate_config.cameras,request.app.onvif))
        return JSONResponse(content=av_patrol_save(body,request.app.frigate_config.cameras))
    except (ValueError,OSError,TypeError) as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/patrol", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_patrol_pause(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:
        if av_environ.get("ALIEN_VISION_STANDALONE")=="1":
            from frigate.api import av_local_patrol as local
            return JSONResponse(content=(local.toggle if "enabled" in body else local.pause)(body,request.app.frigate_config.cameras,request.app.onvif))
        return JSONResponse(content=(av_patrol_toggle if 'enabled' in body else av_patrol_pause)(body,request.app.frigate_config.cameras))
    except (ValueError,OSError,TypeError) as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.get("/alien-vision/osd", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_osd(request: AVRequest, camera: str):
    cameras = request.app.frigate_config.cameras
    if camera not in cameras or not cameras[camera].onvif.host:
        return JSONResponse(status_code=400,content={"status":"not_configured","profiles":[]})
    from frigate.api.av_osd import probe
    return JSONResponse(content=probe(request.app.onvif, camera))


# Camera Manager: explicit, read-only DVRIP diagnostic.
from frigate.api.av_camera_manager import inventory as av_camera_inventory, discover as av_camera_discover

@router.get("/alien-vision/camera-profile", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_profile(request: AVRequest, camera: str):
    from frigate.api import av_camera_profiles
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:return JSONResponse(content=av_camera_profiles.public(request.app.frigate_config,camera,owner=request.headers.get("remote-user")),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.put("/alien-vision/camera-profile", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_profile_save(request: AVRequest, body: dict = Body(...)):
    from frigate.api import av_camera_profiles
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:return JSONResponse(content=av_camera_profiles.save(request.app.frigate_config,body,owner=request.headers.get("remote-user")),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    except OSError:return JSONResponse(status_code=500,content={"message":"Não foi possível guardar o perfil."})

@router.get("/alien-vision/camera-manager", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_manager(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    return JSONResponse(content=av_camera_inventory(request.app.frigate_config.cameras))

@router.post("/alien-vision/camera-manager/probe", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_manager_probe(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    if set(body)!={"camera"} or not isinstance(body["camera"],str):
        return JSONResponse(status_code=400,content={"message":"Pedido inválido."})
    try:return JSONResponse(content=av_camera_discover(request.app.frigate_config.cameras,body["camera"]))
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.post("/alien-vision/camera-manager/reboot", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_manager_reboot(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_camera_manager import reboot
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    if set(body)!={"camera","ticket","confirmed"} or body["confirmed"] is not True:
        return JSONResponse(status_code=400,content={"message":"Confirma o reinício físico da câmara."})
    try:
        return JSONResponse(content=reboot(request.app.frigate_config.cameras,body["camera"],body["ticket"]),headers={"Cache-Control":"no-store"})
    except ValueError as e:
        return JSONResponse(status_code=400,content={"message":str(e)})


@router.post("/alien-vision/camera-manager/title", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_manager_title(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_camera_manager import change_title
    if set(body)!={"camera","expected","title","confirmed"} or body["confirmed"] is not True:
        return JSONResponse(status_code=400,content={"message":"Confirma a alteração explícita do título."})
    try:return JSONResponse(content=change_title(request.app.frigate_config.cameras,body["camera"],body["expected"],body["title"]))
    except (ValueError,UnicodeError) as e:return JSONResponse(status_code=400,content={"message":str(e)})


# Manual LAN camera discovery, limited to a configured camera's private /24.
from frigate.api.av_camera_scanner import inventory as av_scanner_inventory, scan as av_scanner_scan

@router.get("/alien-vision/camera-scanner", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_scanner(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    return JSONResponse(content=av_scanner_inventory(request.app.frigate_config.cameras))

@router.post("/alien-vision/camera-scanner", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_scan(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    if set(body)!={"subnet","confirmed"} or body["confirmed"] is not True:
        return JSONResponse(status_code=400,content={"message":"Confirma a pesquisa da tua rede local."})
    try:return JSONResponse(content=av_scanner_scan(request.app.frigate_config.cameras,body["subnet"]))
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.post("/alien-vision/camera-scanner/preview", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_camera_preview(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_camera_preview import source, frames
    from fastapi.responses import StreamingResponse
    config=request.app.frigate_config
    try:url=source(config.cameras,body)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    return StreamingResponse(frames(config.ffmpeg.ffmpeg_path,url),media_type="application/x-ndjson",
        headers={"Cache-Control":"no-store","X-Accel-Buffering":"no","X-Content-Type-Options":"nosniff"})


# Manual opt-in ALIEN AUDIO, through existing HA camera entities.
from frigate.api import av_audio

@router.get("/alien-vision/audio", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio(request: AVRequest):
    try:return JSONResponse(content=av_audio.inventory(request.app.frigate_config.cameras))
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.put("/alien-vision/audio", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_save(request: AVRequest, body: dict = Body(...)):
    try:return JSONResponse(content=av_audio.save(request.app.frigate_config.cameras,body))
    except (ValueError,OSError) as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/status", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_status(request: AVRequest, body: dict = Body(...)):
    if set(body)!={"camera"}:return JSONResponse(status_code=400,content={"message":"Pedido inválido."})
    try:return JSONResponse(content=av_audio.status(request.app.frigate_config.cameras,body["camera"]))
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/command", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_command(request: AVRequest, body: dict = Body(...)):
    try:return JSONResponse(content=av_audio.command(request.app.frigate_config.cameras,body,request.app.frigate_config.ffmpeg.ffmpeg_path))
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.post("/alien-vision/audio/playback-status", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_playback_status(request: AVRequest, body: dict = Body(...)):
    try:return JSONResponse(content=av_audio.playback_status(request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/native", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_native(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api import av_native_talk
    config=request.app.frigate_config
    try:return JSONResponse(content=av_native_talk.play(config.cameras,config.ffmpeg.ffmpeg_path,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/native-stop", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_native_stop(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api import av_native_talk
    try:return JSONResponse(content=av_native_talk.stop(request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/listen", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_listen(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_talk import listen
    from fastapi.responses import Response
    config=request.app.frigate_config
    try:audio=listen(config.cameras,config.ffmpeg.ffmpeg_path,body)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    return Response(content=audio,media_type="audio/wav",headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


@router.post("/alien-vision/audio/voices", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_voices(request: AVRequest, body: dict = Body(...)):
    try:return JSONResponse(content=av_audio.voice_options(request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/voice-save", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_voice_save(request: AVRequest, body: dict = Body(...)):
    try:return JSONResponse(content=av_audio.save_voice(request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/announce", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_announce(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_native_talk import announce
    config=request.app.frigate_config
    try:return JSONResponse(content=announce(config.cameras,config.ffmpeg.ffmpeg_path,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/alarm", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_alarm(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_native_talk import alarm
    config=request.app.frigate_config
    try:return JSONResponse(content=alarm(config.cameras,config.ffmpeg.ffmpeg_path,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/live", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_live(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_talk import live
    from fastapi.responses import StreamingResponse
    config=request.app.frigate_config
    try:chunks=live(config.cameras,config.ffmpeg.ffmpeg_path,body)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    # Prime one chunk so startup failures are returned as normal JSON errors.
    try:first=next(chunks)
    except (StopIteration,ValueError,OSError):
        chunks.close()
        return JSONResponse(status_code=409,content={"message":"Escuta indisponível ou ocupada."})
    def stream():
        try:
            yield first
            yield from chunks
        finally:chunks.close()
    return StreamingResponse(stream(),media_type="application/octet-stream",headers={"Cache-Control":"no-store","X-Accel-Buffering":"no","X-Content-Type-Options":"nosniff","X-Audio-Format":"pcm_s16le;rate=16000;channels=1"})

@router.get("/alien-vision/audio/stt", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_stt_status():
    from frigate.api.av_voice_stt import readiness
    return JSONResponse(content=readiness(),headers={"Cache-Control":"no-store"})

@router.post("/alien-vision/audio/stt", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_stt(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_voice_stt import transcribe
    config=request.app.frigate_config
    try:return JSONResponse(content=transcribe(config.cameras,config.ffmpeg.ffmpeg_path,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/audio/talk", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_audio_talk(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_native_talk import voice_message
    config=request.app.frigate_config
    try:return JSONResponse(content=voice_message(config.cameras,config.ffmpeg.ffmpeg_path,body))
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.post("/alien-vision/sd-index", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_sd_index(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_sd_index import query
    try:return JSONResponse(content=query(request.app.frigate_config.cameras,body),
        headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.post("/alien-vision/sd-download", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_sd_download(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_sd_transfer import download, export_mp4
    from fastapi.responses import StreamingResponse
    config=request.app.frigate_config
    fmt=body.get("format","native")
    body={k:v for k,v in body.items() if k!="format"}
    if fmt not in ("native","mp4","preview"):return JSONResponse(status_code=400,content={"message":"Formato inválido."})
    try:f,size=export_mp4(config.cameras,config.ffmpeg.ffmpeg_path,body,preview=fmt=="preview") if fmt!="native" else download(config.cameras,body)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    def chunks():
        try:
            while data:=f.read(65536):yield data
        finally:f.close()
    return StreamingResponse(chunks(),media_type="video/mp4" if fmt!="native" else "application/octet-stream",headers={"Content-Length":str(size),"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Content-Disposition":('inline; filename="sd-preview.mp4"' if fmt=="preview" else 'attachment; filename="recording.'+("mp4" if fmt=="mp4" else "dvrip")+'"')})

@router.post("/alien-vision/sd-storage", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_sd_storage(request: AVRequest, body: dict = Body(...)):
    from frigate.api.av_sd_transfer import storage
    try:return JSONResponse(content=storage(request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.post("/alien-vision/history-index", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_history_index(request: AVRequest, body: dict = Body(...)):
    from frigate.models import Recordings
    from frigate.api.av_history_preview import index_request,MAX_INDEX
    try:
        camera,a,b=index_request(request.app.frigate_config.cameras,body)
        with Recordings._meta.database.connection_context():
            rows=list(Recordings.select(Recordings.start_time,Recordings.end_time)
                .where((Recordings.camera==camera)&(Recordings.end_time>a)&(Recordings.start_time<b))
                .order_by(Recordings.start_time).limit(MAX_INDEX+1).dicts())
        if len(rows)>MAX_INDEX:raise ValueError("Demasiados segmentos neste intervalo.")
        return JSONResponse(content={"camera":camera,"after":a,"before":b,"segments":rows},headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})

@router.post("/alien-vision/history-segment", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_history_segment(request: AVRequest, body: dict = Body(...)):
    from frigate.models import Recordings
    from frigate.api.av_history_preview import segment_request,segment
    from fastapi.responses import StreamingResponse
    config=request.app.frigate_config
    try:
        camera,ts,mode=segment_request(config.cameras,body)
        with Recordings._meta.database.connection_context():
            row=(Recordings.select(Recordings.path,Recordings.start_time,Recordings.end_time)
                .where((Recordings.camera==camera)&(Recordings.start_time<=ts)&(Recordings.end_time>ts))
                .order_by(Recordings.start_time.desc()).first())
            if row is None:raise ValueError("Não existe gravação nesse instante.")
            path,start,end=row.path,float(row.start_time),float(row.end_time)
        f,size,begin,stop,offset=segment(config.ffmpeg.ffmpeg_path,path,start,end,ts,mode)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    def chunks():
        remaining=size
        try:
            while remaining>0:
                data=f.read(min(65536,remaining))
                if not data:break
                remaining-=len(data)
                yield data
        finally:f.close()
    return StreamingResponse(chunks(),media_type="video/mp4",headers={"Content-Length":str(size),"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-AV-Begin":str(begin),"X-AV-End":str(stop),"X-AV-Offset":str(offset)})

@router.post("/alien-vision/history-preview", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_history_preview(request: AVRequest, body: dict = Body(...)):
    from frigate.models import Recordings
    from frigate.api.av_history_preview import validate,render
    from fastapi.responses import StreamingResponse
    config=request.app.frigate_config
    try:
        camera,ts=validate(config.cameras,body)
        with Recordings._meta.database.connection_context():
            row=(Recordings.select(Recordings.path,Recordings.start_time,Recordings.end_time)
                .where((Recordings.camera==camera)&(Recordings.start_time<=ts)&(Recordings.end_time>ts))
                .order_by(Recordings.start_time.desc()).first())
            if row is None:raise ValueError("Não existe gravação local nesse instante.")
            path,offset,duration=row.path,float(ts-row.start_time),min(15.0,float(row.end_time-ts))
        f,size=render(config.ffmpeg.ffmpeg_path,path,offset,duration)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    def chunks():
        try:
            while data:=f.read(65536):yield data
        finally:f.close()
    return StreamingResponse(chunks(),media_type="video/mp4",headers={"Content-Length":str(size),"Cache-Control":"no-store"})

@router.post("/alien-vision/audio/preview", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_sound_preview(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_audio import preview_sound
    from fastapi.responses import Response
    try:data,kind=preview_sound(body)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    return Response(content=data,media_type=kind,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


@router.get("/alien-vision/stream-probe", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_stream_probe_inventory(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_stream_probe import inventory
    return JSONResponse(content=inventory(request.app.frigate_config),headers={"Cache-Control":"no-store"})

@router.post("/alien-vision/stream-probe", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_stream_probe(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_stream_probe import probe
    try:return JSONResponse(content=probe(request.app.frigate_config,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})


@router.get("/alien-vision/audio/library", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_sound_library(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_audio import sound_inventory
    try:return JSONResponse(content={"sounds":sound_inventory()},headers={"Cache-Control":"no-store"})
    except (ValueError,OSError):return JSONResponse(status_code=400,content={"message":"Biblioteca indisponível."})

@router.post("/alien-vision/audio/library", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_sound_manage(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_audio import sound_manage
    try:return JSONResponse(content=sound_manage(body,request.app.frigate_config.ffmpeg.ffmpeg_path),headers={"Cache-Control":"no-store"})
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    except OSError:return JSONResponse(status_code=409,content={"message":"Operação não confirmada. Atualiza a biblioteca e verifica os ficheiros."})

# Camera Lab uses the existing admin-only scanner and preview limits.
@router.post("/alien-vision/camera-lab/probe", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lab_probe(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_camera_scanner import lab_probe
    try:
        return JSONResponse(content=lab_probe(request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except ValueError as e:
        return JSONResponse(status_code=400,content={"message":str(e)})

@router.get("/alien-vision/camera-lab/streams", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lab_streams(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_camera_preview import lab_streams
    return JSONResponse(content={"streams":lab_streams(request.app.frigate_config)},headers={"Cache-Control":"no-store"})

@router.post("/alien-vision/camera-lab/stream", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lab_stream(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_camera_preview import lab_source, frames
    from fastapi.responses import StreamingResponse
    config=request.app.frigate_config
    try:
        url=lab_source(config,body)
    except ValueError as e:
        return JSONResponse(status_code=400,content={"message":str(e)})
    return StreamingResponse(frames(config.ffmpeg.ffmpeg_path,url),media_type="application/x-ndjson",
        headers={"Cache-Control":"no-store","X-Accel-Buffering":"no","X-Content-Type-Options":"nosniff"})

@router.post("/alien-vision/camera-lab/tapo", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lab_tapo(request: AVRequest, body: dict = Body(...)):
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_camera_preview import tapo_source,tapo_frames
    from fastapi.responses import StreamingResponse
    config=request.app.frigate_config
    try:url=tapo_source(config.cameras,body)
    except ValueError as e:return JSONResponse(status_code=400,content={"message":str(e)})
    return StreamingResponse(tapo_frames(config.ffmpeg.ffmpeg_path,url),media_type="application/x-ndjson",
        headers={"Cache-Control":"no-store","X-Accel-Buffering":"no","X-Content-Type-Options":"nosniff"})

@router.post("/alien-vision/camera-lab/tapo/add", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lab_tapo_add(request: AVRequest, body: dict = Body(...)):
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    from frigate.api.av_camera_enroll import enroll
    config=request.app.frigate_config
    try:
        path=AVPath(find_config_file())
        if path.parent != AVPath("/config") or path.name not in ("config.yml","config.yaml") or path.is_symlink():
            raise ValueError("Caminho de configuração inesperado.")
        result=enroll(config,body,path,FrigateConfig.parse_yaml,_restricted_go2rtc_response)
        return JSONResponse(content=result,headers={"Cache-Control":"no-store"})
    except ValueError as e:
        return JSONResponse(status_code=400,content={"success":False,"message":str(e)})
    except Exception:
        return JSONResponse(status_code=409,content={"success":False,"message":"Não foi possível confirmar a gravação. Verifica a configuração antes de repetir."})

@router.post("/alien-vision/camera-lab/ha-snapshot", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_lab_ha_snapshot(body: dict = Body(...)):
    from frigate.api.av_camera_preview import ha_snapshot
    from fastapi.responses import Response
    try:
        result=ha_snapshot(body)
    except ValueError as e:
        return JSONResponse(status_code=400,content={"message":str(e)})
    if result is None:
        return JSONResponse(status_code=502,content={"message":"Sem imagem HA. Confirma a entidade, permissões e estado da câmara."})
    mime,data=result
    return Response(content=data,media_type=mime,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


# Migration: encrypted export and read-only import preview; no live restore.
import base64 as av_migration_b64
from fastapi.responses import Response as AVMigrationResponse
from frigate.api import av_migration
_av_migration_lock = AVLock()

@router.post("/alien-vision/migration/export", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_migration_export(body: dict = Body(...)):
    if not _av_migration_lock.acquire(blocking=False):
        return JSONResponse(status_code=429, content={"message":"Migração ocupada."})
    try:
        if set(body) != {"password"}:
            raise ValueError("Invalid request")
        files = av_migration.collect()
        av_migration.inspect(files)
        blob = av_migration.pack(files, body["password"])
        return AVMigrationResponse(content=blob, media_type="application/zip", headers={
            "Content-Disposition": 'attachment; filename="ALIEN-VISION-config.zip"',
            "Cache-Control":"no-store", "X-Content-Type-Options":"nosniff"})
    except Exception:
        return JSONResponse(status_code=400, content={"message":"Não foi possível exportar. Verifica a configuração e a palavra-passe."})
    finally:
        _av_migration_lock.release()

@router.post("/alien-vision/migration/preview", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_migration_preview(body: dict = Body(...)):
    if not _av_migration_lock.acquire(blocking=False):
        return JSONResponse(status_code=429, content={"message":"Migração ocupada."})
    try:
        if set(body) != {"password", "bundle"} or not isinstance(body["bundle"], str) or len(body["bundle"]) > 12*1024*1024:
            raise ValueError("Invalid request")
        files = av_migration.unpack(av_migration_b64.b64decode(body["bundle"], validate=True), body["password"])
        return JSONResponse(content=av_migration.inspect(files), headers={"Cache-Control":"no-store"})
    except Exception:
        return JSONResponse(status_code=400, content={"message":"Pacote recusado. Verifica o formato ou a palavra-passe."})
    finally:
        _av_migration_lock.release()


# Linux Update Center. The web process has no host command execution capability.
from frigate.api.av_update import read_status as av_update_status, enqueue as av_update_enqueue

@router.get("/alien-vision/update", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_update_get(request: AVRequest):
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    return JSONResponse(content=av_update_status(),headers={"Cache-Control":"no-store"})

@router.post("/alien-vision/update", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_update_post(request: AVRequest, body: dict = Body(...)):
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(status_code=202,content=av_update_enqueue(body))
    except ValueError:
        return JSONResponse(status_code=400,content={"message":"Pedido de atualização inválido."})
    except (RuntimeError,OSError):
        return JSONResponse(status_code=409,content={"message":"Operação indisponível, ocupada ou não autorizada pelo anfitrião."})


# Native-admin, opt-in MCP transport; no new port or authentication bypass.
from frigate.api import av_mcp
from fastapi.responses import Response as AVResponse

def av_mcp_denied(request):
    return av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request)

@router.get("/alien-vision/detection-engine", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_detection_engine(request: AVRequest):
    if av_mcp_denied(request):
        return JSONResponse(status_code=403, content={"message":"Authenticated Linux administrator required."})
    data = av_mcp.diagnostics("vision_detection_settings", request.app.frigate_config,
                              request.app.stats_emitter.get_latest_stats(), vehicle_events=av_mcp.read_vehicle_events)
    return JSONResponse(content=data, headers={"Cache-Control":"no-store"})


@router.get("/alien-vision/mcp/settings", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_mcp_settings(request: AVRequest):
    if av_mcp_denied(request):
        return JSONResponse(status_code=403, content={"message":"Authenticated Linux administrator required."})
    return JSONResponse(content=av_mcp.settings(), headers={"Cache-Control":"no-store"})

@router.put("/alien-vision/mcp/settings", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_mcp_settings_save(request: AVRequest, body: dict = Body(...)):
    if av_mcp_denied(request) or request.headers.get("x-csrf-token") != "1":
        return JSONResponse(status_code=403, content={"message":"Authenticated Linux administrator and CSRF header required."})
    try:
        return JSONResponse(content=av_mcp.save_settings(body), headers={"Cache-Control":"no-store"})
    except ValueError:
        return JSONResponse(status_code=400, content={"message":"Pedido inválido."})
    except OSError:
        return JSONResponse(status_code=503, content={"message":"Não foi possível guardar a autorização."})

@router.post("/alien-vision/mcp/key", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_mcp_key(request: AVRequest, body: dict = Body(...)):
    if av_mcp_denied(request) or request.headers.get("x-csrf-token") != "1":
        return JSONResponse(status_code=403, content={"message":"Authenticated Linux administrator and CSRF header required."})
    try:
        return JSONResponse(content=av_mcp.rotate_key(body), headers={"Cache-Control":"no-store"})
    except ValueError:
        return JSONResponse(status_code=400, content={"message":"MCP desativado ou pedido inválido."})
    except OSError:
        return JSONResponse(status_code=503, content={"message":"Não foi possível gerar a chave."})

def av_mcp_rpc_denied(request):
    if (av_environ.get("ALIEN_VISION_STANDALONE") != "1"
            or not request.app.frigate_config.auth.enabled
            or not av_mcp.enabled() or "origin" in request.headers):
        return True
    if request.headers.get("remote-role") == av_mcp.KEY_ROLE:
        return (request.headers.get("remote-user") != av_mcp.KEY_ROLE
                or request.headers.get("x-forwarded-proto") != "https"
                or not av_mcp.key_authorized(request.headers.get("authorization"),
                    request.headers.get("x-original-url"),request.method))
    return av_mcp_denied(request)

@router.get("/alien-vision/mcp")
def alien_vision_mcp_stream(request: AVRequest):
    if av_mcp_rpc_denied(request):
        return JSONResponse(status_code=403, content={"message":"MCP unavailable or not authorized."})
    return AVResponse(status_code=405, headers={"Allow":"POST","Cache-Control":"no-store"})

@router.post("/alien-vision/mcp")
async def alien_vision_mcp_rpc(request: AVRequest):
    if av_mcp_rpc_denied(request):
        return JSONResponse(status_code=403, content={"message":"MCP unavailable or not authorized."})
    if request.headers.get("content-type","").split(";")[0].strip().lower() != "application/json":
        return AVResponse(status_code=415)
    accept=request.headers.get("accept","")
    if not all(t in accept.lower() for t in ("application/json","text/event-stream")):
        return AVResponse(status_code=406)
    protocol=request.headers.get("mcp-protocol-version","2025-03-26")
    if protocol not in av_mcp.VERSIONS:
        return AVResponse(status_code=400)
    raw=bytearray()
    try:
        async for part in request.stream():
            if len(raw)+len(part)>av_mcp.MAX_BODY:
                return AVResponse(status_code=413)
            raw.extend(part)
        body=json.loads(raw)
    except (ValueError,TypeError):
        return JSONResponse(status_code=400,content={"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Parse error"}})
    def run(name):
        return av_mcp.diagnostics(name,request.app.frigate_config,request.app.stats_emitter.get_latest_stats(),
                                  registry=__import__("frigate.api.av_agent_registry",fromlist=["diagnostic_read"]).diagnostic_read,dispatch=__import__("frigate.api.av_dispatch",fromlist=["diagnostic_config"]).diagnostic_config,
                                  update=av_update_status,vehicle_events=av_mcp.read_vehicle_events,
                                  recording_intervals=av_mcp.read_recording_intervals)
    result=await asyncio.to_thread(av_mcp.rpc,body,run,protocol)
    if result is None:
        return AVResponse(status_code=202,headers={"Cache-Control":"no-store"})
    return JSONResponse(content=result,headers={"Cache-Control":"no-store"})

from frigate.api.av_face_settings import inventory as av_face_inventory, save as av_face_save

@router.get("/alien-vision/face-hd", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_face_hd_get(request: AVRequest):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    return JSONResponse(content=av_face_inventory(request.app.frigate_config),headers={"Cache-Control":"no-store"})

@router.put("/alien-vision/face-hd", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_face_hd_put(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_face_save(body,request.app.frigate_config))
    except (ValueError,TypeError):
        return JSONResponse(status_code=400,content={"message":"Configuração facial inválida ou stream HD indisponível."})
    except OSError:
        return JSONResponse(status_code=500,content={"message":"Não foi possível guardar."})

# Shared Home Assistant connection and per-camera read-only sensor overlay.
from frigate.api import av_ha_link

@router.get("/alien-vision/ha-link", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_ha_link_get(request: AVRequest, view: str = "config", camera: str = ""):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:
        cameras=request.app.frigate_config.cameras
        if view=="config": result=av_ha_link.public(cameras)
        elif view=="entities": result=av_ha_link.entities()
        elif view=="video":
            from frigate.api import av_osd_stream
            result=av_osd_stream.public(request.app.frigate_config)
        elif view=="health":
            from frigate.api import av_osd_stream
            result=av_osd_stream.bridge_health(request.app.frigate_config)
        elif view=="probe":
            from frigate.api import av_osd_stream
            result=av_osd_stream.diagnose(request.app.frigate_config,camera)
        elif view=="overlay": result=av_ha_link.overlay(cameras,camera.split(",")[:25] if camera else [])
        else: raise ValueError("Consulta inválida.")
        return JSONResponse(content=result,headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,TypeError,KeyError) as err:
        return JSONResponse(status_code=400,content={"message":str(err) if isinstance(err,ValueError) else "Integração HA indisponível."})

@router.put("/alien-vision/ha-link", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_ha_link_put(request: AVRequest, body: dict = Body(...)):
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:
        if set(body)!={"action","value"}:raise ValueError("Pedido inválido.")
        cameras=request.app.frigate_config.cameras
        if body["action"]=="connect": result=av_ha_link.connect(body["value"],cameras)
        elif body["action"]=="camera": result=av_ha_link.save_camera(body["value"],cameras)
        elif body["action"]=="video":
            from frigate.api import av_osd_stream
            result=av_osd_stream.save(request.app.frigate_config,body["value"])
        else:raise ValueError("Operação inválida.")
        return JSONResponse(content=result,headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,TypeError,KeyError) as err:
        return JSONResponse(status_code=400,content={"message":str(err) if isinstance(err,ValueError) else "Integração HA indisponível."})

# Direct device settings use an explicit fixed protocol field allowlist.
@router.get("/alien-vision/device-settings", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_device_settings_get(request: AVRequest, camera: str, section: str):
    from frigate.api import av_device_settings as device
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:return JSONResponse(content=device.execute(request.app.frigate_config.cameras,camera,section),headers={"Cache-Control":"no-store"})
    except ValueError as err:return JSONResponse(status_code=400,content={"message":str(err)})

@router.put("/alien-vision/device-settings", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_device_settings_put(request: AVRequest, body: dict = Body(...)):
    from frigate.api import av_device_settings as device
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:return JSONResponse(content=device.change(request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except ValueError as err:return JSONResponse(status_code=400,content={"message":str(err)})

@router.post("/alien-vision/vendor-native", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_vendor_native(request: AVRequest, body: dict = Body(...)):
    from frigate.api import av_vendor_control
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request) or not request.cookies.get(request.app.frigate_config.auth.cookie_name,""):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        return JSONResponse(content=av_vendor_control.execute(request.app.frigate_config,body,request.headers.get("remote-user")),headers={"Cache-Control":"no-store"})
    except ValueError as err:return JSONResponse(status_code=400,content={"message":str(err)},headers={"Cache-Control":"no-store"})
    except (OSError,TypeError,KeyError):return JSONResponse(status_code=400,content={"message":"Controlo físico indisponível."},headers={"Cache-Control":"no-store"})

@router.post("/alien-vision/tapo-native", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_tapo_native(request: AVRequest, body: dict = Body(...)):
    from frigate.api import av_tapo_native
    if av_environ.get("ALIEN_VISION_STANDALONE") != "1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        import hashlib
        # Nginx verifies the Frigate cookie before forwarding the admin identity.
        # Binding to the actual cookie prevents reuse by a different browser.
        token=request.cookies.get(request.app.frigate_config.auth.cookie_name,"")
        if not token:
            return JSONResponse(status_code=403,content={"message":"Sessão de navegador necessária."})
        scope=hashlib.sha256((request.headers.get("remote-user","")+"\0"+token).encode()).hexdigest()
        return JSONResponse(content=av_tapo_native.session_operation(request.app.frigate_config,body,scope,request.headers.get("remote-user")),headers={"Cache-Control":"no-store"})
    except ValueError as err:
        return JSONResponse(status_code=400,content={"message":str(err)},headers={"Cache-Control":"no-store"})
    except (OSError,TypeError,KeyError):
        return JSONResponse(status_code=400,content={"message":"Controlo Tapo indisponível."},headers={"Cache-Control":"no-store"})

@router.get("/alien-vision/ha-camera-controls", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_ha_camera_controls_get(request: AVRequest, camera: str, discover: bool = False, ptz: bool = False):
    from frigate.api import av_ha_camera_controls as controls
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:return JSONResponse(content=controls.ptz_public(request.app.frigate_config.cameras,camera) if ptz else controls.public(request.app.frigate_config.cameras,camera,discover),headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,TypeError,KeyError) as err:return JSONResponse(status_code=400,content={"message":str(err) if isinstance(err,ValueError) else "Controlos HA indisponíveis."})

@router.put("/alien-vision/ha-camera-controls", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_ha_camera_controls_put(request: AVRequest, body: dict = Body(...)):
    from frigate.api import av_ha_camera_controls as controls
    if av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated administrator required."})
    try:
        if set(body)!={"action","value"}:raise ValueError("Pedido inválido.")
        cameras=request.app.frigate_config.cameras
        if body["action"]=="associate":result=controls.associate(cameras,body["value"])
        elif body["action"]=="change":result=controls.change(cameras,body["value"])
        elif body["action"]=="ptz":result=controls.ptz_press(cameras,body["value"])
        else:raise ValueError("Operação inválida.")
        return JSONResponse(content=result,headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,TypeError,KeyError) as err:return JSONResponse(status_code=400,content={"message":str(err) if isinstance(err,ValueError) else "Controlos HA indisponíveis."})

# Neural AI Lab: standalone Linux only, authenticated administrator, bounded upload.
import asyncio as av_neural_asyncio
from frigate.api import av_neural

@router.get("/alien-vision/neural", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_neural_status(request: AVRequest, result: bool = False):
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    return JSONResponse(content=av_neural.public(request.headers.get("remote-user"),request.app.frigate_config.cameras,result),headers={"Cache-Control":"no-store"})

@router.post("/alien-vision/neural/run", dependencies=[Depends(require_role(["admin"]))])
async def alien_vision_neural_run(request: AVRequest,camera: str,model: str,device: str,kind: str,confidence: float,fps: int,classes: str,benchmark: bool = False,start_s: float = 0.0,end_s: float | None = None):
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    job=None
    try:
        if request.headers.get("x-csrf-token")!="1": raise ValueError("CSRF inválido.")
        limit=av_neural.MAX_BYTES.get(kind,0)
        length=int(request.headers.get("content-length","0"))
        if not 0<length<=limit or request.headers.get("content-type","").split(";")[0]!=("image/jpeg" if kind=="snapshot" else "video/mp4"):
            raise ValueError("Tipo ou tamanho de ficheiro inválido.")
        job=av_neural.reserve(request.headers.get("remote-user"),camera,model,device,kind,confidence,fps,classes.split(","),request.app.frigate_config.cameras,benchmark,start_s,end_s)
        async def receive():
            total=0
            with (job["folder"]/"input").open("xb") as f:
                async for chunk in request.stream():
                    total+=len(chunk)
                    if total>length: raise ValueError("Ficheiro demasiado grande.")
                    f.write(chunk)
            if total!=length: raise ValueError("Ficheiro incompleto.")
        await av_neural_asyncio.wait_for(receive(),timeout=30)
        av_neural.start(job)
        return JSONResponse(content={"id":job["id"],"state":"running"},status_code=202)
    except (ValueError,TypeError,RuntimeError,OSError,av_neural_asyncio.TimeoutError) as e:
        if job is not None: av_neural.finish(job,"error","Pedido interrompido.")
        return JSONResponse(status_code=409 if isinstance(e,(RuntimeError,BlockingIOError)) else 400,content={"message":"Pedido recusado. Confirma os parâmetros, o motor e se existe outra análise."})
    except BaseException:
        if job is not None: av_neural.finish(job,"error","Pedido interrompido.")
        raise

@router.post("/alien-vision/neural/cancel", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_neural_cancel(request: AVRequest):
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request) or request.headers.get("x-csrf-token")!="1":
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try: av_neural.cancel(request.headers.get("remote-user"))
    except ValueError as e: return JSONResponse(status_code=400,content={"message":str(e)})
    return JSONResponse(content={"accepted":True})

@router.get("/alien-vision/neural/profile", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_neural_profile_get(request: AVRequest,camera: str):
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try: return JSONResponse(content=av_neural.profile(camera,request.app.frigate_config.cameras),headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,TypeError,KeyError): return JSONResponse(status_code=400,content={"message":"Perfil indisponível."})

@router.put("/alien-vision/neural/profile", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_neural_profile_put(request: AVRequest,camera: str,body: dict = Body(...)):
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request) or request.headers.get("x-csrf-token")!="1":
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try: return JSONResponse(content=av_neural.profile(camera,request.app.frigate_config.cameras,body),headers={"Cache-Control":"no-store"})
    except (ValueError,OSError,TypeError,KeyError): return JSONResponse(status_code=400,content={"message":"Perfil inválido ou indisponível."})

@router.get("/alien-vision/neural/live", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_neural_live_status(request: AVRequest,camera: str="",report_id: str | None=None):
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request):
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    return JSONResponse(content=av_neural.live_status(request.headers.get("remote-user"),request.app.frigate_config,camera,report_id),headers={"Cache-Control":"no-store"})

@router.post("/alien-vision/neural/live", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_neural_live_control(request: AVRequest,body: dict=Body(...)):
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request) or request.headers.get("x-csrf-token")!="1":
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        owner=request.headers.get("remote-user")
        if body=={"action":"stop"}:av_neural.stop_live(owner);return JSONResponse(content={"accepted":True})
        return JSONResponse(content=av_neural.start_live(owner,request.app.frigate_config,body),status_code=202)
    except (ValueError,TypeError,KeyError,OSError,RuntimeError) as e:
        return JSONResponse(status_code=409 if isinstance(e,RuntimeError) else 400,content={"message":str(e) if isinstance(e,ValueError) else "Motor ocupado ou indisponível."})

@router.post("/alien-vision/face-lab", dependencies=[Depends(require_role(["admin"]))])
async def alien_vision_face_lab(request: AVRequest):
    from frigate.api import av_face_lab
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request) or request.headers.get("x-csrf-token")!="1":
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    config=request.app.frigate_config
    if not config.face_recognition.enabled:
        return JSONResponse(status_code=400,content={"message":"Reconhecimento facial global desativado."})
    try:
        kind=request.headers.get("content-type","").split(";")[0]
        length=int(request.headers.get("content-length","0"))
        if kind not in av_face_lab.FORMATS or not 0<length<=av_face_lab.MAX_BYTES:raise ValueError("Formato ou tamanho inválido (máximo 24 MiB).")
        async def receive():
            data=bytearray()
            async for chunk in request.stream():
                if len(data)+len(chunk)>length:raise ValueError("Ficheiro demasiado grande.")
                data.extend(chunk)
            if len(data)!=length:raise ValueError("Ficheiro incompleto.")
            return bytes(data)
        data=await av_neural_asyncio.wait_for(receive(),timeout=30)
        report=await av_neural_asyncio.to_thread(av_face_lab.analyze,data,kind,config.ffmpeg.ffmpeg_path)
        return JSONResponse(content=report,headers={"Cache-Control":"no-store"})
    except (ValueError,RuntimeError,OSError,av_neural_asyncio.TimeoutError) as e:
        return JSONResponse(status_code=409 if isinstance(e,RuntimeError) else 400,content={"message":str(e) if isinstance(e,(ValueError,RuntimeError)) else "Teste facial indisponível."})

@router.post("/alien-vision/neural/speed", dependencies=[Depends(require_role(["admin"]))])
def alien_vision_neural_speed(request: AVRequest,body: dict=Body(...)):
    from frigate.api.av_speed_lab import estimate
    if av_environ.get("ALIEN_VISION_STANDALONE")!="1" or av_standalone_settings_denied(request) or request.headers.get("x-csrf-token")!="1":
        return JSONResponse(status_code=403,content={"message":"Authenticated Linux administrator required."})
    try:
        if set(body)!={"job_id","points","width_m","length_m","fixed_camera"}:raise ValueError("Pedido inválido.")
        with av_neural.LOCK:
            av_neural.clean_expired()
            j=av_neural.JOB
            if not j or j["owner"]!=request.headers.get("remote-user") or j["id"]!=body["job_id"] or j["kind"]!="video" or j["state"]!="complete":raise ValueError("Analisa primeiro o vídeo nesta sessão.")
            report=j["result"]
        return JSONResponse(content=estimate(report,body["points"],body["width_m"],body["length_m"],body["fixed_camera"]),headers={"Cache-Control":"no-store"})
    except (ValueError,TypeError,KeyError) as err:
        return JSONResponse(status_code=400,content={"message":str(err) if isinstance(err,ValueError) else "Calibração inválida."})
