# ALIEN CAMERA Manager

0.1.25: opt-in diagnostics on configured private ONVIF IP, plain DVRIP capabilities and title readout. Unknown is not unsupported. No configuration writes. Test Camera-Sul first. Compare RTSP/DVRIP separately before changing recording.

Next: encrypted DVRIP, read-back verified OSD edits with rollback, native light/PTZ, manual timed siren, authenticated push-to-talk via go2rtc or native OPTalk, Piper TTS and local sounds, SD playback, capability registry, NEXO authorization and audit. No automatic actions or internet dependency by default. Camera credentials never returned to UI. Sources: OpenIPC/python-dvr, dbuezas/icsee-ptz, hiago-santos/icsee-playback, aleksandarhorvat/icsee-client-app, AlexxIT/go2rtc, LucaCraft89/xm-cam-talk, Xiongmai Camera Bridge. Verify licenses before copying code. 

## Roadmap update

0.1.26 OSD single-channel editing; 0.1.27 LAN candidate discovery; 0.1.28 encrypted DVRIP diagnostic; next ALIEN AUDIO speaker/volume/siren control, ALIEN TALK, ALIEN ARCHIVE and ALIEN VOICE BRIDGE for Home Assistant Assist satellites. Voice bridge specification maintained on alien-vision-audio-bridge; default off, explicit consent and hardware validation.

0.1.29 Scanner Preview added before ALIEN AUDIO: short video test of discovered candidates, with future ONVIF GetProfiles/GetStreamUri and model-based path selection. No password brute force.

0.1.32 ALIEN AUDIO first stage: explicitly mapped HA speakers and volume controls, Piper announcements and read-only siren status. Next native siren, media playback, TALK, ARCHIVE and VOICE BRIDGE after hardware checks.

0.1.33 ALIEN TALK microphone diagnostic; next live listen/push-to-talk, native siren and media playback, archive and Assist satellite bridge.

0.1.34 bounded browser voice message to authenticated plain DVRIP, pending physical compatibility. Next native siren and media, live intercom and Assist integration.
