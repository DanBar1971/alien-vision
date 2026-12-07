# ALIEN VISION — one product, two deployment targets

Baseline: HA branch alien-vision-0165-monitor-visibility and Linux v0.1.76. Both use the shared ALIEN overlay and the Frigate engine, go2rtc and FFmpeg. HAOS Supervisor and Linux signed update service remain deployment adapters, not separate products. Do not copy secrets or enable automatic hardware commands during migration.

| Area | HAOS baseline | Linux baseline | Unification |
|---|---|---|---|
| Camera manager, Tapo, streams, Monitor Mode | shared foundation | newer settings and Tapo Direct | same UI and tests |
| White light | Supervisor select | blocked | 0.1.77 restores via explicit LAN HA association; local DVR-IP driver still pending |
| Patrol | HA sun, motion/person, preset service, legacy guard | blocked | 0.1.77 local ONVIF patrol, shared profile schema and sweep order, explicit session arming and fresh HA conflict guard |
| Sensor overlay | OSD probe only | OSD probe restricted | 0.1.77 display overlay, per camera, HA read-only sensors; recorded OSD pending |
| Plates / OCR | native LPR, library, external dispatch | same endpoints allowed | test real vehicle events, OCR server and library round trip; no automatic enable |
| Classification | native and NEXO CLASSIFY | same endpoints allowed | verify real dataset/training/inference and persistence |
| Face recognition | native plus HD extension | HD supported | test both deployment targets and camera resolution |
| Audio | HA announcements, voice, listen, talk, SD | local audio library/native playback only | inventory and port missing functions with per-model capability checks |
| History / NAS / SD | custom history/archive/SD | restricted endpoints | restore individually after local path and device validation |
| System updates | HA Supervisor | signed Update Center | one source revision; different installation mechanisms |

0.1.77 is the first functional convergence milestone, not proof of complete parity. Confirm actual camera/sensor compatibility on the installed hardware. Sensor OSD is browser-only; no rewriting stream, camera firmware or recordings. HA token stays server-side; HTTP is explicit trusted-LAN fallback, HTTPS requires valid certificate for the selected IP.

## Release validation

The same source tree builds the Supervisor add-on and Linux NVR image. CI checks the shared camera/sensor UI, existing plate library, NEXO object proxy and HA patrol/light regressions, local patrol interlocks and no automatic arming, then builds both AMD64 variants. ARM64 and actual HAOS installation remain device-validation tasks. An existing HA repository subscription on an older branch is not automatically redirected or replaced by Linux updates. Do not remove the old add-on or change its repo until backups and a compatible migration have been verified.

Sensor OSD values are not burned into recordings or written into the camera's own OSD registers. Native DVR-IP lighting and proprietary Tapo PTZ still require device-specific implementation. The light control uses a deliberately associated compatible HA select entity; if the HA link is changed, a new association is required. Local patrol sends ONVIF commands to this NVR's camera, not to an old HA camera service, but depends on fresh HA interlocks for safe movement.
