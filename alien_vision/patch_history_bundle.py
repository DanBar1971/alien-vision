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
    names={p.name:p.stem+"-av0149.js" for p in files}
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


# Manual playback applies exclusively to the single-camera recording VOD
# in the Review route. Motion preview players and all live players are unchanged.
MANUAL_ROUTE=r'(/(?:^|\/)review\/?$/.test(location.pathname))'

def exactly(pattern, source, label):
    hits=list(re.finditer(pattern,source))
    if len(hits)!=1:
        raise RuntimeError(f"Manual history: expected one {label}, found {len(hits)}")
    return hits[0]

def replace_match(source, match, replacement):
    return source[:match.start()]+replacement+source[match.end():]

def patch_manual_history(root):
    native=[p for p in (root/"assets").rglob("*.js") if not p.name.startswith("av-")]
    # Validate all anchors before writing anything. This must fail closed if
    # a different upstream Frigate build changes its compiled implementation.
    sources={p:p.read_text() for p in native}
    def unique_file(pattern,label):
        hits=[p for p,s in sources.items() if re.search(pattern,s)]
        if len(hits)!=1:
            raise RuntimeError(f"Manual history: expected one {label} bundle, found {len(hits)}")
        return hits[0]

    # The controller is the one native DynamicVideoController, not the
    # preview controller. Explicit Play in VideoControls calls video.play()
    # directly, not this automatic controller method.
    controller=unique_file(r'seekToTimestamp\([^)]{1,100}\)\s*\{(?=[\s\S]{0,500}this\.timeRange)',"recording controller")
    s=sources[controller]
    seek=exactly(r'seekToTimestamp\((?P<time>[\w$]+)\s*,\s*(?P<play>[\w$]+)\s*=\s*(?:!1|false)\)\s*\{(?=[\s\S]{0,500}this\.timeRange)',s,"seek entry")
    guard=f'if({MANUAL_ROUTE}){{this.playerController.autoplay=false;this.playerController.pause();{seek.group("play")}=false;}}'
    s=s[:seek.end()]+guard+s[seek.end():]
    # The original skips a seek to position zero. Respect the user's
    # requested beginning of the interval when in manual mode.
    start=seek.end()+len(guard)
    end=s.index("waitAndPlay(){",start) if "waitAndPlay(){" in s[start:] else s.index("waitAndPlay() {",start)
    body=s[start:end]
    zero=exactly(r'(?P<pos>[\w$]+)\s*(?:!==|!=)\s*0(?=\s*(?:\)|&&|\?))',body,"zero-position seek")
    body=replace_match(body,zero,f'({MANUAL_ROUTE}||{zero.group("pos")}!=0)')
    s=s[:start]+body+s[end:]
    play=exactly(r'play\(\)\s*\{\s*this\.playerController\.play\(\)\s*;?\s*\}',s,"automatic play method")
    s=replace_match(s,play,f'play(){{if(!{MANUAL_ROUTE})this.playerController.play()}}')
    sources[controller]=s

    # Native DynamicVideoPlayer sets autoplay again on recordings changes.
    # Disable that assignment on review and keep its controls reachable
    # while paused (the preview loading timer otherwise hides the player).
    dynamic=unique_file(r'\.current\.autoplay\s*=\s*![\w$]+',"recording dynamic player")
    s=sources[dynamic]
    auto=exactly(r'(?P<ref>[\w$]+\.current)\.autoplay\s*=\s*!(?P<scrub>[\w$]+)',s,"recording autoplay assignment")
    s=replace_match(s,auto,f'{auto.group("ref")}.autoplay=!{MANUAL_ROUTE}&&!{auto.group("scrub")}')
    # Identify both native isLoading timers by the common state setter.
    timer_pattern=r'setTimeout\(\s*(?:[\w$]+\(\s*)?\(\)\s*=>\s*(?P<setter>[\w$]+)\((?:!0|true)\)(?:\s*,\s*["\'][^"\']*["\']\))?\s*,\s*(?:1e3|1000)\s*\)'
    timers=list(re.finditer(timer_pattern,s))
    groups={}
    for hit in timers:
        groups.setdefault(hit.group("setter"),[]).append(hit)
    paired=[v for v in groups.values() if len(v)==2 and abs(v[1].start()-v[0].start())<18000 and abs(v[0].start()-auto.start())<18000]
    if len(paired)!=1:
        raise RuntimeError(f"Manual history: expected one pair of loading timers, found {len(paired)}")
    for hit in reversed(paired[0]):
        replacement=re.sub(r'(?<=\()(?:!0|true)(?=\))',f'!{MANUAL_ROUTE}',hit.group(),count=1)
        s=replace_match(s,hit,replacement)
    sources[dynamic]=s

    # Only the HLS player with the recording-specific buffer configuration.
    # Preserve the native buffer settings, HLS creation and user Play.
    hls=unique_file(ANCHOR,"native HLS player")
    s=sources[hls]
    config=exactly(ANCHOR,s,"native HLS configuration")
    source=re.match(r'\s*(?P<src>[\w$]+)\.startPosition',s[config.end():])
    if not source:
        raise RuntimeError("Manual history: currentSource binding not found")
    src=source.group("src")
    manual=f'({MANUAL_ROUTE}&&/\\/vod\\/[^/?#]+\\/start\\//.test({src}.playlist))'
    attr=exactly(r'preload:\s*["\']auto["\']\s*,\s*autoPlay:\s*(?:!0|true)',s,"HLS video autoplay prop")
    s=replace_match(s,attr,f'preload:"auto",autoPlay:!{manual}')
    # Native controls start in the playing state even if autoplay is off.
    # Locate the state pair immediately preceding the persisted mute state.
    state=exactly(r'\[(?P<playing>[\w$]+),(?P<set>[\w$]+)\]\s*=\s*[\w$.]+\(\s*(?:!0|true)\s*\)(?=\s*[,;]\s*(?:const\s+|let\s+)?\[[^\]]+\]\s*=\s*[\w$.]+\(\s*["\']hlsPlayerMuted["\'])',s,"HLS initial playing state")
    replacement=re.sub(r'\(\s*(?:!0|true)\s*\)
    root=Path("/opt/frigate/web")
    # Leave pinned Frigate recording playback and seek controller untouched.
    patch_live_aspect(root)
    patch_grid_aspect(root)
    verify_native_history(root)
    patch_manual_history(root)
    version_native_assets(root)
,f'(!{manual})',state.group())
    s=replace_match(s,state,replacement)
    playing=state.group("playing")
    # Keep Play and speed visible while the manual history is paused.
    controls=exactly(r'isPlaying:\s*'+re.escape(playing)+r'\s*,\s*show:\s*(?P<visible>[\w$]+)\s*&&\s*\((?P<hover>[\w$]+)\s*\|\|\s*(?P<opened>[\w$]+)\)',s,"HLS control visibility")
    replacement=f'isPlaying:{playing},show:{controls.group("visible")}&&({controls.group("hover")}||{controls.group("opened")}||({manual}&&!{playing}))'
    s=replace_match(s,controls,replacement)
    sources[hls]=s

    for p in {controller,dynamic,hls}:
        p.write_text(sources[p])
    print("ALIEN VISION: manual individual recording playback; original HLS buffer preserved")

if __name__=="__main__":
    root=Path("/opt/frigate/web")
    # Leave pinned Frigate recording playback and seek controller untouched.
    patch_live_aspect(root)
    patch_grid_aspect(root)
    verify_native_history(root)
    version_native_assets(root)
