"""Offline-only four-point road calibration on existing anonymous video tracks."""
import math
from collections import deque

VEHICLES={"vehicle","car","motorcycle","bus","truck","bike"}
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
    return project

def estimate(report,points,width,length,fixed_camera):
    if fixed_camera is not True:raise ValueError("Confirma que a câmara ficou imóvel durante todo o vídeo.")
    if report.get("summary",{}).get("kind")!="video":raise ValueError("Analisa primeiro um vídeo MP4.")
    project=homography(points,width,length)
    frames=report.get("frames",[])
    if not isinstance(frames,list) or len(frames)>300:raise ValueError("Relatório inválido.")
    windows={};results=[];last=None
    for frame in frames:
        t=frame.get("t_s")
        if not number(t):continue
        if last is not None and not 0<t-last<=.5:windows.clear()
        last=t;active=set()
        for row in frame.get("tracks",[])[:200]:
            label,tid,epoch=row.get("class"),row.get("track_id"),row.get("epoch")
            box=row.get("box")
            if label not in VEHICLES or type(tid) is not int or type(epoch) is not int or not isinstance(box,list) or len(box)!=4 or not all(number(v) for v in box):continue
            key=(label,epoch,tid);pos=project(((box[0]+box[2])/2,box[3]))
            if pos is None:windows.pop(key,None);continue
            active.add(key);w=windows.setdefault(key,deque())
            if w and not 0<t-w[-1][0]<=.5:w.clear()
            w.append((t,pos))
            while w and t-w[0][0]>1.5:w.popleft()
            if len(w)>=4 and t-w[0][0]>=.5:
                speed=3.6*math.dist(pos,w[0][1])/(t-w[0][0])
                if math.isfinite(speed):results.append({"t_s":t,"class":label,"epoch":epoch,"track_id":tid,"speed_kmh":round(speed,1)})
            if len(results)>10000:raise ValueError("Limite de resultados.")
        for key in list(windows):
            if key not in active:del windows[key]
    return {"schema":"alien.vision.speed.lab.v1","calibration":{"image_points":points,"width_m":width,"length_m":length},"estimates":results,"note":"Experimental estimates on a flat measured plane with a stationary camera; not certified speed measurements."}
