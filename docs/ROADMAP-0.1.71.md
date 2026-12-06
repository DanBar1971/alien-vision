# ALIEN VISION 0.1.71 — restore parity, local first

Date: 2026-12-06. Installed reference: Linux release av-linux-v0.1.70.
HA baseline: branch alien-vision-dev, config version 0.1.65.
This is development, not a released or installed version.

## Evidence from the installed 0.1.70
The user's screenshots show Camera Manager with six cameras and successful DVR-IP
authentication, hardware identity and both encoding profiles for Camera-Sul.
The native settings are rendered inside another settings frame; the left native
menu looks disabled and Interface remains highlighted. Audio shows only event
and transcription settings. Reboot is exposed only after a temporary probe.
No physical reboot or audio playback was performed during this review.

## Source parity audit
Compare alien_vision/import_endpoint.py, restrict_import.py, av-entrypoint.sh,
av_migration.py, alien-vision-audio.html and the respective modules in both branches.
The standalone nginx allowlist intentionally blocked many of the older HA routes.
Do not globally remove the allowlist or bypass role/CSRF checks.

| Feature | HA baseline / code | Linux 0.1.70 | Required parity |
| --- | --- | --- | --- |
| Sound library | av_audio.py, audio/library, audio/preview | blocked | local file inventory, upload, preview, rename, delete, optimize, enabled flag |
| Audio transmission | av_native_talk.py, av_talk.py, av_ptt.py | blocked; even direct motor requires HA speaker mapping | local verified device driver, manual play/stop, then intercom, listen, mic/volume |
| Voice announcements / alarm | native announce/alarm and HA voice catalogue | blocked, cloud voice dependency | local Piper voice or explicit local server; no default cloud; verify safe manual operation |
| White light, patrol | av_lights.py, av_patrol.py | HA-dependent / blocked | per-camera hardware-backed light modes, presets, patrol, no duplicate HA automation |
| Local object detector | native Frigate / Coral | available with nested forms | per-camera enabled, model-supported labels, filters, motion, masks/zones |
| Facial recognition | native plus av_face_hd.py | available; HD root cause unverified | single direct form, preserve economic mode, prove HD attempts with actual stream |
| License plates | native LPR, av_plates.py, av_dispatch.py | native available but global engine was disabled in migrated config; custom library blocked | safe explicit global setup + camera selection; local OCR, names, history, no default external transfer |
| NEXO IA and CLASSIFY | av_agent_registry.py, av_objects.py, av_dispatch.py | custom APIs blocked | configure local NEXO registry, verify endpoints, per-camera explicit dispatch policy and status |
| SD/history | av_sd_index.py, av_sd_transfer.py, av_history_preview.py | custom routes blocked | local capability-specific SD access and recording history; verify retention |
| NAS/archive | av_performance.py archive paths | restricted | explicitly supported local mounts, no automatic destructive retention changes |
| Migration | av_migration.py | config-only; runtime library and media not included | inventory / copy existing sounds, preferences, plates, models and other missing user data without overwrite |
| Updates | signed host controller | 0.1.70 browser chains prepare and apply | server-side one confirmed update request, survives closing browser, progress, history, rollback; never reboot OS |

## Candidate changes committed in this development session
- Persistent authenticated DVR-IP identity/capabilities/encoding cache in
  /config/av_camera_hardware.json, bound to configured camera name and LAN host.
  No passwords or temporary reboot tickets stored. First visit probes if unknown;
  later visits display dated cached information. Restart requests perform a fresh
  probe and compare serial, then use the existing one-shot authorization.
- Contrast and selected-camera highlight for enabled navigation.
- Direct forms for basic object detection, tracked labels, face activation /
  min_area / HD source and filters, and native LPR fields. Existing native
  configuration API and validation are retained; advanced filters, zones, profiles
  and global model activation are explicitly separate while parity is completed.
  Multi-operation save reports partial success; no automatic app or OS reboot.
- Restore bounded local audio library/preview and manual direct ICSee playback/stop
  using the existing native motor, only with actual admin authentication, selected
  configured private camera and freshly checked identity/talk capability. No HA
  speaker mapping in standalone. 30-second limit. Hardware sound still needs
  validation. Cloud speech, arbitrary commands and unsupported routes remain denied.
- Reuse the existing 0.1.70 security and update architecture; no live changes yet.

## Offline-first camera integration
1. Prefer native RTSP/ONVIF, DVR-IP or documented local device APIs. Separate
   transport of video from hardware control. Label local vs cloud bootstrap vs
   cloud-required per device; do not silently fall back to Internet.
2. Xiaomi: go2rtc v1.9.14 Xiaomi source transfers video on LAN but requires
   Internet for encryption keys each connection, so it fails the user's strict
   offline requirement. Check exact model for native RTSP/ONVIF or another
   documented local interface. Model-specific alternative firmware (Dafang Hacks,
   yi-hack, OpenMiko) is research only, not automatic installation.
3. Tuya: existing RTSP/ONVIF cameras continue locally. TinyTuya/tuya-local
   device datapoints may provide control with appropriate device keys, but the
   local Tuya datapoint protocol itself is not a video protocol. Proprietary
   P2P/cloud bridges are optional only, not claimed offline.
4. Tapo: native RTSP/ONVIF with camera-local account is preferred when supported.
   Investigate pytapo and go2rtc local proprietary backchannel by exact model,
   not universal support, especially battery and hub cameras.
5. Pre-cache models and voice files where licenses allow. Only download with
   explicit setup; core NVR must keep working without Internet.

Sources:
- https://github.com/AlexxIT/go2rtc/blob/v1.9.14/internal/xiaomi/README.md
- https://github.com/make-all/tuya-local/discussions/5549
- https://github.com/jasonacox/tinytuya
- https://github.com/JurajNyiri/HomeAssistant-Tapo-Control
- https://www.tp-link.com/us/support/faq/2680/
- https://github.com/EliasKotlyar/Xiaomi-Dafang-Hacks
- https://github.com/alienatedsec/yi-hack-v5
- https://docs.frigate.video/configuration/objects/
- https://docs.frigate.video/configuration/custom_classification/object_classification/

## Acceptance gates before a new release
- Build exact image; run offline tests, isolated HTTPS admin/viewer/CSRF checks.
- Browser: clear active contrast, camera selection retained; primary object,
  face, LPR and audio forms do not open nested native settings; ensure saving
  changes only selected camera, preserve masks, filters and other camera settings.
- Verify global face/LPR model readiness; never silently enable all cameras.
- Verify labelmap. COCO default is not evidence for package detection; package
  must be provided by a compatible local detection model or independently validated
  local classifier. Do not promise inference quality from toggles alone.
- Verify cached hardware across application restart and browser reopen. Changed
  IP/serial, expired authorization and unauthenticated requests must fail closed.
- Inventory old /av_media/ALIEN_AUDIO and target before migration; copy original
  audio files without overwriting existing names, then compare checksums. No
  automatic deletion or repopulation. Test manual sound on one approved camera.
- Real detection, audio, LPR, NEXO and camera control with WAN disconnected
  (only an explicitly approved controlled test); include reconnection and NVR
  cold start. Keep HA and existing six camera recordings safe.
- Full regression table against HA baseline, documented not supported vs pending.
- No new release marked stable until its advertised features pass. Publish via
  existing signed updater. No extra routine SSH commands and no OS restart.

## Additional candidate scope (local Tapo + NEXO parity)
- Add temporary direct Tapo preview in Camera Lab using the installed go2rtc
  tapo source and TCP 8800. An explicit local IP and a successful recent port
  test are required. Separate SD/HD, temporary private config, bounded preview,
  no persistent streams or camera credentials, no cloud API request, no
  recording by default. Camera battery life and real C610 compatibility remain
  to be verified. Test the local camera while Internet is unavailable only
  with the owner's explicit approval.
- References: https://github.com/William-De71/gladys-tapo (reports C610 end-to-end),
  https://github.com/AlexxIT/go2rtc/blob/master/internal/tapo/README.md
  (tapo protocol and authentication; exact installed binary must be tested).
- Restore explicit authenticated LAN NEXO server configuration, manual object
  training/testing, known plate library and opt-in vehicle OCR dispatch.
  Do not auto-authorize any migrated dispatch setting. The local hybrid model
  must already be installed in standalone mode; no implicit runtime download.
- Keep existing signed two-stage host controller; 0.1.70 one-button browser
  orchestration can install this candidate. Closing the page during preparation
  cancels the browser's automatic apply request; prepared image remains available.
  Full server-side orchestration, hardware control parity, long/continuous
  battery-camera streaming, Xiaomi/Tuya proprietary drivers, facial HD reliability,
  physical audio playback, and real package detector remain unverified or pending.
