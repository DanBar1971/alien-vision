"""Build-time verified CC0 audio assets; runtime copies only local files.
No network at startup, no automatic sound playback, no overwrite of user files.
"""
import hashlib
import math
import os
from pathlib import Path
import struct
import sys
import urllib.request
import wave

BASE="https://raw.githubusercontent.com/vighriday/stay-for-dogs/c707929174edca71f6e67e32af1f10ecfe9c666e/public/test-audio/"
ASSETS={
    "Caes-a-ladrar.mp3":("dog/612856-dogs-bark-and-howl.mp3",150432,"671e95ffc73f76b139cdcf3bf5d073b07d6b2e50"),
    "Bater-a-porta.mp3":("control/193866-door-knock-38-wav.mp3",119520,"acbee5db54040fa87d15b0430952885979156027"),
}
BUNDLE=Path("/opt/frigate/av_sounds")
DEST=Path("/av_media/ALIEN_AUDIO")

def verified(data,size,sha):
    return len(data)==size and hashlib.sha1(("blob %d\0"%size).encode()+data).hexdigest()==sha

def build():
    BUNDLE.mkdir(parents=True,exist_ok=True)
    for name,(path,size,sha) in ASSETS.items():
        with urllib.request.urlopen(BASE+path,timeout=20) as res:
            data=res.read(size+1)
        if not verified(data,size,sha):raise ValueError("Sound integrity mismatch: "+name)
        (BUNDLE/name).write_bytes(data)
    # Original short synthetic doorbell; not a recording or sampled work.
    with wave.open(str(BUNDLE/"Campainha.wav"),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        data=[]
        for i in range(24000):
            t=i/16000
            f=880 if t<.6 else 660
            local=t if t<.6 else t-.6
            env=min(1,local/.015)*math.exp(-local*6)
            data.append(int(8000*env*math.sin(2*math.pi*f*local)))
        w.writeframes(struct.pack("<%dh"%len(data),*data))

def install():
    if DEST.is_symlink():raise ValueError("Refusing symbolic sound directory.")
    DEST.mkdir(exist_ok=True)
    for name in (*ASSETS,"Campainha.wav"):
        path=DEST/name
        # Exclusive create, including no overwrite of symlinks or existing files.
        data=(BUNDLE/name).read_bytes()
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644)
        except FileExistsError:continue
        with os.fdopen(fd,"wb") as f:f.write(data)

if __name__=="__main__":
    if sys.argv[1:]==["build"]:build()
    elif sys.argv[1:]==["install"]:install()
    else:raise SystemExit("build or install required")
