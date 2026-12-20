"""Offline-only four-point road calibration on existing anonymous video tracks."""
import math
from collections import deque

VEHICLES={"vehicle","car","motorcycle","bus","truck","bike","bicycle","van"}
def number(x):
    return type(x) in (int,float) and math.isfinite(x)

def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

def homography(points,width,length):
    if not isinstance(points,list) or len(points)!=4 or not all(isinstance(p,list) and len(p)==2 and all(number(v) and 0<=v<=1 for v in p) for p in points):
        raise ValueError("Marca quatro pontos válidos na imagem.")
    if not number(width) or not number(length) or not .5<=width<=100 or not .5<=length<=200:
        raise ValueError("Dimensões reais fora dos limites.")
    turns=[cross(points[i],points[(i+1)%4],points[(i+2)%4]) for i in range(4)]
    if not (all(v>.0001 for v in turns) or all(v<-.0001 for v in turns)):
        raise ValueError("Quadrilátero inválido: marca os quatro cantos pela ordem.")
    dst=[(0,0),(width,0),(width,length),(0,length)]
    a=[]
    for (x,y),(u,v) in zip(points,dst):
        a.extend([[x,y,1,0,0,0,-u*x,-u*y,u],[0,0,0,x,y,1,-v*x,-v*y,v]])
    for i in range(8):
        k=max(range(i,8),key=lambda j:abs(a[j][i]))
        a[i],a[k]=a[k],a[i]
        pivot=a[i][i]
        if abs(pivot)<1e-10:raise ValueError("Calibração singular.")
        a[i]=[v/pivot for v in a[i]]
        for j in range(8):
            if j!=i:
                f=a[j][i];a[j]=[x-f*y for x,y in zip(a[j],a[i])]
    h=[row[-1] for row in a]
    def project(p):
        x,y=p
        if not (all(cross(points[i],points[(i+1)%4],p)>=-1e-8 for i in range(4)) or all(cross(points[i],points[(i+1)%4],p)<=1e-8 for i in range(4))):return None
        den=h[6]*x+h[7]*y+1
        if abs(den)<1e-9:return None
        u,v=(h[0]*x+h[1]*y+h[2])/den,(h[3]*x+h[4]*y+h[5])/den
        if not math.isfinite(u) or not math.isfinite(v) or not -1e-5<=u<=width+1e-5 or not -1e-5<=v<=length+1e-5:return None
        return u,v
    if any(project(p) is None or math.dist(project(p),q)>1e-4 for p,q in zip(points,dst)):raise ValueError("Calibração instável.")
    def inverse(u,v):
        a,b,c=h[0]-u*h[6],h[1]-u*h[7],u-h[2]
        d,e,f=h[3]-v*h[6],h[4]-v*h[7],v-h[5]
        det=a*e-b*d
        if abs(det)<1e-10:raise ValueError("Linha de calibração instável.")
        result=[(c*e-b*f)/det,(a*f-c*d)/det]
        if not all(math.isfinite(x) and -1e-6<=x<=1+1e-6 for x in result):raise ValueError("Linha fora da imagem.")
        return [min(1,max(0,x)) for x in result]
    project.inverse=inverse
    return project

def valid_track(row):
    """Only unambiguous, normalized, positive-area vehicle observations."""
    if not isinstance(row,dict):return None
    label,tid,epoch=row.get("class"),row.get("track_id"),row.get("epoch")
    box=row.get("box")
    if (not isinstance(label,str) or label not in VEHICLES or
        type(tid) is not int or tid<0 or type(epoch) is not int or epoch<0 or
        not isinstance(box,list) or len(box)!=4 or not all(number(v) and 0<=v<=1 for v in box) or
        not (box[0]<box[2] and box[1]<box[3])):
        return None
    return (label,epoch,tid)

def estimate(report,points,width,length,fixed_camera):
    if fixed_camera is not True:raise ValueError("Confirma que a câmara ficou imóvel durante todo o vídeo.")
    if report.get("summary",{}).get("kind")!="video":raise ValueError("Analisa primeiro um vídeo MP4.")
    window = report["summary"].get("window")
    if window is not None and (not isinstance(window,dict) or window.get("coverage_complete") is not True or not number(window.get("sample_fps")) or not 2<=window["sample_fps"]<=10):
        raise ValueError("Cobertura insuficiente para medir. Analisa um intervalo mais curto com pelo menos 2 FPS.")
    project=homography(points,width,length)
    frames=report.get("frames",[])
    if not isinstance(frames,list) or len(frames)>300:raise ValueError("Relatório inválido.")
    windows={};results=[];last=None
    # The worker preserves IDs across sampled-frame intervals up to 0.75 s.
    # Four samples at 2 FPS (including source-frame quantization) need >1.5 s.
    max_gap=.75;speed_window=2.25
    seen=set();inside=set();diagnostics={"frames":len(frames),"vehicle_detections":0,"vehicle_track_samples":0,"inside_samples":0,"outside_samples":0,"longest_window_samples":0,"timestamp_resets":0,"invalid_track_samples":0,"ambiguous_track_samples":0,"invalid_frames":0,"first_t_s":None,"last_t_s":None}
    # Count the first confirmed crossing per class/epoch/track of the transverse
    # centre line. No interpolation across missing detections, timestamp gaps,
    # or tracking resets; hysteresis avoids centre-line jitter.
    sides={};counted=set();crossings=[];margin=min(.25,length*.05);line=length/2
    for frame in frames:
        t=frame.get("t_s") if isinstance(frame,dict) else None
        if not number(t) or t<0:
            windows.clear();sides.clear();last=None
            diagnostics["invalid_frames"]+=1
            continue
        tracks=frame.get("tracks",[])
        objects=frame.get("objects",[])
        if not isinstance(tracks,list) or len(tracks)>200 or not isinstance(objects,list):
            windows.clear();sides.clear();last=None
            diagnostics["invalid_frames"]+=1
            continue
        if diagnostics["first_t_s"] is None:diagnostics["first_t_s"]=t
        diagnostics["last_t_s"]=t
        diagnostics["vehicle_detections"]+=sum(isinstance(o,dict) and isinstance(o.get("class"),str) and o["class"] in VEHICLES for o in objects)
        if last is not None and not 0<t-last<=max_gap:
            windows.clear();sides.clear();diagnostics["timestamp_resets"]+=1
        last=t;active=set()
        observations={}
        ambiguous=set()
        for row in tracks:
            if not isinstance(row,dict):
                diagnostics["invalid_track_samples"]+=1
                continue
            label,tid,epoch=row.get("class"),row.get("track_id"),row.get("epoch")
            if not isinstance(label,str) or label not in VEHICLES:
                continue
            key=valid_track(row)
            # Even an invalid duplicate makes that ID's position ambiguous.
            identity=(label,epoch,tid) if type(tid) is int and tid>=0 and type(epoch) is int and epoch>=0 else None
            if key is None:
                diagnostics["invalid_track_samples"]+=1
                if identity is not None:ambiguous.add(identity)
                continue
            if key in observations:ambiguous.add(key)
            else:observations[key]=row
        for key in ambiguous:
            windows.pop(key,None);sides.pop(key,None)
        diagnostics["ambiguous_track_samples"]+=len(ambiguous)
        for key,row in observations.items():
            if key in ambiguous:continue
            label,epoch,tid=key
            box=row["box"]
            seen.add(key);diagnostics["vehicle_track_samples"]+=1
            pos=project(((box[0]+box[2])/2,box[3]))
            if pos is None:
                diagnostics["outside_samples"]+=1;windows.pop(key,None);sides.pop(key,None);continue
            inside.add(key);diagnostics["inside_samples"]+=1
            active.add(key);w=windows.setdefault(key,deque())
            if w and not 0<t-w[-1][0]<=max_gap:w.clear()
            w.append((t,pos))
            side=-1 if pos[1]<line-margin else 1 if pos[1]>line+margin else 0
            if key not in counted:
                st=sides.setdefault(key,{"origin":0,"origin_hits":0,"dest_hits":0})
                if side:
                    if st["origin"]==0 or st["origin_hits"]<2:
                        if st["origin"]!=side:st.update(origin=side,origin_hits=1,dest_hits=0)
                        else:st["origin_hits"]+=1
                    elif side==st["origin"]:st["dest_hits"]=0
                    else:
                        st["dest_hits"]+=1
                        if st["dest_hits"]>=2:
                            counted.add(key)
                            crossings.append({"class":label,"epoch":epoch,"track_id":tid,"t_s":t,"direction":"1-2_to_3-4" if side==1 else "3-4_to_1-2"})
                else:
                    # Neutral strip does not confirm destination or origin.
                    if st["origin_hits"]<2:st.update(origin=0,origin_hits=0)
                    st["dest_hits"]=0
            while w and t-w[0][0]>speed_window:w.popleft()
            diagnostics["longest_window_samples"]=max(diagnostics["longest_window_samples"],len(w))
            if len(w)>=4 and t-w[0][0]>=.5:
                speed=3.6*math.dist(pos,w[0][1])/(t-w[0][0])
                if math.isfinite(speed):results.append({"t_s":t,"class":label,"epoch":epoch,"track_id":tid,"speed_kmh":round(speed,1)})
            if len(results)>10000:raise ValueError("Limite de resultados.")
        for key in list(windows):
            if key not in active:
                # Never infer a line crossing across a missing detection. For speed,
                # allow a short gap only if the SAME tracker ID returns in time.
                sides.pop(key,None)
                if not windows[key] or t-windows[key][-1][0]>=max_gap:del windows[key]
    diagnostics.update(vehicle_tracks=len(seen),inside_tracks=len(inside))
    if window:
        diagnostics["window"] = window
    if results:diagnostics["reason"]="ok"
    elif not diagnostics["vehicle_detections"] and not seen:diagnostics["reason"]="no_vehicle_detections"
    elif not seen:diagnostics["reason"]="no_vehicle_tracks"
    elif not inside:diagnostics["reason"]="outside_calibration"
    else:diagnostics["reason"]="insufficient_continuity"
    counts={}
    for event in crossings:
        row=counts.setdefault(event["class"],{"1-2_to_3-4":0,"3-4_to_1-2":0})
        row[event["direction"]]+=1
    return {"schema":"alien.vision.speed.lab.v1","direction_counts":{"line_m":line,"image_line":[project.inverse(0,line),project.inverse(width,line)],"hysteresis_m":margin,"total":len(crossings),"by_class":counts,"crossings":crossings,"policy":"First confirmed crossing per temporary track; not a verified unique vehicle count."},"calibration":{"image_points":points,"width_m":width,"length_m":length},"estimates":results,"diagnostics":diagnostics,"note":"Experimental estimates on a flat measured plane with a stationary camera; not certified speed measurements."}
