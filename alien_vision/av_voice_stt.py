"""Manual local HA speech-to-text diagnostic, no conversation or actuator calls.
Only the known local Wyoming Whisper entity is allowed. No cloud fallback.
"""
import http.client
import json
import os
try:
    from frigate.api import av_audio as audio,av_talk as talk
except ImportError:
    import av_audio as audio,av_talk as talk

ENGINE="stt.faster_whisper"
LANGUAGE="pt"
METADATA="format=wav; codec=pcm; sample_rate=16000; bit_rate=16; channel=1; language=pt"

def readiness():
    try:
        state=audio.entity_state(ENGINE)
        caps=audio.ha("GET","/stt/"+ENGINE)
        available=state["state"]!="unavailable" and LANGUAGE in caps.get("languages",[]) and "wav" in caps.get("formats",[]) and "pcm" in caps.get("codecs",[]) and 16000 in caps.get("sample_rates",[]) and 16 in caps.get("bit_rates",[]) and 1 in caps.get("channels",[])
        return {"available":bool(available),"engine":ENGINE,"language":LANGUAGE}
    except (ValueError,TypeError,KeyError,AttributeError):
        return {"available":False,"engine":ENGINE,"language":LANGUAGE}

def submit(wav):
    token=os.environ.get("SUPERVISOR_TOKEN")
    if not token:raise ValueError("Ligação Supervisor indisponível.")
    con=http.client.HTTPConnection("supervisor",80,timeout=45)
    try:
        con.request("POST","/core/api/stt/"+ENGINE,body=wav,headers={"Authorization":"Bearer "+token,
            "Content-Type":"audio/wav","X-Speech-Content":METADATA,"Accept":"application/json"})
        r=con.getresponse()
        raw=r.read(65537)
        if r.status!=200 or len(raw)>65536:raise ValueError("Whisper local não confirmou a transcrição.")
        d=json.loads(raw)
        if d.get("result")!="success" or not isinstance(d.get("text"),str):
            raise ValueError("Whisper não reconheceu a amostra.")
        return {"engine":ENGINE,"language":LANGUAGE,"text":d["text"][:4096],"conversation_executed":False}
    except (OSError,http.client.HTTPException,TypeError,AttributeError,ValueError):
        raise ValueError("Transcrição local não confirmada; nenhuma alternativa cloud utilizada.") from None
    finally:con.close()

def transcribe(cameras,executable,body):
    if not isinstance(body,dict) or set(body)!={"camera","confirmed"} or body["confirmed"] is not True:
        raise ValueError("Confirma a captação e transcrição local no HA.")
    talk.source(cameras,body["camera"])
    if not readiness()["available"]:raise ValueError("Whisper local indisponível ou formato não suportado.")
    wav=talk.listen(cameras,executable,body)
    return submit(wav)
