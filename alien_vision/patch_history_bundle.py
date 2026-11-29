"""Patch only the pinned recording HLS configuration, not the live player."""
from pathlib import Path
import re

ANCHOR=re.compile(r'maxBufferLength\s*:\s*10\s*,\s*maxBufferSize\s*:\s*(?:2[eE]\+?7|20000000|20\s*\*\s*(?:1000|1e3)\s*\*\s*(?:1000|1e3)|20e6|2e4\s*\*\s*1e3|20\s*\*\s*1e6)\s*,\s*startPosition\s*:')
REPLACEMENT='maxBufferLength:30,maxBufferSize:60000000,maxMaxBufferLength:60,backBufferLength:20,startFragPrefetch:true,startPosition:'

def patch_seek_controller(root):
    # The class method names survive minification. Replace the whole old
    # promise implementation only when the expected neighboring methods exist.
    pattern=re.compile(r'waitAndPlay\(\)\s*\{\s*return new Promise\([\s\S]{1,2500}?\}\s*(?=seekToTimelineItem\()')
    candidates=[]
    for p in root.rglob("*.js"):
        if p.name.startswith("av-"):continue
        s=p.read_text()
        for m in pattern.finditer(s):
            if "ManagedMediaSource" in m.group() and "seeked" in m.group():
                candidates.append((p,s,m))
    if len(candidates)!=1:
        raise RuntimeError(f"Expected one recording seek controller, found {len(candidates)}")
    p,s,m=candidates[0]
    # The TypeScript controller retains playerController as an ordinary
    # property (not a JS private field). Verify this before replacing.
    if "this.playerController" not in m.group():
        raise RuntimeError("Unknown recording controller property")
    s=s[:m.start()]+'waitAndPlay(){return globalThis.__avWaitAndPlay(this.playerController)}'+s[m.end():]
    # Invalidate outstanding waits at the next seek, even if it is paused
    # or crosses a recording-hour boundary.
    seek=re.compile(r'(seekToTimestamp\([^)]{1,100}\)\s*\{)(?=[\s\S]{0,500}this\.timeRange)')
    matches=list(seek.finditer(s))
    if len(matches)!=1:
        raise RuntimeError(f"Expected one recording seek entry, found {len(matches)}")
    m=matches[0]
    s=s[:m.end()]+'globalThis.__avCancelSeekPlay(this.playerController);'+s[m.end():]
    p.write_text(s)
    print("ALIEN VISION: latest-only recording seek controller patched",p.name)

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

def patch_live_aspect(root):
    # The pinned live view computes the ratio from fullResolution, then
    # falls back to camera.detect. Match the complete expression, never
    # rewrite the detect dimensions themselves.
    pattern=re.compile(r'(?P<res>[\w$]+)\.width\s*&&\s*(?P=res)\.height\s*\?\s*(?P=res)\.width\s*/\s*(?P=res)\.height\s*:\s*(?P<cam>[\w$]+)\.detect\.width\s*/\s*(?P=cam)\.detect\.height')
    hits=[]
    for p in root.rglob("*.js"):
        if p.name.startswith("av-"):continue
        s=p.read_text()
        if "player-container" not in s:continue
        for m in pattern.finditer(s):hits.append((p,s,m))
    if len(hits)!=1:
        raise RuntimeError(f"Expected exactly one pinned live camera aspect expression, found {len(hits)}")
    p,s,m=hits[0]
    expr=m.group()
    replacement=f'(globalThis.__avLiveAspect?.({m.group("cam")}.name,({expr}))??({expr}))'
    p.write_text(s[:m.start()]+replacement+s[m.end():])
    print("ALIEN VISION: live display aspect preference patched",p.name)

def patch_grid_aspect(root):
    # Default/mobile camera grid only. Identify the ratio by the adjacent
    # wide/tall layout branches. Leave birdseye and custom group layouts alone.
    pattern=re.compile(r'(?P<cam>[\w$]+)\.detect\.width\s*/\s*(?P=cam)\.detect\.height(?=[\s\S]{0,350}col-span-2[\s\S]{0,80}aspect-wide[\s\S]{0,150}row-span-2 h-full[\s\S]{0,80}aspect-tall[\s\S]{0,100}aspect-video[\s\S]{0,100}(?P=cam)\.live\.streams)')
    hits=[]
    for p in root.rglob("*.js"):
        if p.name.startswith("av-"):continue
        s=p.read_text()
        for m in pattern.finditer(s):hits.append((p,s,m))
    if len(hits)!=1:
        for p in root.rglob("*.js"):
            if p.name.startswith("av-"):continue
            for m in re.finditer(r'[\w$]+\.detect\.width\s*/\s*[\w$]+\.detect\.height',p.read_text()):
                source=p.read_text()
                near=source[m.start():m.end()+300]
                if "aspect-wide" in near:print("Grid candidate",p.name,near)
        raise RuntimeError(f"Expected exactly one default live grid aspect expression, found {len(hits)}")
    p,s,m=hits[0]
    expr=m.group()
    replacement=f'(globalThis.__avLiveAspect?.({m.group("cam")}.name,({expr}))??({expr}))'
    p.write_text(s[:m.start()]+replacement+s[m.end():])
    print("ALIEN VISION: default live grid aspect preference patched",p.name)


def verify_native_history(root):
    # Fail the build if the original recording configuration or controller
    # disappeared, or if any of our prior playback hooks remain in native JS.
    native=[p for p in (root/"assets").rglob("*.js") if not p.name.startswith("av-")]
    buffers=controllers=0
    for p in native:
        s=p.read_text()
        buffers+=len(list(ANCHOR.finditer(s)))
        if "waitAndPlay()" in s and "seekToTimelineItem(" in s and "ManagedMediaSource" in s:
            controllers+=1
        if any(x in s for x in ("__avBindHistoryHls","__avWaitAndPlay","__avCancelSeekPlay","__avHistorySource")):
            raise RuntimeError("Unexpected custom recording playback hook in "+p.name)
    if buffers!=1 or controllers!=1:
        raise RuntimeError(f"Native recording verification failed: buffers={buffers}, controllers={controllers}")
    print("ALIEN VISION: original Frigate HLS and seek controller verified")

def version_native_assets(root):
    # The upstream hashed filenames do not change when our build patches
    # their contents. Give the entire native JS graph a new namespace
    # so cached imports from 0.1.39–0.1.46 cannot be reused.
    files=[p for p in (root/"assets").rglob("*.js") if not p.name.startswith("av-")]
    names={p.name:p.stem+"-av0147.js" for p in files}
    if not files or len(names)!=len(files):
        raise RuntimeError("Missing or duplicate native asset basename")
    pattern=re.compile(r'(?<![A-Za-z0-9_.-])(?:'+"|".join(re.escape(n) for n in sorted(names,key=len,reverse=True))+r')(?![A-Za-z0-9_.-])')
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix not in (".js",".html",".json",".webmanifest",".css",".mjs"):continue
        if p.name.startswith("av-"):continue
        s=p.read_text()
        updated=pattern.sub(lambda m:names[m.group()],s)
        if updated!=s:p.write_text(updated)
    for p in files:
        p.rename(p.with_name(names[p.name]))
    print("ALIEN VISION: versioned",len(files),"native JS assets")

if __name__=="__main__":
    root=Path("/opt/frigate/web")
    # Leave pinned Frigate recording playback and seek controller untouched.
    patch_live_aspect(root)
    patch_grid_aspect(root)
    verify_native_history(root)
    version_native_assets(root)
