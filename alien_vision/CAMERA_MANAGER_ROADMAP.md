# ALIEN CAMERA Manager

0.1.25: opt-in diagnostics on configured private ONVIF IP, plain DVRIP capabilities and title readout. Unknown is not unsupported. No configuration writes. Test Camera-Sul first. Compare RTSP/DVRIP separately before changing recording.

Next: encrypted DVRIP, read-back verified OSD edits with rollback, native light/PTZ, manual timed siren, authenticated push-to-talk via go2rtc or native OPTalk, Piper TTS and local sounds, SD playback, capability registry, NEXO authorization and audit. No automatic actions or internet dependency by default. Camera credentials never returned to UI. Sources: OpenIPC/python-dvr, dbuezas/icsee-ptz, hiago-santos/icsee-playback, aleksandarhorvat/icsee-client-app, AlexxIT/go2rtc, LucaCraft89/xm-cam-talk, Xiongmai Camera Bridge. Verify licenses before copying code. 

## Roadmap update

0.1.26 OSD single-channel editing; 0.1.27 LAN candidate discovery; 0.1.28 encrypted DVRIP diagnostic; next ALIEN AUDIO speaker/volume/siren control, ALIEN TALK, ALIEN ARCHIVE and ALIEN VOICE BRIDGE for Home Assistant Assist satellites. Voice bridge specification maintained on alien-vision-audio-bridge; default off, explicit consent and hardware validation.

0.1.29 Scanner Preview added before ALIEN AUDIO: short video test of discovered candidates, with future ONVIF GetProfiles/GetStreamUri and model-based path selection. No password brute force.

0.1.32 ALIEN AUDIO first stage: explicitly mapped HA speakers and volume controls, Piper announcements and read-only siren status. Next native siren, media playback, TALK, ARCHIVE and VOICE BRIDGE after hardware checks.

0.1.33 ALIEN TALK microphone diagnostic; next live listen/push-to-talk, native siren and media playback, archive and Assist satellite bridge.

0.1.34 bounded browser voice message to authenticated plain DVRIP, pending physical compatibility. Next native siren and media, live intercom and Assist integration.


## Consolidated next release (operator requested 2026-11-29)
Do not promote intermediate branches to alien-vision-dev; leave installed 0.1.35 until operator reviews a consolidated candidate. CI success alone does not establish hardware acceptance.
- Menu: point GitHub to ALIEN VISION, label Reiniciar; retain Frigate upstream credit and technical documentation.
- AUDIO: preserve individual mic/speaker sliders and manual HA mapping. Validate physical playback and volume before adding siren/audio library. Siren needs supported timed stop or verified bounded control; never auto-activate.
- TALK: validate existing capture and experimental message playback, then live listen/talk and encrypted protocol compatibility.
- SCANNER PRO: local ARP MAC where visible, then authorized ONVIF discovery/profile lookup, verified preview and optional onboarding. Never guess passwords. Bridged container cannot see all LAN MACs or traffic.
- ARCHIVE: read-only native SD index and bounded playback, camera model tests.
- VOICE BRIDGE: shared VOICE_INTEROP.md contract; real Assist satellite, select HA pipeline, FIVE EARS authorization, then local wake word and NEXO response voice. No fake entities or enabled controls before functional bridge.
- NETWORK WATCH: router/firewall/switch telemetry, outbound destinations and byte counts; no claim of complete visibility from bridged add-on.
- Final acceptance: recording continuity, safe permissions, real camera compatibility, microphone/speaker, rollback, CI + ARM64, and operator-controlled installation.

Implemented in 0.1.36 staging: bounded WS-Discovery multicast with local response filtering, no credentials or advertised URL requests. Multicast visibility on HA network and profile lookup still require validation.

Implemented in 0.1.36 staging: read-only SD index via OPFileQuery, no download/delete/playback yet; camera validation required.

0.1.37: mobile module menu, per-camera toolbar selection, manual quick sounds, Ingress session recovery guidance. Camera-Sul RTP sequence errors require controlled comparison with patrol stopped and native DVRIP restream; no automatic configuration changes.

0.1.38: toolbar hamburger always last; on-demand restoration of bundled sounds; experimental native SD download and read-only storage capacity. MP4 playback, non-destructive repair diagnostics beyond StorageInfo, Voice Bridge and stream stability still pending.

0.1.38 additions: video-only MP4 export of supported native SD files; bounded H.264 preview of one locally indexed NVR segment; local sound preview. Physical playback and SD transfer remain unverified.

0.1.39: history performance diagnostics, adaptive HLS configuration and bounded recovery; verify real high-speed playback and disk/Ingress bottlenecks before claiming resolution. Camera aspect changes remain separate.

0.1.40: latest-only seek-play controller for individual recording timeline; solid camera overlay. Do not claim physical playback regression fixed before operator tests.

0.1.41: fixed live display ratio per camera, user-selected; separate from actual detection geometry. Grid layout and physical validation pending.

0.1.42: default/mobile grid aspect preference and manual A/B sampling. Compare equal observed periods, no automatic patrol changes. RTSP/DVRIP alternative transport testing and hardware validation remain pending.

0.1.43: manual isolated transport probe with existing configured credentials and private camera IP. Frame copy/progress metrics, not direct network loss or decoded FPS. No recording configuration change; long-duration transport and physical validation pending.

0.1.44: prioritize user-managed sound library before SD playback. Existing sounds preserved; explicit restore only; real browser upload/playback validation pending.

0.1.45: address individual recording startup stalls, preserve manual pause, expose errors and manual recovery; confirm on real HEVC playback. SD playback remains pending.

0.1.46: native per-file HLS discontinuity compatibility mode for individual recordings; tested real playlist endpoints, browser playback still requires operator validation. NAS partial backup and camera transport faults are independent follow-ups.

0.1.47: native-history isolation/rollback only. Audio mono optimization is a separate pending branch; do not combine diagnosis with codec conversion.


0.1.49: manual individual recording playback; 0.1.50: prepared PCM audio and speaker state diagnostics. Physical acceptance pending.

0.1.51: ALIEN ARCHIVE browser playback from native SD download, with explicit bounded H.264 preview. No card writes. Next: physical SD validation, then live TALK and genuine Assist Voice Bridge per VOICE_INTEROP.md, plus Network Watch when telemetry is available.

0.1.52: bounded manual native DVRIP A/B and isolated go2rtc backchannel playback; physical comparison required before live TALK or Assist. No wake-word or autonomous actions.

0.1.53: manual 30-second live listen and local HA Whisper transcription; no autonomous capture, no commands. Next: physical mic and speaker acceptance; real satellite, pipeline and FIVE EARS authorization after transport acceptance. Network Watch depends on telemetry.

0.1.54: physical test evidence from operator: go2rtc better, HA cuts, native single/split silent, five-second mic capture works. Route voice messages/announcements/quick sounds via go2rtc, explicit PT-PT voice, manual bounded speaker alarm. Native siren unavailable for Norte/Sul in HA. Assist and wake word still require genuine satellite and hardware acceptance; not claimed complete.

0.1.55: operator-selected Home Assistant Cloud / DuarteNeural (pt-PT) announcements via go2rtc. Preserve this voice preference for future NEXO/Assist work. No global TTS setting changes.

0.1.55 revised: query the actual HA Cloud PT-PT voice list over authenticated internal WebSocket; persist explicit per-camera voice choices independently of audio entity mappings. Duarte is only the default, no silent fallback.

0.1.56: central camera hub, one selector, mini image preview, scoped existing controls and deep links to native camera settings; global libraries remain independent. Native recognition forms remain in Frigate, not recreated. Pending real satellite, wake word, full-duplex talk and hardware validation.

Native settings/live can open inside the camera hub, with full-screen fallback. Their own camera selector remains available; verify the selected camera before saving or moving PTZ.

0.1.57: correct cache-stale navigation delivery; explicit central camera configuration and alternative NVR history player using indexed original MP4 or bounded H.264 blocks. Preserve original Review/previews; actual browser/Ingress and playback acceptance pending.

0.1.58: navigation stabilization, actual pending-change state and consolidated audio/voice panel. Physical validation still required; previously proposed audio transport finalization deferred rather than conflated with UI fix.

0.1.59: system stability before new modules. Non-blocking bounded PTZ info, runtime detection privacy gate, PCM timestamp normalization, go2rtc log redaction and bounded ONVIF shutdown. Check upstream tracking. Real RTSP packet loss and actual NVR restart validation remain pending.
