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
