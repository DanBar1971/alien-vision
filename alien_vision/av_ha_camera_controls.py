"""Read and edit explicitly associated HA camera device settings.
A fixed device-registry template and service allowlist, not a generic HA proxy.
ICSee, Tuya, Tapo and other HA camera integrations can expose different fields.
"""
import json
import math
import re
import time
try:
    from frigate.api import av_ha_link as ha
except ImportError:
    import av_ha_link as ha

DEVICE=re.compile(r"[a-f0-9]{32}")
ENTITY=re.compile(r"(?:number|select|switch|sensor|binary_sensor|camera)\.[a-z0-9_]{1,160}")
# Stable configuration suffixes, only real entities belonging to the explicitly
# associated camera device. Network/access/firmware and destructive actions
# are deliberately read-only. No generic button or service execution.
EDITABLE={
 # Tuya standard IPC code suffixes, only for associated entities with reported options/ranges.
 "basic_indicator","basic_flip","basic_osd","basic_nightvision","basic_device_volume","motion_switch","decibel_switch","decibel_sensitivity","basic_anti_flicker",
 "image_brightness","image_contrast","image_hue","image_saturation","image_flip","image_mirror","picture_flip","picture_mirror","image_anti_flicker","anti_flicker","image_lens_distortion_correction","lens_distortion_correction","image_stabilization","image_noise_reduction_day","image_noise_reduction_night","noise_reduction_day","noise_reduction_night","image_style","anti_fog","anti_fog_level","gain","gain_automatic","auto_gain","exposure_metering","exposure_sensitivity","exposure_time_maximum","max_exposure_time",
 "day_night_mode","day_night_switch","day_night_sensitivity","night_vision_enhancement","night_vision","starlight_mode","starlight","low_light_fill","ircut_switching","ircut_reverse","ir_filter_switching","ir_filter_reversed","white_light","white_light_mode","white_light_brightness","white_light_duration","spotlight_intensity",
 "main_stream_codec","sub_stream_codec","main_stream_resolution","sub_stream_resolution","main_stream_fps","sub_stream_fps","main_stream_frame_rate","sub_stream_frame_rate","main_stream_bitrate","sub_stream_bitrate","main_stream_bitrate_control","sub_stream_bitrate_control","main_stream_key_frame_interval","sub_stream_key_frame_interval","main_stream_gop","sub_stream_gop","main_stream_quality","sub_stream_quality","speaker_volume","microphone_volume","microphone_mute","audio_recording","main_stream_audio","sub_stream_audio","status_led","led_indicator","motion_sensitivity","motion_detection_sensitivity","human_detection_sensitivity","motion_alarm_hold_time","motion_alarm_hold","pir_sensitivity","tamper_sensitivity",
}
DISCOVERY="""{% set ns = namespace(rows=[], seen=[]) %}{% for s in states.camera %}{% set d = device_id(s.entity_id) %}{% if d and d not in ns.seen %}{% set ns.seen = ns.seen + [d] %}{% set ns.rows = ns.rows + [{'id': d, 'name': device_attr(d,'name_by_user') or device_attr(d,'name') or s.name, 'manufacturer': device_attr(d,'manufacturer'), 'model': device_attr(d,'model')}] %}{% endif %}{% endfor %}{{ ns.rows | to_json }}"""

def template(source):
    return ha._transport("POST","/template",{"template":source})

def devices():
    raw=template(DISCOVERY)
    if not isinstance(raw,list):raise ValueError("Lista de dispositivos HA inválida.")
    return [{"id":x["id"],"name":str(x.get("name") or "")[:100],"manufacturer":str(x.get("manufacturer") or "")[:80],"model":str(x.get("model") or "")[:80]} for x in raw[:500] if isinstance(x,dict) and isinstance(x.get("id"),str) and DEVICE.fullmatch(x["id"])]

def connection_id():
    return ha.connection_id() if ha.standalone() else "supervisor"

def association(name):
    row=ha.read().get("device_controls",{}).get(name,{})
    return row.get("device","") if isinstance(row,dict) and row.get("connection_id")==connection_id() and connection_id() else ""

def device_entities(device):
    if not isinstance(device,str) or not DEVICE.fullmatch(device):raise ValueError("Dispositivo inválido.")
    # Only a validated hex ID is interpolated, no browser-provided template.
    result=template("{{ device_entities('"+device+"') | list | to_json }}")
    if not isinstance(result,list):raise ValueError("Entidades HA indisponíveis.")
    return {e for e in result[:1000] if isinstance(e,str) and ENTITY.fullmatch(e)}

def field(row,allowed):
    if not isinstance(row,dict):return None
    e=row.get("entity_id","")
    if not isinstance(e,str) or e not in allowed or not ENTITY.fullmatch(e):return None
    a=row.get("attributes") or {};v=row.get("state","unknown")
    if not isinstance(a,dict) or not isinstance(v,str):return None
    domain=e.split(".")[0]
    # The longest matching suffix is not material: all entries are explicit.
    editable=domain in ("switch","number","select") and any(e.split(".")[1].endswith("_"+k) or e.split(".")[1]==k for k in EDITABLE) and v not in ("unknown","unavailable")
    out={"entity":e,"label":str(a.get("friendly_name") or e)[:100],"value":v[:120],"unit":str(a.get("unit_of_measurement") or "")[:20],"kind":domain,"editable":editable}
    if domain=="switch":out["editable"]=editable and v in ("on","off")
    elif domain=="select":
        opts=a.get("options")
        out["options"]=[x for x in opts[:100] if isinstance(x,str) and len(x)<=120] if isinstance(opts,list) else []
        out["editable"]=editable and v in out["options"]
    elif domain=="number":
        bounds=[a.get(k) for k in ("min","max","step")]
        if not all(type(x) in (float,int) and math.isfinite(x) for x in bounds) or bounds[2]<=0 or bounds[0]>bounds[1]:
            out["editable"]=False
        else:out.update(minimum=bounds[0],maximum=bounds[1],step=bounds[2])
    return out

def checked_camera(cameras,name):
    if not isinstance(name,str) or name not in cameras:raise ValueError("Câmara inexistente.")

def public(cameras,name,discover=False):
    checked_camera(cameras,name)
    with ha.LOCK:
        device=association(name)
        rows=[]
        if device and not discover:
            allowed=device_entities(device)
            raw=ha.request("GET","/states")
            if not isinstance(raw,list):raise ValueError("Estados HA inválidos.")
            rows=[r for x in raw[:20000] if (r:=field(x,allowed))]
        return {"device":device,"devices":devices() if discover else [],"fields":sorted(rows,key=lambda x:(not x["editable"],x["label"].casefold()))}

def associate(cameras,value):
    if not isinstance(value,dict) or set(value)!={"camera","device","confirmed"} or value["confirmed"] is not True:raise ValueError("Confirma a associação à câmara.")
    name=value["camera"];device=value["device"];checked_camera(cameras,name)
    if not isinstance(device,str):raise ValueError("Dispositivo inválido.")
    with ha.LOCK:
        cid=connection_id()
        if not cid:raise ValueError("Configura primeiro a ligação HA.")
        if device and (not DEVICE.fullmatch(device) or device not in {d["id"] for d in devices()}):
            raise ValueError("Escolhe um dispositivo de câmara existente no HA.")
        data=ha.read();mapping=data.get("device_controls",{})
        if not isinstance(mapping,dict):mapping={}
        if device:mapping[name]={"device":device,"connection_id":cid}
        else:mapping.pop(name,None)
        data["device_controls"]=mapping;ha.write(data)
        return public(cameras,name)

def change(cameras,value):
    if not isinstance(value,dict) or set(value)!={"camera","entity","expected","value","confirmed"} or value["confirmed"] is not True:raise ValueError("Confirma a alteração física.")
    name=value["camera"];entity=value["entity"];checked_camera(cameras,name)
    if not isinstance(entity,str) or not ENTITY.fullmatch(entity):raise ValueError("Entidade inválida.")
    with ha.LOCK:
        device=association(name)
        if not device:raise ValueError("Associa primeiro o dispositivo HA.")
        allowed=device_entities(device)
        if entity not in allowed:raise ValueError("A entidade não pertence à câmara associada.")
        old=ha._transport("GET","/states/"+entity)
        f=field(old,allowed)
        if not f or not f["editable"]:raise ValueError("Este parâmetro não permite alteração neste painel.")
        if f["value"]!=value["expected"]:return {"status":"conflict","field":f}
        v=value["value"];domain=f["kind"]
        body={"entity_id":entity}
        if domain=="switch":
            if v not in ("on","off"):raise ValueError("Valor inválido.")
            route="/services/switch/turn_"+v
        elif domain=="select":
            if not isinstance(v,str) or v not in f["options"]:raise ValueError("Opção inválida.")
            route="/services/select/select_option";body["option"]=v
        elif domain=="number":
            if type(v) not in (int,float) or not math.isfinite(v) or not f["minimum"]<=v<=f["maximum"]:raise ValueError("Valor inválido.")
            q=(v-f["minimum"])/f["step"]
            if abs(q-round(q))>1e-6:raise ValueError("Valor fora do passo suportado.")
            route="/services/number/set_value";body["value"]=v
        else:raise ValueError("Operação não suportada.")
        # One explicit write, never retry the command. Read back the HA state.
        try:
            ha._transport("POST",route,body)
            for _ in range(3):
                new=field(ha._transport("GET","/states/"+entity),allowed)
                if new:
                    match=math.isclose(float(new["value"]),v,abs_tol=1e-6) if domain=="number" and new["value"] not in ("unknown","unavailable") else new["value"]==v
                    if match:return {"status":"ha_verified","field":new}
                time.sleep(.35)
        except (ValueError,TypeError,OSError):pass
        return {"status":"unverified"}

# Only the movement buttons published by the two supported HA integrations.
# Never infer capabilities from video ports, device names, or a generic button.
PTZ_BUTTON=re.compile(r"button\.[a-z0-9_]{1,160}")
PTZ_SUFFIXES={
    "xiaomi_camera_native":{"left":"pan_left","right":"pan_right","up":"tilt_up","down":"tilt_down"},
    "tapo_control":{"left":"move_left","right":"move_right","up":"move_up","down":"move_down"},
}

def ptz_candidates(device):
    if not isinstance(device,str) or not DEVICE.fullmatch(device):raise ValueError("Dispositivo inválido.")
    # Registry intersections are evaluated by HA. Only constant integration names
    # and a validated device ID enter the template.
    source="{{ {'xiaomi_camera_native': integration_entities('xiaomi_camera_native') | list, 'tapo_control': integration_entities('tapo_control') | list, 'device': device_entities('"+device+"') | list} | to_json }}"
    raw=template(source)
    if not isinstance(raw,dict) or not isinstance(raw.get("device"),list):raise ValueError("Capacidades HA indisponíveis.")
    scoped={x for x in raw["device"] if isinstance(x,str) and PTZ_BUTTON.fullmatch(x)}
    result={}
    for integration,dirs in PTZ_SUFFIXES.items():
        members=raw.get(integration)
        if not isinstance(members,list):raise ValueError("Capacidades HA indisponíveis.")
        members={x for x in members if isinstance(x,str)} & scoped
        for direction,suffix in dirs.items():
            for e in members:
                key=e.split(".",1)[1]
                if key==suffix or key.endswith("_"+suffix):
                    result.setdefault(direction,[]).append((integration,e))
    return {k:v[0] for k,v in result.items() if len(v)==1}

def ptz_public(cameras,name):
    checked_camera(cameras,name)
    with ha.LOCK:
        device=association(name)
        if not device:return {"device":"","directions":[]}
        candidates=ptz_candidates(device)
        if not candidates:return {"device":device,"directions":[]}
        raw=ha.request("GET","/states")
        if not isinstance(raw,list):raise ValueError("Estados HA inválidos.")
        states={x.get("entity_id"):x.get("state") for x in raw[:20000] if isinstance(x,dict) and isinstance(x.get("entity_id"),str)}
        return {"device":device,"directions":[{"direction":k,"integration":v[0],"entity":v[1]} for k,v in sorted(candidates.items()) if isinstance(states.get(v[1]),str) and states[v[1]]!="unavailable"]}

def ptz_press(cameras,value):
    if not isinstance(value,dict) or set(value)!={"camera","direction","entity","device","confirmed"} or value["confirmed"] is not True:
        raise ValueError("Confirma o movimento manual.")
    name=value["camera"];checked_camera(cameras,name)
    direction=value["direction"];entity=value["entity"];device=value["device"]
    if not isinstance(direction,str) or direction not in ("left","right","up","down") or not isinstance(entity,str) or not PTZ_BUTTON.fullmatch(entity) or not isinstance(device,str) or not DEVICE.fullmatch(device):raise ValueError("Movimento inválido.")
    with ha.LOCK:
        if association(name)!=device:raise ValueError("A associação HA mudou. Atualiza as capacidades.")
        candidate=ptz_candidates(device).get(direction)
        if not candidate or candidate[1]!=entity:raise ValueError("Movimento não publicado pela integração associada.")
        old=ha._transport("GET","/states/"+entity)
        if not isinstance(old,dict) or old.get("entity_id")!=entity or not isinstance(old.get("state"),str) or old["state"]=="unavailable":raise ValueError("Botão HA indisponível.")
        try:
            ha._transport("POST","/services/button/press",{"entity_id":entity})
        except (ValueError,OSError,TypeError):
            return {"status":"unverified"}
        return {"status":"ha_accepted","direction":direction}
