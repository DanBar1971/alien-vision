"""Standard Tuya IPC mappings. Never expose arbitrary DP writes.
Reference: https://developer.tuya.com/en/docs/app-development/datapointid?id=Kceuhc115prg7
Device volume range varies by model: report only, until schema is verified.
"""
FIELDS={
 "101":("indicator","Indicador de estado", "bool",None),
 "103":("flip","Inversão vertical da imagem","bool",None),
 "104":("osd","Marca temporal da câmara","bool",None),
 "106":("motion_sensitivity","Sensibilidade de movimento","enum",{"0":"Baixa","1":"Média","2":"Alta"}),
 "108":("nightvision","Visão noturna IR","enum",{"0":"Automática","1":"Desligada","2":"Ligada"}),
 "134":("motion_alert","Alertas de movimento","bool",None),
 "139":("sound_alert","Alertas de som","bool",None),
 "140":("sound_sensitivity","Sensibilidade de som","enum",{"0":"Baixa","1":"Média","2":"Alta"}),
 "160":("speaker_volume","Volume do altifalante (valor anunciado)","read_int",None),
}
def valid(dp,value,write=False):
    if dp not in FIELDS:return False
    kind=FIELDS[dp][2]
    if kind=="bool":return type(value) is bool
    if kind=="enum":return isinstance(value,str) and value in FIELDS[dp][3]
    if kind=="read_int":return not write and type(value) is int and 0<=value<=100
    return False

def fields(dps):
    return [{"id":k,"code":row[0],"label":row[1],"kind":row[2],"options":row[3],"value":dps[k],"editable":row[2]!="read_int"} for k,row in FIELDS.items() if k in dps and valid(k,dps[k])]

def report(dps):
    return {"fields":fields(dps),"datapoints":sorted((str(k) for k in dps if str(k).isdigit() and len(str(k))<=4),key=int)[:200]}

def operate(device,action,dp=None,value=None,expected=None):
    raw=device.status()
    if not isinstance(raw,dict) or not isinstance(raw.get("dps"),dict) or "Err" in raw:return {"status":"failed"}
    before={str(k):v for k,v in raw["dps"].items()}
    if not before:return {"status":"failed"}
    if action=="probe":return {"status":"authenticated",**report(before)}
    if action!="write" or dp not in before or not valid(dp,before[dp]) or not valid(dp,value,True):return {"status":"unsupported",**report(before)}
    if before[dp]!=expected:return {"status":"conflict",**report(before)}
    if before[dp]==value:return {"status":"confirmed",**report(before)}
    # Exactly one write. Never resend when the result is uncertain.
    try:
        result=device.set_value(int(dp),value)
        if isinstance(result,dict) and "Err" in result:return {"status":"unconfirmed",**report(before)}
        after=device.status()
    except Exception:return {"status":"unconfirmed",**report(before)}
    data=after.get("dps") if isinstance(after,dict) else None
    if not isinstance(data,dict):return {"status":"unconfirmed",**report(before)}
    data={str(k):v for k,v in data.items()}
    return {"status":"confirmed" if data.get(dp)==value else "unconfirmed",**report(data)}
