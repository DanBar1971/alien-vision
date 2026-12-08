"""Subprocess-only Tapo adapter, PyTapo 3.4.43 (MIT).
Do not use the library's automatic cruise cancellation or retry a physical write.
The explicit allowlist covers one request at a time; no arbitrary RPC or cloud API.
"""
import contextlib
import json
import re
import socket
import sys

READ={"getDeviceInfo","get_device_info","getPresetConfig","getLdc","getPatrolAction","getPatrolSchedule","getAudioConfig","getTargetTrackConfig","getLensMaskConfig","getNightVisionCapability","getBatteryStatus","getWhitelampStatus","getPersonDetectionConfig","getQuickRespList","getSmartTrackConfig"}
WRITE={"motorMove","motorMoveToPreset","setLdc","setPatrolStatus","setSpeakerVolume","setMicrophoneVolume","reverseWhitelampStatus","setTargetTrackConfig","setPersonDetectionConfig","playQuickResp","setSmartTrackConfig","addMotorPostion"}

def permitted(request,write):
    if request=={"method":"get","motor":{"name":["capability"]}}:return True
    if not isinstance(request,dict) or request.get("method")!="multipleRequest":return False
    rows=request.get("params",{}).get("requests",[])
    return isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict) and (rows[0].get("method") in READ or (write and rows[0].get("method") in WRITE))

def adapter(Tapo):
    class SafeTapo(Tapo):
        allow_write=False
        def executeFunction(self,method,params,retry=False):
            # Upstream error -64303 triggers setCruise(False) unless retry=True.
            return super().executeFunction(method,params,True)
        def performRequest(self,requestData,loginRetryCount=0):
            if not permitted(requestData,self.allow_write):raise RuntimeError("RPC refused")
            rows=requestData.get("params",{}).get("requests",[])
            write=bool(rows and rows[0].get("method") in WRITE)
            t=self.transport
            self.asyncHandler.executeAsyncExecutorJob(t.authenticate)
            if write and t.method=="tpap":
                # TPAP's normal send retries even after an uncertain network
                # result. Use one authenticated round-trip, not that retry path.
                async def once():
                    async with t._getLock():
                        if not t._loggedIn():raise RuntimeError("Session expired")
                        return await t._runBlocking(t._roundTrip,json.dumps(requestData,separators=(",",":")).encode())
                reply=self.asyncHandler.executeAsyncExecutorJob(once)
            else:
                if write and t.method not in ("pytapo","klap"):raise RuntimeError("Unsupported write transport")
                async def once():
                    return await t.send(requestData,retry=10)
                reply=self.asyncHandler.executeAsyncExecutorJob(once)
            if not isinstance(reply,dict) or reply.get("error_code",0)!=0:raise RuntimeError("Camera refused")
            return reply
    return SafeTapo

def read(call):
    try:return call()
    except Exception:return None

def dig(value,*keys):
    for k in keys:
        if not isinstance(value,dict):return None
        value=value.get(k)
    return value

def clean(value):
    return value if isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9_. -]{1,80}",value) else None

def volume(value):
    if type(value) is int:return value if 0<=value<=100 else None
    if isinstance(value,str) and re.fullmatch(r"[0-9]{1,3}",value):
        n=int(value)
        return n if 0<=n<=100 else None
    return None

def motor(c):
    result=read(c.getMotorCapability)
    cap=dig(result,"motor","capability") or dig(result,"result","motor","capability")
    return isinstance(cap,(dict,list)) and bool(cap)

def preset_list(raw):
    if not isinstance(raw,dict):return []
    return [{"id":str(k),"name":clean(v) or "Preset "+str(k)} for k,v in raw.items() if type(k) in (str,int) and re.fullmatch(r"[0-9]{1,8}",str(k))][:32]

def presets(c):return preset_list(read(c.getPresets))

def patrol(c):
    return clean(dig(read(c.getCruise),"patrol","patrol","action"))

def audio(c):
    raw=dig(read(c.getAudioConfig),"audio_config")
    return {"speaker":volume(dig(raw,"speaker","volume")),"microphone":volume(dig(raw,"microphone","volume"))}

def privacy(c):return dig(read(c.getPrivacyMode),"enabled")
def track(c):return dig(read(c.getAutoTrackTarget),"enabled")
def lamp_state(c):
    # Battery cameras may expose actual spotlight state rather than force_wtl_state.
    actual=dig(read(c.getWhitelampStatus),"status")
    if type(actual) in (str,int) and str(actual) in ("0","1"):
        return (str(actual)=="1","toggle")
    value=read(c.getForceWhitelampState)
    return (value,"force") if type(value) is bool else (None,None)

def lamp(c):return lamp_state(c)[0]

def model(c):
    row=dig(c.basicInfo,"device_info","basic_info") or c.basicInfo
    return clean(dig(row,"device_model") or dig(row,"model"))

def motor_mode(c):
    if motor(c):return "confirmed"
    # Exact authenticated model with manufacturer-documented pan/tilt hardware.
    # This is an explicit manual trial, not a claim that the RPC works.
    if model(c)=="C610":return "experimental"
    return None

def bool_state(value):
    return value=="on" if value in ("on","off") else None

def tracking_state(c):
    value=bool_state(track(c))
    if value is not None:return value,None
    row=dig(read(c.getSmartTrackConfig),"smart_track","smart_track_info")
    if isinstance(row,dict):
        for k in ("person_enabled","human_enabled","people_enabled","motion_enabled"):
            value=bool_state(row.get(k))
            if value is not None:return value,k
    return None,None

def person(c):return bool_state(dig(read(c.getPersonDetection),"enabled"))

def quick_sounds(c):
    raw=read(c.getQuickResponseList)
    rows=dig(raw,"quick_response","quick_resp_audio") or dig(raw,"quick_resp_audio")
    if not isinstance(rows,list):return []
    result=[]
    for row in rows[:32]:
        if not isinstance(row,dict):continue
        ident=row.get("id")
        if type(ident) not in (int,str) or not re.fullmatch(r"[0-9]{1,8}",str(ident)):continue
        result.append({"id":str(ident),"name":clean(row.get("name")) or "Som "+str(ident)})
    return result

def inspect(c):
    info=c.basicInfo
    row=dig(info,"device_info","basic_info") or info
    mode=motor_mode(c)
    raw_presets=read(c.getPresets)
    return {"status":"authenticated","model":clean(dig(row,"device_model") or dig(row,"model")),
        "firmware":clean(dig(row,"sw_version") or dig(row,"fw_ver")),
        "transport":clean(c.transport.method),"motor":mode=="confirmed","motor_mode":mode,"presets":preset_list(raw_presets),"preset_supported":isinstance(raw_presets,dict),
        "light":lamp(c),"patrol":patrol(c),"audio":audio(c),"tracking":tracking_state(c)[0],"person":person(c),"sounds":quick_sounds(c)}

def operation(c,action,value):
    if action=="probe":return inspect(c)
    # No automatic changes to privacy, tracking, or any running patrol.
    if action in ("move","preset","preset_add","patrol"):
        if privacy(c)=="on" or (action!="patrol" and (tracking_state(c)[0] is True or patrol(c) not in (None,"idle"))):
            return {"status":"blocked"}
    if action=="move":
        mode=motor_mode(c)
        if not mode:return {"status":"unsupported"}
        if mode=="experimental" and patrol(c)!="idle":return {"status":"blocked"}
        args={"up":(0,5),"down":(0,-5),"left":(-5,0),"right":(5,0)}[value]
        command=lambda:c.moveMotor(*args)
    elif action=="preset":
        if not motor_mode(c) or value not in {p["id"] for p in presets(c)}:return {"status":"unsupported"}
        command=lambda:c.setPreset(value,retry=True)
    elif action=="preset_add":
        if not motor_mode(c) or not isinstance(read(c.getPresets),dict):return {"status":"unsupported"}
        # Save current position, never move the camera or delete a preset.
        command=lambda:c.executeFunction("addMotorPostion",{"preset":{"set_preset":{"name":value,"save_ptz":"1"}}})
    elif action=="light":
        previous,method=lamp_state(c)
        if previous is None:return {"status":"unsupported"}
        if previous==value:return {"status":"accepted","state":previous}
        command=c.reverseWhitelampStatus if method=="toggle" else lambda:c.setForceWhitelampState(value)
    elif action=="patrol":
        if patrol(c) is None:return {"status":"unsupported"}
        if value and (tracking_state(c)[0] is True or len(presets(c))<2 or not read(c.getPatrolSchedule)):return {"status":"blocked"}
        command=lambda:c.setPatrolStatus(value)
    elif action=="tracking":
        previous,key=tracking_state(c)
        if previous is None:return {"status":"unsupported"}
        if value and (privacy(c)=="on" or patrol(c)!="idle"):return {"status":"blocked"}
        command=(lambda:c.setSmartTrackConfig(key,value)) if key else (lambda:c.setAutoTrackTarget(value))
    elif action=="person":
        if person(c) is None:return {"status":"unsupported"}
        command=lambda:c.setPersonDetection(value)
    elif action=="quick_sound":
        if value not in {p["id"] for p in quick_sounds(c)}:return {"status":"unsupported"}
        command=lambda:c.playQuickResponse(value)
    elif action in ("speaker","microphone"):
        if audio(c)[action] is None:return {"status":"unsupported"}
        command=lambda:c.setSpeakerVolume(value) if action=="speaker" else c.setMicrophone(volume=value)
    else:return {"status":"unsupported"}
    c.allow_write=True
    try:command()
    finally:c.allow_write=False
    # Re-read only the relevant setting, never re-send a physical command.
    result={"status":"accepted"}
    if action=="preset_add":result["state"]=presets(c)
    elif action=="light":result["state"]=lamp(c)
    elif action=="tracking":result["state"]=tracking_state(c)[0]
    elif action=="person":result["state"]=person(c)
    elif action=="patrol":result["state"]=patrol(c)
    elif action in ("speaker","microphone"):result["state"]=audio(c)[action]
    return result

def limit_socket(host):
    # The worker is dedicated to a single configured IPv4 camera on 443.
    # No redirect, DNS-derived peer, arbitrary LAN target or cloud connection.
    def check(sock,address):
        if sock.family != socket.AF_INET or not isinstance(address,tuple) or len(address)<2 or address[0]!=host or address[1]!=443:
            raise OSError("Connection outside Tapo control target refused")
    original_connect=socket.socket.connect
    original_connect_ex=socket.socket.connect_ex
    def connect(sock,address):
        check(sock,address)
        return original_connect(sock,address)
    def connect_ex(sock,address):
        check(sock,address)
        return original_connect_ex(sock,address)
    socket.socket.connect=connect
    socket.socket.connect_ex=connect_ex

def main():
    # Separate dependency directory; never replace the NVR's Python packages.
    sys.path.insert(0,"/opt/av-tapo-deps")
    data=json.loads(sys.stdin.read(8192))
    result={"status":"failed"}
    with contextlib.redirect_stdout(sys.stderr):
        c=None
        try:
            from pytapo import Tapo
            limit_socket(data["host"])
            Safe=adapter(Tapo)
            c=Safe(data["host"],data["user"],data["password"],controlPort=443,retryStok=False,
                printDebugInformation=False,printWarnInformation=False)
            result=operation(c,data["action"],data["value"])
        except Exception:
            if c is not None:result={"status":"command_failed"}
        finally:
            if c is not None:read(c.close)
    print(json.dumps(result,separators=(",",":")))

if __name__=="__main__":main()
