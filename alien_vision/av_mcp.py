"""Opt-in local MCP diagnostics. No images, credentials, command or config writes."""
import json
import hashlib
import hmac
import secrets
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
    "vision_camera_health": "Saúde do fluxo de vídeo de todas as câmaras, independentemente da deteção de veículos; amostra e contadores agregados.",
    "vision_system_health": "CPU, memória, GPU e armazenamento a partir de estatísticas recentes; sem caminhos ou processos privados.",
    "vision_recognition_metrics": "Tempos e taxas nativas de processamento facial e OCR local; não são métricas de precisão.",
    "vision_tracking_status": "Configuração agregada de zonas, distâncias e gravação; sem coordenadas nem validação física.",
    "vision_recording_health": "Cobertura agregada dos segmentos retidos na base de dados na última hora; não confirma reprodução nem falhas físicas.",
    "vision_cameras": "FPS e estado da deteção por câmara, sem imagens ou URLs.",
    "vision_detection_settings": "Filtros, contadores agregados de rejeições antes do tracking, saúde atual e eventos de veículos retidos nas últimas 24 horas; leitura apenas.",
    "vision_engines": "Tipos de detetor e tempos de inferência; não é benchmark.",
    "vision_faces_status": "Estado da configuração facial local, sem nomes de pessoas, imagens ou identidades.",
    "vision_ocr_status": "Modo e autorização de encaminhamento OCR; sem matrículas ou eventos individuais.",
    "vision_nexo_status": "Contagem de servidores registados; não confirma a ligação remota.",
    "vision_update_status": "Estado e idade da fila de atualização; não executa pedidos.",
}
SCHEMA = {"type":"object","properties":{},"additionalProperties":False}


KEY_TTL = 7 * 86400
KEY_TTL_CHOICES = (7, 30, 90, 365)
KEY_PREFIX = "avmcp_"
KEY_ROLE = "av_mcp_reader"
KEY_URL = "/api/alien-vision/mcp"


def _read():
    """Never follow links, accept only bounded exact-schema records."""
    try:
        fd = os.open(PATH, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return {"enabled": False}
            data = f.read(513)
        value = json.loads(data) if len(data) <= 512 else None
        if not isinstance(value, dict) or type(value.get("enabled")) is not bool:
            return {"enabled": False}
        if set(value) == {"enabled"}:
            return value
        if (set(value) == {"enabled", "digest", "expires_at"}
                and value["enabled"] is True and isinstance(value["digest"], str)
                and re.fullmatch(r"[a-f0-9]{64}", value["digest"])
                and type(value["expires_at"]) is int):
            return value
    except (OSError, ValueError, TypeError):
        pass
    return {"enabled": False}


def enabled():
    return _read()["enabled"]


def settings():
    record = _read()
    expires = record.get("expires_at")
    now = time.time()
    active = bool(record["enabled"] and expires and expires > now)
    return {"enabled": record["enabled"], "scope": "read_only", "remote_oauth": False,
            "key_active": active, "key_expires_at": expires,
            "key_remaining_seconds": max(0, int(expires-now)) if expires is not None else None,
            "key_ttl_days_choices": list(KEY_TTL_CHOICES), "default_key_ttl_days": 7,
            "protocol_versions": list(VERSIONS), "tools": list(TOOLS)}


def _write(record):
    fd, tmp = tempfile.mkstemp(prefix=".av-mcp-", dir=PATH.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(record, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, PATH)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def save_settings(body):
    if (not isinstance(body, dict) or set(body) != {"enabled", "confirmed"}
            or type(body["enabled"]) is not bool or body["confirmed"] is not True):
        raise ValueError("Pedido inválido.")
    with LOCK:
        # Revocation and re-enabling both invalidate the old dedicated key.
        _write({"enabled": body["enabled"]})
        LOGGER.info("ALIEN VISION MCP read-only access enabled=%s", body["enabled"])
    return settings()


def rotate_key(body):
    if (not isinstance(body,dict) or set(body) not in ({"confirmed"},{"confirmed","ttl_days"})
            or body["confirmed"] is not True):
        raise ValueError("Pedido inválido.")
    days = body.get("ttl_days", 7)
    if type(days) is not int or days not in KEY_TTL_CHOICES:
        raise ValueError("Validade inválida.")
    with LOCK:
        if not enabled():
            raise ValueError("MCP disabled")
        token=KEY_PREFIX+secrets.token_urlsafe(32)
        _write({"enabled":True,"digest":hashlib.sha256(token.encode()).hexdigest(),
                "expires_at":int(time.time())+days*86400})
        LOGGER.info("ALIEN VISION MCP dedicated read-only key rotated")
        return {**settings(),"key":token}


def key_authorized(authorization, original_url, original_method):
    # A dedicated key is never a native JWT, and cannot authorize any other URI.
    if original_url != KEY_URL or original_method not in ("GET","POST"):
        return False
    if not isinstance(authorization,str) or not re.fullmatch(r"Bearer avmcp_[A-Za-z0-9_-]{43}",authorization):
        return False
    record=_read()
    if not record["enabled"] or record.get("expires_at",0)<=time.time():
        return False
    digest=hashlib.sha256(authorization[7:].encode()).hexdigest()
    return hmac.compare_digest(record["digest"],digest)


def number(value):
    return value if type(value) in (float, int) and math.isfinite(value) else None


def boolean(value):
    return value if type(value) is bool else None


def label(value):
    # Only bounded ordinary identifiers; no arbitrary configuration strings.
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", value) else None


def version(value):
    return value if isinstance(value,str) and re.fullmatch(r"[0-9][A-Za-z0-9_.+-]{0,63}",value) else None


VEHICLE_CLASSES = ("car","truck","bus","motorcycle","bicycle")
def fps_value(value):
    v=number(value)
    return v if v is not None and v>=0 else None


def vehicle_health(camera, sample, fresh, tracked):
    """Current observation only. Idle inference is not a detection failure."""
    row=sample if fresh and isinstance(sample,dict) else {}
    target=fps_value(camera.detect.fps)
    incoming,processing,inference=(fps_value(row.get(k)) for k in ("camera_fps","process_fps","detection_fps"))
    skipped=fps_value(row.get("skipped_fps"))
    runtime=row.get("detection_enabled")
    if camera.enabled is False:
        state="camera_disabled"
    elif camera.detect.enabled is False:
        state="detection_disabled"
    elif camera.detect.enabled is not True:
        state="configuration_unknown"
    elif not tracked:
        state="no_vehicle_classes"
    elif not fresh or not row:
        state="stats_unavailable"
    elif runtime is False or type(runtime) is int and runtime==0:
        state="runtime_detection_disabled"
    elif incoming is None or processing is None:
        state="fps_unknown"
    elif incoming==0:
        state="no_input"
    elif processing==0:
        state="no_processing"
    elif target and incoming<target*.8:
        state="input_below_target"
    elif processing<incoming*.8:
        state="processing_below_input"
    elif inference is None:
        state="inference_unknown"
    elif inference==0:
        state="video_ok_no_inference_sample"
    else:
        state="video_ok_inference_observed"
    return {"state":state,"stats_fresh":fresh,"target_fps":target,
            "camera_fps":incoming,"process_fps":processing,"detection_fps":inference,
            "skipped_fps":skipped,
            "stalls_last_hour":fps_value(row.get("stalls_last_hour")),
            "reconnects_last_hour":fps_value(row.get("reconnects_last_hour"))}


RECOVERY_REASONS=("detect_process_or_reader_exit","detect_fps_overflow","detect_frame_timeout",
                  "record_cache_stale","record_valid_stale","record_invalid_stale",
                  "record_process_exit","other_process_exit")


def recovery_audit(sample, now):
    """Watchdog decisions are attempted recovery, not confirmed root causes."""
    row=sample.get("av_recovery_audit") if isinstance(sample,dict) else None
    if not isinstance(row,dict) or row.get("schema")!="av.recovery.audit.v1":
        return {"available":False,"reason":"not_sampled"}
    start,stamp=number(row.get("started_at")),number(row.get("sample_at"))
    if start is None or stamp is None or start>stamp or not 0<=now-stamp<=180:
        return {"available":False,"reason":"stale_or_invalid"}
    attempts=row.get("attempts")
    if (not isinstance(attempts,dict) or set(attempts)!=set(RECOVERY_REASONS)
            or any(type(v) is not int or not 0<=v<=10**12 for v in attempts.values())
            or type(row.get("camera_enabled")) is not bool):
        return {"available":False,"reason":"invalid_counters"}
    total=sum(attempts.values())
    last=row.get("last_reason")
    last_at=number(row.get("last_attempt_at"))
    if total:
        if last not in RECOVERY_REASONS or attempts[last]==0 or last_at is None or not start<=last_at<=stamp:
            return {"available":False,"reason":"invalid_counters"}
    elif last is not None or row.get("last_attempt_at") is not None:
        return {"available":False,"reason":"invalid_counters"}
    # Rates use the capture process observation window, not a fictional full hour.
    elapsed=stamp-start
    groups={
        "detection":sum(attempts[k] for k in RECOVERY_REASONS[:3]),
        "recording":sum(attempts[k] for k in RECOVERY_REASONS[3:7]),
        "other":attempts["other_process_exit"],
    }
    return {"available":True,"started_at":start,"sample_at":stamp,
            "observation_s":round(elapsed,2),
            "attempts_per_hour_estimate":round(total*3600/elapsed,2) if elapsed>=60 else None,
            "attempts_by_pipeline":groups,
            "camera_enabled":row["camera_enabled"],"attempts":{k:attempts[k] for k in RECOVERY_REASONS},
            "total_attempts":total,"last_reason":last,
            "last_attempt_age_s":round(now-last_at,2) if last_at is not None else None,
            "scope":"watchdog_unplanned_recovery_attempts_since_capture_process_start",
            "recovery_success_verified":False,"physical_root_cause_verified":False}


def stream_health(camera, sample, fresh):
    """Do not hide stream failures behind object classes or disabled inference."""
    row=sample if fresh and isinstance(sample,dict) else {}
    target=fps_value(camera.detect.fps)
    incoming,processing,skipped=(fps_value(row.get(k)) for k in ("camera_fps","process_fps","skipped_fps"))
    stalls=fps_value(row.get("stalls_last_hour"))
    reconnects=fps_value(row.get("reconnects_last_hour"))
    if camera.enabled is False:
        state="camera_disabled"
    elif camera.enabled is not True:
        state="configuration_unknown"
    elif not row:
        state="stats_unavailable"
    elif incoming is None or processing is None:
        state="fps_unknown"
    elif incoming==0:
        state="no_input"
    elif processing==0:
        state="no_processing"
    elif target and incoming<target*.8:
        state="input_below_target"
    elif processing<incoming*.8:
        state="processing_below_input"
    elif skipped is not None and skipped>0:
        state="frames_discarded"
    elif (stalls or 0)>0 or (reconnects or 0)>0:
        state="recent_interruptions_reported"
    else:
        state="video_observed"
    return {"state":state,"stats_fresh":fresh,"target_fps":target,
            "camera_fps":incoming,"process_fps":processing,"skipped_fps":skipped,
            "stalls_last_hour":stalls,"reconnects_last_hour":reconnects,
            "historical_counters_available":stalls is not None and reconnects is not None,
            "recovery_audit":recovery_audit(row,time.time()) if fresh else {"available":False,"reason":"stats_stale"}}


def area_fraction(value,width,height):
    value=number(value)
    if value is None or value<0:return None
    if 0<value<1:return value
    if type(width) is int and type(height) is int and width>0 and height>0:
        return round(value/(width*height),8)
    return None


AUDIT_REASONS=("outside_frame","not_tracked","min_area","max_area","min_score",
               "min_ratio","max_ratio","mask","accepted")


def detection_audit(sample, now):
    """Bounded projection of current process counters, never a passage count."""
    row=sample.get("av_detection_audit") if isinstance(sample,dict) else None
    if not isinstance(row,dict) or row.get("schema")!="av.detection.audit.v1":
        return {"available":False,"reason":"not_sampled"}
    start,stamp=number(row.get("started_at")),number(row.get("sample_at"))
    if start is None or stamp is None or start>stamp or not 0<=now-stamp<=180:
        return {"available":False,"reason":"stale_or_invalid"}
    counts=[row.get(k) for k in ("frames","frames_with_regions","regions")]
    def valid_count(n):
        return type(n) is int and 0<=n<=10**12
    if not all(valid_count(n) for n in counts) or counts[1]>counts[0] or counts[1]>counts[2]:
        return {"available":False,"reason":"invalid_counters"}
    classes=row.get("classes")
    if not isinstance(classes,dict) or set(classes)!=set(HISTORY_CLASSES):
        return {"available":False,"reason":"invalid_counters"}
    safe={}
    for name in HISTORY_CLASSES:
        values=classes[name]
        if not isinstance(values,dict) or set(values)!=set(AUDIT_REASONS) or not all(valid_count(v) for v in values.values()):
            return {"available":False,"reason":"invalid_counters"}
        safe[name]={**{k:values[k] for k in AUDIT_REASONS},
                    "candidates":sum(values.values())}
    for k in ("last_frame_at","last_region_at"):
        t=number(row.get(k))
        if row.get(k) is not None and (t is None or not start<=t<=stamp):
            return {"available":False,"reason":"invalid_counters"}
    if counts[0] and row.get("last_frame_at") is None or counts[2] and row.get("last_region_at") is None:
        return {"available":False,"reason":"invalid_counters"}
    return {"available":True,"started_at":start,"sample_at":stamp,
            "last_frame_age_s":round(now-row["last_frame_at"],2) if row.get("last_frame_at") is not None else None,
            "last_region_age_s":round(now-row["last_region_at"],2) if row.get("last_region_at") is not None else None,
            "frames":counts[0],"frames_with_regions":counts[1],"regions":counts[2],
            "detection_enabled":boolean(row.get("detection_enabled")),"classes":safe,
            "scope":"native_pre_tracking_region_candidates_since_process_or_config_reset",
            "unique_objects":False,"physical_recall_validated":False}


def detection_assessment(row):
    """Explain observed stages; recommendations only, never modify configuration."""
    health=mapping(row.get("health"))
    stream=mapping(row.get("stream"))
    audit=mapping(row.get("native_filter_audit"))
    tracked=row.get("tracked_vehicle_classes") or []
    result={"method":"local_evidence_rules_v1","state":"awaiting_audit",
            "classes":[],"physical_recall_validated":False,"automatic_changes":False}
    if row.get("detect_enabled") is False:
        result["state"]="detection_disabled"
        return result
    if health.get("stats_fresh") is not True:
        result["state"]="stats_unavailable"
        return result
    if stream.get("state") in ("camera_disabled","no_input","no_processing","input_below_target",
                              "processing_below_input","frames_discarded","recent_interruptions_reported"):
        result["state"]="inspect_stream"
        return result
    if not tracked:
        result["state"]="no_vehicle_classes"
        return result
    if audit.get("available") is not True or audit.get("detection_enabled") is not True:
        return result
    if audit.get("regions")==0:
        result["state"]="no_regions"
        return result
    if audit.get("regions",0)<10:
        result["state"]="insufficient_regions"
        return result
    for name in tracked:
        counts=mapping(mapping(audit.get("classes")).get(name))
        total=counts.get("candidates",0)
        accepted=counts.get("accepted",0)
        reasons=[(k,counts.get(k,0)) for k in AUDIT_REASONS if k!="accepted"]
        # Stable tie handling. Do not rank one reason as dominant on ties,
        # tiny samples or when it accounts for <= half of candidates.
        reason,n=max(reasons,key=lambda v:v[1])
        dominant=reason if total>=10 and n*2>total else None
        state=("no_candidates" if total==0 else "small_sample" if total<10 else
               "inspect_filter" if dominant else "inspect_tracking" if accepted else "mixed_rejections")
        result["classes"].append({"class":name,"candidates":total,"accepted":accepted,
                                  "state":state,"dominant_rejection":dominant,
                                  "dominant_rejection_count":n if dominant else None})
    result["state"]="class_evidence_available"
    return result


MAX_VEHICLE_EVENTS=5000
HISTORY_CLASSES=VEHICLE_CLASSES+("bike","vehicle","van")


def read_vehicle_events(cameras, start, end):
    """Fixed bounded local query; never retrieve IDs, media or recognition metadata."""
    from frigate.models import Event
    if not cameras:
        return []
    with Event._meta.database.connection_context():
        return list(Event.select(Event.camera,Event.label,Event.has_snapshot,Event.has_clip)
                    .where((Event.camera.in_(cameras))&(Event.label.in_(HISTORY_CLASSES))
                           &(Event.start_time>=start)&(Event.start_time<end)&(Event.false_positive==False))
                    .order_by(Event.start_time.desc()).limit(MAX_VEHICLE_EVENTS+1).dicts())


def vehicle_history(cameras, reader, end):
    """A retained-event sample is not a physical passage or a delivery receipt."""
    start=end-86400
    result={"available":False,"after":start,"before":end,"limited":None,
            "row_limit":MAX_VEHICLE_EVENTS,"rows_sampled":None,
            "scope":"retained_non_false_positive_vehicle_events_started_in_window",
            "physical_passage_count":False,"sentinel_delivery_verified":False}
    if reader is None:
        return result,{}
    try:
        rows=reader(cameras,start,end)
        if not isinstance(rows,list) or len(rows)>MAX_VEHICLE_EVENTS+1:
            raise ValueError("Invalid history sample")
        counts={key:{"events":0,"with_snapshot":0,"with_clip":0,"by_class":{}} for key in cameras}
        for row in rows[:MAX_VEHICLE_EVENTS]:
            if (not isinstance(row,dict) or row.get("camera") not in counts
                    or row.get("label") not in HISTORY_CLASSES
                    or type(row.get("has_snapshot")) is not bool
                    or type(row.get("has_clip")) is not bool):
                raise ValueError("Invalid history row")
            item=counts[row["camera"]]
            item["events"]+=1
            item["with_snapshot"]+=int(row["has_snapshot"])
            item["with_clip"]+=int(row["has_clip"])
            cls=row["label"]
            item["by_class"][cls]=item["by_class"].get(cls,0)+1
        limited=len(rows)>MAX_VEHICLE_EVENTS
        result.update(available=True,limited=limited,rows_sampled=min(len(rows),MAX_VEHICLE_EVENTS))
        for item in counts.values():
            item["complete_within_retained_scope"]=not limited
        return result,counts
    except Exception:
        LOGGER.warning("ALIEN VISION MCP vehicle history unavailable")
        return result,{}


def read_diagnostic_mapping(reader):
    """Missing or failed local readers are unknown, never confirmed empty."""
    try:
        value=reader() if reader is not None else None
        return value if isinstance(value,dict) else {}
    except Exception:
        LOGGER.warning("ALIEN VISION MCP configuration diagnostic unavailable")
        return {}


def probe_summary(reg, key, fields):
    """Only bounded counts, ages and booleans from local manual test receipts."""
    row=reg.get(key)
    if not isinstance(row,dict):
        return None
    counts=[row.get(k) for k in ("eligible","tested","succeeded")]
    if any(type(n) is not int or not 0 <= n <= 8 for n in counts):
        return None
    eligible,tested,succeeded=counts
    age=row.get("oldest_age_s")
    ttl=row.get("ttl_s")
    if succeeded>tested or tested>eligible or type(ttl) is not int or ttl!=300:
        return None
    if (tested==0 and age is not None) or (tested>0 and (type(age) is not int or not 0 <= age <= ttl)):
        return None
    complete=eligible>0 and eligible==tested==succeeded
    return {"eligible":eligible,"tested":tested,"succeeded":succeeded,"ttl_s":ttl,"oldest_age_s":age,
            **{field:boolean(row.get(field)) if complete else None for field in fields}}


def mapping(value):
    return value if isinstance(value,dict) else {}


def metric_number(value, *, percent=False):
    """Parse only bounded numeric strings used by native stats, not free text."""
    if isinstance(value,str):
        if len(value)>32 or not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?"+(r"%?" if percent else ""),value):
            return None
        value=float(value.rstrip("%"))
    value=number(value)
    return value if value is not None and value>=0 and (not percent or value<=100) else None


def system_health(stats,fresh):
    sample=stats if fresh else {}
    cpu=mapping(mapping(sample.get("cpu_usages")).get("frigate.full_system"))
    storage=mapping(mapping(sample.get("service")).get("storage"))
    volumes={}
    for role,source in (("recordings","/media/frigate/recordings"),("clips","/media/frigate/clips"),("cache","/tmp/cache")):
        row=mapping(storage.get(source))
        volumes[role]={key+"_mib":metric_number(row.get(key)) for key in ("total","used","free")}
    raw_gpus=mapping(sample.get("gpu_usages"))
    gpus=[]
    # No device identifiers, process IDs, mount paths or raw stats.
    for row in list(raw_gpus.values())[:16]:
        row=mapping(row)
        vendor=row.get("vendor")
        gpus.append({"vendor":vendor if vendor in ("intel","nvidia","amd","rockchip","rpi") else None,
                     "gpu_percent":metric_number(row.get("gpu"),percent=True),
                     "memory_percent":metric_number(row.get("mem"),percent=True)})
    return {"cpu_percent":metric_number(cpu.get("cpu"),percent=True),
            "memory_percent":metric_number(cpu.get("mem"),percent=True),
            "storage":volumes,"gpus":gpus if fresh and isinstance(sample.get("gpu_usages"),dict) else None,
            "gpu_scope_limited":len(raw_gpus)>16 if fresh and isinstance(sample.get("gpu_usages"),dict) else None,
            "storage_volumes_may_share_device":True}


def zone_configuration(camera):
    zones=getattr(camera,"zones",None)
    result={"configured_zones":None,"zones_with_four_positive_distances":None,
            "zones_with_speed_threshold":None,"zone_scope_limited":None,
            "record_enabled":boolean(getattr(getattr(camera,"record",None),"enabled",None))}
    if not isinstance(zones,dict):
        return result
    distances_count=threshold_count=0
    for zone in list(zones.values())[:256]:
        distances=getattr(zone,"distances",None)
        if isinstance(distances,(list,tuple)) and len(distances)==4 and all(
                (metric_number(v) or 0)>0 for v in distances):
            distances_count+=1
        if (metric_number(getattr(zone,"speed_threshold",None)) or 0)>0:
            threshold_count+=1
    result.update(configured_zones=len(zones),zones_with_four_positive_distances=distances_count,
                  zones_with_speed_threshold=threshold_count,zone_scope_limited=len(zones)>256)
    return result


def recording_policy(camera):
    """Project the current native policy, never assume its historical application."""
    record=getattr(camera,"record",None)
    def days(retain):
        value=number(getattr(retain,"days",None))
        return value if value is not None and value>=0 else None
    def event_policy(name):
        retain=getattr(getattr(record,name,None),"retain",None)
        mode=getattr(retain,"mode",None)
        mode=getattr(mode,"value",mode)
        return {"days":days(retain),"mode":mode if isinstance(mode,str) and mode in ("all","motion","active_objects") else None}
    continuous=days(getattr(record,"continuous",None))
    motion=days(getattr(record,"motion",None))
    detections=event_policy("detections")
    alerts=event_policy("alerts")
    enabled=boolean(getattr(record,"enabled",None))
    if enabled is False:
        policy="disabled"
    elif enabled is not True or continuous is None:
        policy="unknown"
    elif continuous>0:
        policy="continuous"
    elif motion is None:
        policy="unknown"
    elif motion>0:
        policy="motion_and_events"
    elif any(x["days"] is not None and x["days"]>0 for x in (alerts,detections)):
        policy="events"
    elif any(x["days"] is None for x in (alerts,detections)):
        policy="unknown"
    else:
        policy="no_retention"
    # The sampled hour excludes the latest 60 seconds. A shorter retention
    # period alone could explain missing coverage even under continuous mode.
    expected=(continuous*86400>=3660 if policy=="continuous" else False if policy in
              ("disabled","motion_and_events","events","no_retention") else None)
    return {"scope":"current_config_only","policy":policy,"continuous_days":continuous,
            "motion_days":motion,"detections":detections,"alerts":alerts,
            "continuous_retention_covers_sample_window":expected}


MAX_RECORDING_ROWS=10000
RECORDING_QUERY_LOCK=Lock()


def read_recording_intervals(cameras,start,end):
    """Query only camera and interval columns, never paths, media or IDs."""
    from frigate.models import Recordings
    if not cameras:
        return []
    if not RECORDING_QUERY_LOCK.acquire(blocking=False):
        raise RuntimeError("Recording diagnostic busy")
    try:
        with Recordings._meta.database.connection_context():
            return list(Recordings.select(Recordings.camera,Recordings.start_time,Recordings.end_time)
                        .where((Recordings.camera.in_(cameras))&(Recordings.start_time<end)
                               &(Recordings.end_time>start))
                        .order_by(Recordings.start_time.desc()).limit(MAX_RECORDING_ROWS+1).dicts())
    finally:
        RECORDING_QUERY_LOCK.release()


def recording_coverage(cameras,reader,end):
    """Union clipped intervals. Retention and event-only recording may create gaps."""
    start=end-3600
    scope={"available":False,"limited":None,"rows_sampled":None,"row_limit":MAX_RECORDING_ROWS,
           "after":start,"before":end,"window_seconds":3600,"settling_seconds":60,
           "scope":"retained_recording_database_intervals",
           "file_playability_verified":False,"physical_continuity_verified":False}
    if reader is None:
        return scope,{}
    try:
        rows=reader(cameras,start,end)
        if not isinstance(rows,list) or len(rows)>MAX_RECORDING_ROWS+1:
            raise ValueError("Invalid recording sample")
        intervals={key:[] for key in cameras}
        limited=len(rows)>MAX_RECORDING_ROWS
        for row in rows[:MAX_RECORDING_ROWS]:
            if not isinstance(row,dict) or row.get("camera") not in intervals:
                raise ValueError("Invalid recording row")
            a,b=number(row.get("start_time")),number(row.get("end_time"))
            if a is None or b is None or a>=b or a>=end or b<=start:
                raise ValueError("Invalid recording interval")
            intervals[row["camera"]].append((max(start,a),min(end,b)))
        result={}
        for key,items in intervals.items():
            merged=[]
            for a,b in sorted(items):
                if merged and a<=merged[-1][1]:
                    merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
                else:
                    merged.append((a,b))
            covered=sum(b-a for a,b in merged)
            result[key]={"segments_sampled":len(items),
                         "covered_seconds_lower_bound":round(covered,3),
                         "coverage_percent_lower_bound":round(covered/3600*100,3),
                         "uncovered_seconds":None if limited else round(3600-covered,3),
                         "complete_within_retained_scope":not limited}
        scope.update(available=True,limited=limited,rows_sampled=min(len(rows),MAX_RECORDING_ROWS))
        return scope,result
    except Exception:
        LOGGER.warning("ALIEN VISION MCP recording history unavailable")
        return scope,{}


def ocr_scan(cfg, mode, enabled, now):
    """Report observed worker coverage without identifying cameras or events."""
    state = cfg.get("_worker_state")
    result = {"worker_state":state if state in ("idle","working","ready","error") else None,
              "fresh":False,"age_s":None,"eligible":None,"ready_to_attempt":None,
              "unavailable_cameras":None,"partial":None}
    scan = mapping(cfg.get("_scan"))
    stamp = number(scan.get("time"))
    if enabled is not True or mode != scan.get("mode") or stamp is None or stamp > now:
        return result
    result["age_s"] = round(now-stamp,1)
    if now-stamp > 30:
        return result
    counts, missing = scan.get("eligible_by_camera"), scan.get("unavailable_cameras")
    selected, pending = cfg.get("cameras"), scan.get("ready_to_attempt")
    if (not isinstance(counts,dict) or not isinstance(missing,list)
            or not isinstance(selected,list) or not 1 <= len(selected) <= 16
            or not all(isinstance(k,str) for k in selected+missing)
            or len(counts)+len(missing) != len(selected)
            or set(counts) | set(missing) != set(selected) or set(counts) & set(missing)
            or not all(type(v) is int and 0 <= v <= 40 for v in counts.values())
            or type(pending) is not int or not 0 <= pending <= sum(counts.values())):
        return result
    result.update(fresh=True, unavailable_cameras=len(missing),
                  partial=bool(missing) or 40 in counts.values(),
                  eligible=sum(counts.values()) if counts else None,
                  ready_to_attempt=pending if counts else None)
    return result


def diagnostics(name, config, stats, *, registry=None, dispatch=None, update=None, vehicle_events=None,
                recording_intervals=None):
    stats = stats if isinstance(stats, dict) else {}
    service = mapping(stats.get("service"))
    stamp = number(service.get("last_updated"))
    fresh = stamp is not None and 0 <= time.time()-stamp <= 180
    cameras = config.cameras
    if name == "vision_status":
        return {"version": version(os.environ.get("ALIEN_VISION_VERSION")),
                "upstream_version": version(service.get("version")),
                "uptime_s": number(service.get("uptime")), "camera_count": len(cameras),
                "stats_fresh": fresh, "sample_at": stamp}
    if name == "vision_system_health":
        return {**system_health(stats,fresh),"stats_fresh":fresh,"sample_at":stamp,
                "scope":"native_stats_snapshot","hardware_benchmark":False}
    if name == "vision_recognition_metrics":
        row=mapping(stats.get("embeddings")) if fresh else {}
        return {"stats_fresh":fresh,"sample_at":stamp,
                "face":{"enabled":boolean(config.face_recognition.enabled),
                        "processing_ms":metric_number(row.get("face_recognition_speed")),
                        "frames_per_second":metric_number(row.get("face_recognition"))},
                "ocr":{"enabled":boolean(config.lpr.enabled),
                       "processing_ms":metric_number(row.get("plate_recognition_speed")),
                       "plates_per_second":metric_number(row.get("plate_recognition")),
                       "plate_detector_ms":metric_number(row.get("yolov9_plate_detection_speed"))},
                "precision_validated":False,"success_rate":None,"remote_metrics_available":False}
    if name == "vision_tracking_status":
        result=[]
        for key,camera in list(sorted(cameras.items()))[:128]:
            safe=label(key)
            if safe is not None:
                result.append({"camera":safe,"detect_enabled":boolean(camera.detect.enabled),
                               **zone_configuration(camera)})
        return {"cameras":result,"camera_count":len(cameras),"camera_scope_limited":len(result)!=len(cameras),
                "speed_calibration_verified":False,"tracking_accuracy_verified":False,
                "physical_zone_crossings_verified":False,"recording_continuity_verified":False}
    if name == "vision_recording_health":
        keys=[key for key in sorted(cameras)[:128] if label(key) is not None]
        history,coverage=recording_coverage(keys,recording_intervals,time.time()-60)
        result=[]
        for key in keys:
            camera=cameras[key]
            result.append({"camera":key,"camera_enabled":boolean(camera.enabled),
                           "record_enabled":boolean(getattr(getattr(camera,"record",None),"enabled",None)),
                           "current_recording_policy":recording_policy(camera),
                           "retained_coverage":coverage.get(key)})
        return {"cameras":result,"camera_count":len(cameras),"camera_scope_limited":len(keys)!=len(cameras),
                "history":history,"historical_configuration_verified":False,
                "gaps_may_reflect_recording_policy":True}
    if name == "vision_cameras":
        result = []
        for key, c in list(sorted(cameras.items()))[:128]:
            safe = label(key)
            if safe is None:
                continue
            row = mapping(mapping(stats.get("cameras")).get(key)) if fresh else {}
            result.append({"camera":safe,"enabled":boolean(c.enabled),
                           "detect_enabled":boolean(c.detect.enabled),
                           "stream":stream_health(c,row,fresh),
                           **{k:number(row.get(k)) for k in ("camera_fps","process_fps","detection_fps","skipped_fps")}})
        return {"stats_fresh":fresh,"cameras":result,"camera_count":len(cameras)}
    if name == "vision_camera_health":
        result=[]
        for key,c in list(sorted(cameras.items()))[:128]:
            safe=label(key)
            if safe is None:
                continue
            result.append({"camera":safe,"detect_enabled":boolean(c.detect.enabled),
                           **stream_health(c,mapping(stats.get("cameras")).get(key),fresh)})
        return {"cameras":result,"camera_count":len(cameras),"stats_fresh":fresh,
                "sample_at":stamp,"camera_scope_limited":len(result)!=len(cameras),
                "recording_continuity_verified":False,"physical_root_cause_verified":False,
                "counter_window":"reported_last_hour_not_verified_full_coverage"}
    if name == "vision_detection_settings":
        result = []
        visible_keys=[key for key in sorted(cameras)[:128] if label(key) is not None]
        history,counts=vehicle_history(visible_keys,vehicle_events,time.time())
        for key,c in list(sorted(cameras.items()))[:128]:
            safe = label(key)
            if safe is None:
                continue
            filters = {}
            tracked=[k for k in HISTORY_CLASSES if k in c.objects.track]
            for k in HISTORY_CLASSES:
                f = c.objects.filters.get(k)
                if f is not None:
                    filters[k] = {x:number(getattr(f,x,None)) for x in ("min_area","max_area","min_score","threshold","min_ratio","max_ratio")}
                    filters[k]["rasterized_mask_present"] = (f.rasterized_mask is not None
                        if hasattr(f,"rasterized_mask") else None)
                    for bound in ("min_area","max_area"):
                        filters[k][bound+"_fraction"]=area_fraction(getattr(f,bound,None),c.detect.width,c.detect.height)
            result.append({"camera":safe,"detect_enabled":boolean(c.detect.enabled),
                           "width":number(c.detect.width),"height":number(c.detect.height),
                           "fps":number(c.detect.fps),"tracked_vehicle_classes":tracked,
                           "filters":filters,
                           "stream":stream_health(c,mapping(stats.get("cameras")).get(key),fresh),
                           "health":vehicle_health(c,mapping(stats.get("cameras")).get(key),fresh,tracked),
                           "retained_vehicle_events":counts.get(key),
                           "native_filter_audit":detection_audit(mapping(stats.get("cameras")).get(key),time.time()) if fresh else {"available":False,"reason":"stats_stale"}})
        for row in result:
            row["assessment"]=detection_assessment(row)
        return {"cameras":result,"camera_count":len(cameras),"historical_configuration":False,
                "stats_fresh":fresh,"sample_at":stamp,"physical_detection_validated":False,
                "vehicle_history":history,"camera_scope_limited":len(visible_keys)!=len(cameras)}
    if name == "vision_engines":
        result=[]
        for key,d in list(sorted(config.detectors.items()))[:16]:
            if label(key) is None:
                continue
            sample=mapping(mapping(stats.get("detectors")).get(key)) if fresh else {}
            result.append({"name":label(key),"type":label(getattr(d.type,"value",d.type)),
                           "inference_ms":number(sample.get("inference_speed"))})
        return {"detectors":result,"stats_fresh":fresh}
    if name == "vision_faces_status":
        health=probe_summary(read_diagnostic_mapping(registry),"_health_probe",("face",))
        return {"local_enabled":boolean(config.face_recognition.enabled),
                "enabled_camera_count":sum(c.face_recognition.enabled is True for c in cameras.values()),
                "remote_face_available":False,"engine_tested":False,
                "remote_face_engine_ready":health.get("face") if health else None,
                "remote_health_probe":health}
    if name == "vision_ocr_status":
        reg=read_diagnostic_mapping(registry)
        health=probe_summary(reg,"_health_probe",("plate","detector","dispatch_enabled"))
        synthetic=probe_summary(reg,"_synthetic_ocr_probe",("match",))
        cfg=read_diagnostic_mapping(dispatch)
        mode=reg.get("processing_mode")
        mode=mode if mode in ("A","B","local") else None
        enabled=boolean(cfg.get("enabled"))
        confirmed=boolean(cfg.get("standalone_confirmed"))
        effective=False if enabled is False or confirmed is False or mode=="local" else (
            True if enabled is True and confirmed is True and mode in ("A","B") else None)
        selected=cfg.get("cameras")
        count=len(selected) if isinstance(selected,list) and len(selected)<=128 and all(
            isinstance(item,str) for item in selected) else None
        return {"mode":mode,"dispatch_enabled":effective,
                "dispatch_config_enabled":enabled,"standalone_confirmed":confirmed,
                "configured_camera_count":count,"scan":ocr_scan(cfg,mode,effective,time.time()),
                "local_lpr_enabled":boolean(config.lpr.enabled),
                "connection_tested":bool(health and health["tested"]),
                "remote_dispatch_enabled":health.get("dispatch_enabled") if health else None,
                "remote_health_probe":health,"synthetic_ocr_probe":synthetic,
                "delivery_verified":False}
    if name == "vision_nexo_status":
        reg=read_diagnostic_mapping(registry)
        health=probe_summary(reg,"_health_probe",("face","plate","detector","objects","dispatch_enabled"))
        servers=reg.get("servers")
        valid=isinstance(servers,list) and len(servers)<=128 and all(isinstance(s,dict) for s in servers)
        keys=[boolean(s.get("key_configured")) for s in servers] if valid else []
        return {"registered":len(servers) if valid else None,
                "keys_configured":sum(k is True for k in keys) if valid and None not in keys else None,
                "registry_available":valid,"connection_tested":bool(health and health["tested"]),
                "remote_dispatch_enabled":health.get("dispatch_enabled") if health else None,
                "remote_health_probe":health,"face_remote_available":False,
                "delivery_verified":False}
    if name == "vision_update_status":
        state=update()
        failure=state.get("failure_code")
        rollback=state.get("rollback_status")
        return {"failure_code":failure if failure in ("host_inspection","request_validation","release_check","prepare_verification","apply_verification","prepare_installer","apply_installer","apply_confirmation","unknown") else None,
                "rollback_status":rollback if rollback=="unconfirmed" else None,
                "available":boolean(state.get("available")),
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
