"""Local known-vehicle labels and read-only bounded dispatch history."""
import re
import time
try:
    from frigate.api import av_dispatch as d
except ImportError:
    import av_dispatch as d

def normalize(plate):
    if not isinstance(plate,str) or len(plate)>32 or not re.fullmatch(r"[A-Za-z0-9 -]+",plate):
        raise ValueError("Matrícula inválida.")
    p=re.sub(r"[ -]","",plate.upper())
    if not re.fullmatch(r"[A-Z0-9]{2,12}",p):raise ValueError("Matrícula inválida.")
    return p

def known():
    value=d.read_json(d.ROOT/"av_known_plates.json",{})
    if not isinstance(value,dict):raise ValueError("Biblioteca inválida.")
    return value

def public():
    with d.LOCK:
        labels=known()
        now=time.time()
        rows=[]
        for v in d.state().values():
            if v.get("time",0)<now-d.RETENTION or v.get("status")!="candidate":continue
            try:p=normalize(v.get("candidate"))
            except ValueError:continue
            rows.append({**{k:v.get(k) for k in ("event_id","camera","candidate","event_time","time","mode","ms","detect_ms")},"known":p in labels,"label":labels.get(p,{}).get("label",""),"confirmed":v.get("confirmed") is True})
        cfg=d.config()
        attempts=[]
        for v in d.state().values():
            if v.get("time",0)<now-d.RETENTION or v.get("status") not in ("candidate","no_plate","no_read","error"):continue
            if not isinstance(v.get("event_id"),str) or not isinstance(v.get("camera"),str):continue
            attempts.append({k:v.get(k) for k in ("event_id","camera","status","message","time","event_time","attempt","mode")})
        return {"attempts":sorted(attempts,key=lambda v:v["time"],reverse=True)[:d.MAX_RESULTS],
                "dispatch_scope":{"since":cfg.get("since",0),"cameras":cfg.get("cameras",[])},
                "dispatch_status":dict(d.STATUS),"known":[{"plate":p,**v} for p,v in sorted(labels.items())],"history":sorted(rows,key=lambda x:x["time"],reverse=True)[:d.MAX_RESULTS],"retention_hours":d.RETENTION//3600,"max_results":d.MAX_RESULTS,"dispatch_enabled":d.config()["enabled"] and d.standalone_authorized(d.config()),"mode":d.registry.read().get("processing_mode","B")}

def change(value):
    if isinstance(value,dict) and value.get("action")=="confirm":
        if (set(value)!={"action","event_id","camera","candidate","confirmed"}
                or type(value["confirmed"]) is not bool
                or not isinstance(value["event_id"],str)
                or not d.EVENT_RE.fullmatch(value["event_id"])
                or not isinstance(value["camera"],str)):
            raise ValueError("Confirmação inválida.")
        candidate = normalize(value["candidate"])
        with d.LOCK:
            results = d.state()
            row = results.get(value["event_id"], {})
            if (row.get("status") != "candidate" or row.get("camera") != value["camera"]
                    or row.get("event_id") != value["event_id"]
                    or row.get("time",0) < time.time() - d.RETENTION
                    or normalize(row.get("candidate")) != candidate):
                raise ValueError("A leitura mudou ou expirou. Atualiza o histórico.")
            # Keep the original timestamp so review never extends retention.
            row["confirmed"] = value["confirmed"]
            d.atomic(d.ROOT/"av_dispatch_results.json", results)
            return public()
    if not isinstance(value,dict) or value.get("action") not in ("save","remove"):raise ValueError("Operação inválida.")
    action=value["action"]
    if set(value)!=({"action","plate","label","previous"} if action=="save" else {"action","plate"}):raise ValueError("Operação inválida.")
    p=normalize(value["plate"])
    with d.LOCK:
        labels=known()
        if action=="remove":
            labels.pop(p,None)
        else:
            label=value["label"]
            if not isinstance(label,str) or not label.strip() or len(label)>80 or any(ord(c)<32 for c in label):raise ValueError("Nome de veículo inválido.")
            prev=normalize(value["previous"]) if value["previous"] else p
            if prev!=p and p in labels:raise ValueError("Matrícula já registada.")
            if prev!=p:labels.pop(prev,None)
            if p not in labels and len(labels)>=500:raise ValueError("Limite de 500 veículos.")
            labels[p]={"label":label.strip()}
        d.atomic(d.ROOT/"av_known_plates.json",labels)
        return public()
