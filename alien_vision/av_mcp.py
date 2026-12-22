"""Opt-in local MCP diagnostics. No images, credentials, command or config writes."""
import json
import logging
import math
import os
import re
import stat
import tempfile
import time
from pathlib import Path
from threading import Lock

PATH = Path("/config/av_mcp.json")
LOCK = Lock()
LOGGER = logging.getLogger(__name__)
VERSIONS = ("2025-03-26", "2025-06-18", "2025-11-25")
MAX_BODY = 16384
TOOLS = {
    "vision_status": "Estado do servidor, versão e contagem de câmaras; não é teste de precisão.",
    "vision_cameras": "FPS e estado da deteção por câmara, sem imagens ou URLs.",
    "vision_detection_settings": "Filtros de veículos e resolução atualmente configurados; leitura apenas.",
    "vision_engines": "Tipos de detetor e tempos de inferência; não é benchmark.",
    "vision_faces_status": "Estado da configuração facial local, sem nomes de pessoas, imagens ou identidades.",
    "vision_ocr_status": "Modo e autorização de encaminhamento OCR; sem matrículas ou eventos individuais.",
    "vision_nexo_status": "Contagem de servidores registados; não confirma a ligação remota.",
    "vision_update_status": "Estado e idade da fila de atualização; não executa pedidos.",
}
SCHEMA = {"type":"object","properties":{},"additionalProperties":False}


def enabled():
    try:
        fd = os.open(PATH, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return False
            data = f.read(129)
        value = json.loads(data) if len(data) <= 128 else None
        return isinstance(value, dict) and set(value) == {"enabled"} and value["enabled"] is True
    except (OSError, ValueError, TypeError):
        return False


def settings():
    return {"enabled": enabled(), "scope": "read_only", "remote_oauth": False,
            "protocol_versions": list(VERSIONS), "tools": list(TOOLS)}


def save_settings(body):
    if (not isinstance(body, dict) or set(body) != {"enabled", "confirmed"}
            or type(body["enabled"]) is not bool or body["confirmed"] is not True):
        raise ValueError("Pedido inválido.")
    with LOCK:
        fd, tmp = tempfile.mkstemp(prefix=".av-mcp-", dir=PATH.parent)
        try:
            with os.fdopen(fd, "w") as f:
                json.dump({"enabled": body["enabled"]}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, PATH)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        LOGGER.info("ALIEN VISION MCP read-only access enabled=%s", body["enabled"])
    return settings()


def number(value):
    return value if type(value) in (float, int) and math.isfinite(value) else None


def boolean(value):
    return value if type(value) is bool else None


def label(value):
    # Only bounded ordinary identifiers; no arbitrary configuration strings.
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", value) else None


def version(value):
    return value if isinstance(value,str) and re.fullmatch(r"[0-9][A-Za-z0-9_.+-]{0,63}",value) else None


def diagnostics(name, config, stats, *, registry=None, dispatch=None, update=None):
    stats = stats if isinstance(stats, dict) else {}
    service = stats.get("service") or {}
    stamp = number(service.get("last_updated"))
    fresh = stamp is not None and 0 <= time.time()-stamp <= 180
    cameras = config.cameras
    if name == "vision_status":
        return {"version": version(os.environ.get("ALIEN_VISION_VERSION")),
                "upstream_version": version(service.get("version")),
                "uptime_s": number(service.get("uptime")), "camera_count": len(cameras),
                "stats_fresh": fresh, "sample_at": stamp}
    if name == "vision_cameras":
        result = []
        for key, c in list(sorted(cameras.items()))[:128]:
            safe = label(key)
            if safe is None:
                continue
            row = (stats.get("cameras") or {}).get(key) or {} if fresh else {}
            result.append({"camera":safe,"enabled":boolean(c.enabled),
                           "detect_enabled":boolean(c.detect.enabled),
                           **{k:number(row.get(k)) for k in ("camera_fps","process_fps","detection_fps","skipped_fps")}})
        return {"stats_fresh":fresh,"cameras":result,"camera_count":len(cameras)}
    if name == "vision_detection_settings":
        result = []
        for key,c in list(sorted(cameras.items()))[:128]:
            safe = label(key)
            if safe is None:
                continue
            filters = {}
            for k in ("car","truck","bus","motorcycle","bicycle"):
                f = c.objects.filters.get(k)
                if f is not None:
                    filters[k] = {x:number(getattr(f,x,None)) for x in ("min_area","max_area","min_score","threshold")}
            result.append({"camera":safe,"detect_enabled":boolean(c.detect.enabled),
                           "width":number(c.detect.width),"height":number(c.detect.height),
                           "fps":number(c.detect.fps),"tracked_vehicle_classes":[k for k in ("car","truck","bus","motorcycle","bicycle") if k in c.objects.track],
                           "filters":filters})
        return {"cameras":result,"camera_count":len(cameras),"historical_configuration":False}
    if name == "vision_engines":
        result=[]
        for key,d in list(sorted(config.detectors.items()))[:16]:
            if label(key) is None:
                continue
            sample=(stats.get("detectors") or {}).get(key) or {} if fresh else {}
            result.append({"name":label(key),"type":label(getattr(d.type,"value",d.type)),
                           "inference_ms":number(sample.get("inference_speed"))})
        return {"detectors":result,"stats_fresh":fresh}
    if name == "vision_faces_status":
        return {"local_enabled":boolean(config.face_recognition.enabled),
                "enabled_camera_count":sum(c.face_recognition.enabled is True for c in cameras.values()),
                "remote_face_available":False,"engine_tested":False}
    if name == "vision_ocr_status":
        reg=registry()
        mode=reg.get("processing_mode")
        cfg=dispatch()
        return {"mode":mode if mode in ("A","B","local") else None,
                "dispatch_enabled":cfg.get("enabled") is True and cfg.get("standalone_confirmed") is True and mode in ("A","B"),
                "configured_camera_count":len(cfg["cameras"]) if isinstance(cfg.get("cameras"),list) else None,
                "local_lpr_enabled":boolean(config.lpr.enabled)}
    if name == "vision_nexo_status":
        servers=registry().get("servers",[])
        return {"registered":len(servers),"keys_configured":sum(s.get("key_configured") is True for s in servers),
                "connection_tested":False,"face_remote_available":False}
    if name == "vision_update_status":
        state=update()
        return {"available":boolean(state.get("available")),
                "pending":boolean(state.get("pending")),"stale":boolean(state.get("stale")),
                "host_age_s":number(state.get("host_age_s")),"pending_age_s":number(state.get("pending_age_s")),
                "candidate":version(state.get("candidate")),"verified":boolean(state.get("verified"))}
    raise ValueError("Unknown tool")


def rpc(body, run, protocol="2025-03-26"):
    """Bounded stateless JSON-RPC for the legacy MCP lifecycle, JSON replies only."""
    def error(code, message, ident=None):
        return {"jsonrpc":"2.0","id":ident,"error":{"code":code,"message":message}}
    if not isinstance(body,dict) or body.get("jsonrpc")!="2.0" or not isinstance(body.get("method"),str):
        return error(-32600,"Invalid request")
    ident=body.get("id")
    if "id" in body and (type(ident) not in (int,str) or isinstance(ident,str) and len(ident)>128):
        return error(-32600,"Invalid id")
    method=body["method"]
    params=body.get("params",{})
    if not isinstance(params,dict):
        return error(-32602,"Invalid params",ident)
    if "id" not in body:
        if method in ("notifications/initialized","notifications/cancelled"):
            return None
        return error(-32600,"Invalid notification")
    def result(data):
        return {"jsonrpc":"2.0","id":ident,"result":data}
    if method=="initialize":
        requested=params.get("protocolVersion")
        if not isinstance(requested,str):
            return error(-32602,"Invalid protocol version",ident)
        return result({"protocolVersion":requested if requested in VERSIONS else VERSIONS[-1],
                       "capabilities":{"tools":{}},"serverInfo":{"name":"ALIEN VISION","version":"0.1"},
                       "instructions":"Read-only diagnostics. No images, configuration changes or maintenance actions."})
    if protocol not in VERSIONS:
        return error(-32602,"Unsupported protocol version",ident)
    if method=="ping":
        return result({})
    if method=="tools/list":
        if params:
            return error(-32602,"Invalid params",ident)
        return result({"tools":[{"name":k,"description":v,"inputSchema":SCHEMA,
                                  "annotations":{"readOnlyHint":True,"destructiveHint":False,"openWorldHint":False}} for k,v in TOOLS.items()]})
    if method!="tools/call":
        return error(-32601,"Method not found",ident)
    name=params.get("name")
    if not isinstance(name,str) or name not in TOOLS or set(params)-{"name","arguments","_meta"} or params.get("arguments",{})!={}:
        return error(-32602,"Unknown tool or invalid arguments",ident)
    try:
        data=run(name)
        payload=json.dumps(data,ensure_ascii=False,allow_nan=False)
        LOGGER.info("ALIEN VISION MCP tool=%s success=true",name)
        return result({"content":[{"type":"text","text":payload}],"isError":False})
    except Exception:
        LOGGER.warning("ALIEN VISION MCP tool=%s success=false",name)
        return result({"content":[{"type":"text","text":"Diagnóstico indisponível."}],"isError":True})
