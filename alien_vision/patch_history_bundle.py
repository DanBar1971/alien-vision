"""Patch only the pinned recording HLS configuration, not the live player."""
from pathlib import Path
import re

ANCHOR=re.compile(r'maxBufferLength\s*:\s*10\s*,\s*maxBufferSize\s*:\s*(?:2[eE]\+?7|20000000|20\s*\*\s*(?:1000|1e3)\s*\*\s*(?:1000|1e3)|20e6|2e4\s*\*\s*1e3|20\s*\*\s*1e6)\s*,\s*startPosition\s*:')
REPLACEMENT='maxBufferLength:30,maxBufferSize:60000000,maxMaxBufferLength:60,backBufferLength:20,startFragPrefetch:true,startPosition:'

def patch(root):
    hits=[]
    for p in root.rglob("*.js"):
        if p.name.startswith("av-"):continue
        s=p.read_text()
        for m in ANCHOR.finditer(s):hits.append((p,s,m))
    if len(hits)!=1:
        for p in root.rglob("*.js"):
            if p.name.startswith("av-"):continue
            s=p.read_text()
            for m in re.finditer(r'maxBufferLength\s*:',s):
                near=s[max(0,m.start()-80):m.start()+240]
                if "startPosition" in near or "maxBufferSize" in near:
                    print("HLS candidate",p.name,near[:320])
        raise RuntimeError(f"Expected exactly one pinned recording HLS config, found {len(hits)}")
    p,s,m=hits[0]
    # The pinned bundle's constructor and attachMedia call are near its local
    # recording-specific config. Bind only that instance, not all HLS players.
    tail=s[m.end():m.end()+1200]
    match=re.search(r'(?P<ref>[\w$]+\.current)\s*=\s*new\s+[\w$.]+\([^;]{1,200}?\)[;,]\s*(?P=ref)\.attachMedia\((?P<media>[\w$]+\.current)\)',tail)
    if not match:
        raise RuntimeError("Pinned recording HLS attach anchor not found")
    at=m.end()+match.end()
    hook=f',globalThis.__avBindHistoryHls?.({match.group("ref")},{match.group("media")})'
    # The call is an expression in both a comma sequence and a statement.
    updated=s[:m.start()]+REPLACEMENT+s[m.end():at]+hook+s[at:]
    p.write_text(updated)
    print("ALIEN VISION: recording HLS buffer + instance hook patched",p.name)

if __name__=="__main__":patch(Path("/opt/frigate/web"))
