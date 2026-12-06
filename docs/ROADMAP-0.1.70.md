# ALIEN VISION 0.1.70 — priorities
Agreed 5 December 2026; resume 6 December.

## P0 — unified camera settings
Settings → Cameras → select a camera → all settings for that camera in one place. Make the primary Cameras entry open the unified manager rather than a long native submenu. No Frigate, YAML or SSH knowledge required for normal use.
- Persistent camera selector; General, Video/quality, PTZ, Object detection, Face recognition, Recordings, Audio, Notifications, Integrations, Diagnostics.
- Face activation, Normal/HD quality, advanced thresholds and diagnosis together; clear save/apply/restart-required feedback.
- Hide unsupported PTZ controls for fixed cameras. Preserve existing settings.
- First-run guide. Separate normal and advanced controls; distinguish HA-only and Linux-supported features.
- Verify navigation, unsaved changes, persistence, administrator access and real save behavior on desktop/mobile.

## Subsequent priorities
1. Fix and validate real HD capture. 0.1.69 produced zero recent attempts in the corridor test. Diagnostic code exists; root cause and fix not yet validated. Preserve normal mode and existing library.
2. Update Center: one Update button, meaningful progress, explicit success/failure, optional completion sound, reliable status through application restart. Preserve signature validation and rollback.
3. Functional NEXO IA and NEXO CLASSIFY integration.
4. Verify camera feeds, Coral, MQTT, recordings and CPU load.

## Baseline and handover
Dell standalone 0.1.69 installed successfully via signed browser update; HD reverted to Normal (detection stream). Desired face activation: South, Corridor, Kitchen, Laundry, Office on; North off. Kitchen/Office final saved state not verified.
Branch: alien-vision-linux-parity. UI changes through d3de6973a52dd70e3043c74e327d5fd6c6e8c0a3; diagnostics through f3372ba121fda3d6d320e78e6c141540ded53ab3. Candidate changes not yet deployed.
No unnecessary SSH; no OS reboot without prior warning and explicit approval. Minimize repetitive user testing. Deliver reviewed and tested candidate through signed ALIEN UPDATE CENTER.

**Product rule:** every new feature needs an obvious location, understandable settings, clear save/apply workflow and meaningful operational feedback. Usability is a release criterion, not optional polish.

## 6 December — ICSee hardware management and video recovery
- Both installed ICSee devices already expose a Home Assistant Restart button. Physical reboot is separate from NVR stream recovery. No automatic hardware reboot without opt-in policy and bounded recovery checks.
- Reuse the existing local DVR-IP manager for hardware identification and single confirmed reboot. Restrict to configured private camera targets, authenticated Linux administrators, fresh one-shot probe ticket, matching serial number, single-channel layout and five-minute in-process cooldown. Acknowledgment is not proof of recovered video. Firmware compatibility must be tested before release.
- Candidate camera manager now groups video, object detection, facial recognition, recording, notifications, integrations, hardware and diagnosis. Native activation form and HD controls share the recognition tab; native activation still uses its own save/apply workflow. Browser navigation and save behavior are not yet validated.
- Camera-Sul recovered after application restart; direct software decoding returned 25 frames, while prior NVR metrics were stuck at 100 camera/skipped FPS and 46.2 process FPS. This is not a proven hardware fault. Add bounded capture-process recovery, distinguish fresh frames from stale metrics, and avoid cycling physical cameras for an NVR processing failure.
- Future hardware controls: read actual supported codec/bitrate/FPS/keyframe options, exposure, illumination, PTZ presets, clock, Wi-Fi and diagnostics. Validate against firmware capability and read back changes; do not assume every ICSee model supports every setting. Do not copy entire HA integration or introduce HA as a required dependency.
- Keep main recording stream independent from detection and live preview. Trial H.264 substream only with explicit user approval; do not change camera settings during software development.

## Candidate 0.1.70 scope (6 December)
- One confirmed update button chains prepare and apply only while the same page remains open, using the existing signed host protocol and matching version/source. Cancel before apply. Four real phase indicators; optional completion beep. The initial upgrade from 0.1.69 still uses its existing two-button UI.
- Read single-channel DVR-IP main/sub encoding metadata, not arbitrary firmware commands. No changes to codecs, bitrates or camera settings.
- Fix candidate for a possible watchdog deadlock: the capture reader exclusively owns FFmpeg stdout; watchdog terminates/reaps, joins, then closes the pipe. No competing reader or replacement while the old reader is still active. Timestamp only complete frames. This is a plausible contributor to the Sul failure, not a confirmed root cause.
- Tapo references: official HA TP-Link Smart Home (https://www.home-assistant.io/integrations/tplink/), community https://github.com/JurajNyiri/HomeAssistant-Tapo-Control (pytapo), https://github.com/juju35/ha-tapo. RTSP/ONVIF first where supported; proprietary streams and vendor controls are separate capabilities. Do not promise support for battery/hub or specific Xiaomi/Tuya/Tapo models without tests.
- Outstanding: full ICSee writable controls, independent Tapo/Tuya/Xiaomi drivers, HD recognition root-cause validation, complete single-form activation/HD save, NEXO integration. No physical camera reboot or live config changes performed during development. Full Docker build, isolated HTTPS tests and live validation mandatory before installation.
