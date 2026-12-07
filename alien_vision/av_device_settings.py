"""Explicit, bounded ICSee/Xiongmai hardware configuration, not NVR settings.
DVR-IP field mapping references dbuezas/icsee-ptz (MIT; LICENSE.icsee-ptz)
and OpenIPC/python-dvr. Read before write, verify single-channel identity and
read back. Never expose raw configuration, arbitrary commands or credentials.
"""
import copy
import socket
try:
    from frigate.api import av_camera_manager as d
except ImportError:
    import av_camera_manager as d

# section -> protocol configuration, per-channel, fields.
# Only known reversible settings. Codec, network, privacy, credentials,
# firmware and recording switches are deliberately not writable here.
HEX={"0x00000000":"Desligado","0x00000001":"Ligado"}
BOOL={False:"Desligado",True:"Ligado"}
BIT={0:"Desligado",1:"Ligado"}
SECTIONS={
 "colour":("AVEnc.VideoColor",True,{
  "brightness":("Brilho",(0,"VideoColorParam","Brightness"),(0,100)),
  "contrast":("Contraste",(0,"VideoColorParam","Contrast"),(0,100)),
  "saturation":("Saturação",(0,"VideoColorParam","Saturation"),(0,100)),
  "hue":("Tonalidade",(0,"VideoColorParam","Hue"),(0,100)),
 }),
 "image":("Camera.Param",True,{
  "flip":("Inverter imagem",("PictureFlip",),HEX),
  "mirror":("Espelhar imagem",("PictureMirror",),HEX),
  "flicker":("Anti-flicker",("RejectFlicker",),HEX),
  "ircut":("Filtro IR",("IRCUTMode",),{0:"Com iluminação IR",1:"Automático"}),
  "gain":("Ganho",("GainParam","Gain"),(0,100)),
  "day_noise":("Redução ruído dia",("Day_nfLevel",),(0,5)),
  "night_noise":("Redução ruído noite",("Night_nfLevel",),(0,5)),
  "exposure":("Sensibilidade exposição",("AeSensitivity",),(1,10)),
 }),
 "night":("Camera.ParamEx",True,{
  "night_enhance":("Melhoria noturna",("NightEnhance",),BIT),
  "starlight":("Starlight",("LowLuxMode",),BIT),
  "lens":("Correção da lente",("Ldc",),BIT),
  "stabilize":("Estabilização",("Dis",),BIT),
  "low_light":("Compensação pouca luz",("MicroFillLight",),BIT),
  "day_night":("Modo dia/noite",("DayNightSwitch","SwitchMode"),{0:"Automático",1:"Dia",2:"Noite"}),
  "metering":("Medição exposição",("AeMeansure",),{0:"Média",1:"Centro"}),
 }),
 "fog":("Camera.ClearFog",True,{
  "enabled":("Anti-nevoeiro",("enable",),BOOL),
  "level":("Intensidade anti-nevoeiro",("level",),(1,100)),
 }),
 "light":("Camera.WhiteLight",False,{
  "brightness":("Intensidade luz branca",("Brightness",),(1,100)),
  "duration":("Duração luz por movimento (s)",("MoveTrigLight","Duration"),(5,300)),
 }),
 "motion":("Detect.MotionDetect",True,{
  "sensitivity":("Sensibilidade movimento",("Level",),(1,6)),
 }),
}
LABELS={"colour":"Cor e imagem","image":"Imagem avançada","night":"Visão noturna","fog":"Anti-nevoeiro","light":"Iluminação física","motion":"Sensibilidade de movimento"}

def section_spec(section):
    if not isinstance(section,str) or section not in SECTIONS:raise ValueError("Grupo de parâmetros não suportado.")
    return SECTIONS[section]

def get_path(data,path):
    try:
        for key in path:data=data[key]
        return data
    except (IndexError,KeyError,TypeError):return None

def equal(a,b):
    return type(a) is type(b) and a==b

def valid(value,rule):
    if isinstance(rule,tuple):return type(value) is int and rule[0]<=value<=rule[1]
    return any(equal(value,k) for k in rule)

def fields(data,section):
    out=[]
    for key,(label,path,rule) in section_spec(section)[2].items():
        value=get_path(data,path)
        if not valid(value,rule):continue
        row={"id":key,"label":label,"value":value}
        if isinstance(rule,tuple):row.update(kind="number",minimum=rule[0],maximum=rule[1])
        else:row.update(kind="select",options=[{"value":v,"label":t} for v,t in rule.items()])
        out.append(row)
    return out

def config_value(s,section):
    name,channel,_=section_spec(section)
    # Per-channel suffix is used by this firmware family. No guessed writes.
    wire=name+".[0]" if channel else name
    reply=s.exchange(1042,{"Name":wire,"SessionID":"0x%08X"%s.session})
    if reply.get("Ret") not in d.OK:return wire,None
    data=reply.get(wire)
    if not isinstance(data,(dict,list)):return wire,None
    return wire,data

def execute(cameras,name,section,change=None):
    section_spec(section)
    if not isinstance(name,str) or name not in cameras:raise ValueError("Câmara inexistente.")
    c=cameras[name].onvif
    host=d.target(c.host)
    if not c.user:raise ValueError("Configura primeiro as credenciais ONVIF/DVR-IP.")
    if not d.LOCK.acquire(blocking=False):return {"status":"busy","fields":[]}
    attempted=False
    try:
        with socket.create_connection((host,34567),timeout=2.5) as sock:
            s=d.Session(sock)
            if not s.login(str(c.user),str(c.password or "")):return {"status":"authentication_rejected","fields":[]}
            s.negotiate()
            identity=d.hardware_identity(s.query("SystemInfo"))
            titles=s.query("ChannelTitle")
            if not identity or not d.valid_titles(titles) or len(titles)!=1:
                return {"status":"unsupported_single_channel_identity","fields":[]}
            wire,data=config_value(s,section)
            if data is None:return {"status":"unsupported","fields":[]}
            current=fields(data,section)
            result={"status":"readable","fields":current,"serial":identity["serial"]}
            if change is None:return result
            if identity["serial"]!=change["serial"]:return {**result,"status":"identity_changed"}
            key=change["field"]
            spec=section_spec(section)[2].get(key)
            if spec is None:raise ValueError("Campo não suportado.")
            _,path,rule=spec
            before=get_path(data,path)
            if not valid(before,rule) or not valid(change["value"],rule):raise ValueError("Valor não permitido para este campo.")
            if not equal(before,change["expected"]):return {**result,"status":"conflict"}
            if equal(before,change["value"]):return {**result,"status":"unchanged"}
            new=copy.deepcopy(data);dest=new
            for k in path[:-1]:dest=dest[k]
            dest[path[-1]]=change["value"]
            attempted=True
            s.exchange(1040,{"Name":wire,"SessionID":"0x%08X"%s.session,wire:new})
            _,after=config_value(s,section)
            return {"status":"verified" if equal(get_path(after,path),change["value"]) else "unverified",
                    "fields":fields(after,section),"serial":identity["serial"]}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError,ImportError):
        return {"status":"unverified" if attempted else "unavailable","fields":[]}
    finally:d.LOCK.release()

def change(cameras,body):
    if not isinstance(body,dict) or set(body)!={"camera","section","field","value","expected","serial","confirmed"} or body["confirmed"] is not True or not isinstance(body["field"],str) or not isinstance(body["serial"],str) or not 1<=len(body["serial"])<=128:
        raise ValueError("Confirma a alteração física da câmara.")
    return execute(cameras,body["camera"],body["section"],body)
