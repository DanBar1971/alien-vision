"""Restricted object-learning proxy to an existing registered LAN NEXO."""
import http.client
import json
try:
    from frigate.api import av_agent_registry as registry
except ImportError:
    import av_agent_registry as registry

def connection_setup():
    """Read-only registry diagnostics; never expose tokens or contact unregistered hosts."""
    entries = registry.read()["servers"]
    return {"servers": [{"name": s["name"], "ip": s["ip"]} for s in entries if s["key_configured"] and s["port"] == 8098],
            "setup": [{"name": s["name"], "ip": s["ip"], "port": s["port"], "state": "wrong_port" if s["port"] != 8098 else "missing_key" if not s["key_configured"] else "configured"} for s in entries]}

def servers():
    return connection_setup()["servers"]

def request(ip,body=None):
    if not isinstance(ip,str):raise ValueError("Seleciona um servidor registado.")
    with registry.LOCK:
        server=next((s for s in registry._read()["servers"] if s["ip"]==ip and s["port"]==8098 and s["token"]),None)
    if not server:raise ValueError("Regista primeiro o servidor e a chave no NEXO IA.")
    if body is not None:
        if not isinstance(body,dict) or body.get("action") not in ("defaults","seed","seed_all","add","train","test","validate"):
            raise ValueError("Operação inválida.")
        action=body["action"]
        required={"action"} if action in ("defaults","seed_all") else {"action","name"}
        if action in ("add","test","validate"):required.add("image_b64")
        if action=="validate":
            if type(body.get("unknown")) is not bool:raise ValueError("Tipo de validação inválido.")
            required.update(("category","unknown"))
            if not body["unknown"]:required.add("label")
        if action=="add":required.update(("category","label"))
        if set(body)!=required:raise ValueError("Campos inválidos.")
        if action in ("add","test","validate"):registry.manual_image(body)
        if "name" in body and (not isinstance(body["name"],str) or not 1<=len(body["name"])<=60):raise ValueError("Nome inválido.")
        if "label" in body and (not isinstance(body["label"],str) or not 1<=len(body["label"])<=60):raise ValueError("Classe inválida.")
        if "category" in body and body["category"] not in ("car","truck","motorcycle","bicycle","dog","cat","bird","package","other"):raise ValueError("Categoria inválida.")
    payload=json.dumps(body,ensure_ascii=False).encode() if body is not None else None
    if payload is not None and len(payload)>720*1024:raise ValueError("Pedido demasiado grande.")
    conn=http.client.HTTPConnection(server["ip"],8098,timeout=22 if body else 8)
    try:
        headers={"Authorization":"Bearer "+server["token"],"Accept":"application/json"}
        if body is not None:headers["Content-Type"]="application/json"
        conn.request("POST" if body is not None else "GET","/api/v1/objects",body=payload,headers=headers)
        res=conn.getresponse()
        raw=res.read(1024*1024+1)
        if len(raw)>1024*1024:raise ValueError("Resposta demasiado grande.")
        if res.status==403:raise ValueError("Acesso recusado. Confirma a chave API, o IPv4 do ALIEN VISION autorizado no CORE e a permissão de objetos; guarda a ligação.")
        if res.status==404:raise ValueError("API de objetos indisponível nesta versão do NEXO. Consulta as atualizações do CORE.")
        data=json.loads(raw)
        if res.status!=200:raise ValueError(str(data.get("error","Erro no motor NEXO"))[:200])
        if not isinstance(data,dict) or not isinstance(data.get("models"),list) or len(data["models"])>16:raise ValueError("Resposta incompatível.")
        return data
    except (OSError,http.client.HTTPException,TypeError,AttributeError) as e:
        raise ValueError("Sem resposta do NEXO. Confirma ligação, porta 8098 e autorizações.") from None
    finally:conn.close()
