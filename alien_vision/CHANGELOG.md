## 0.1.128 · STREAM TRIAGE (development candidate)

- Read-only watchdog evidence groups detection, recording and other attempts; records actual observation duration and estimates hourly rate only after a minute of observation.
- Detection Engine exposes grouped evidence and elapsed window, explicitly distinguishing normalized rates from real last-hour counts. Synthetic browser and runtime fixtures; no proven root cause or recovery success.
- No change to retry policy, camera configuration, FFmpeg invocation, detector or recording behavior. Sequential signed installer and rollback tests required.

## 0.1.127 · STREAM EVIDENCE (development candidate)

- Record why the existing native watchdog requests unplanned recovery: dead detection process/reader, FPS overflow, no frame for 20 seconds, stale cache/valid/invalid recording segments, and recording/other process exit.
- Preserve the existing FFmpeg commands, backoff, single-reader recovery, recording and detection decisions. Fixed counters since capture-process start, rate-limited stats, no raw logs, media, URL, credentials or new streams.
- Surface sanitized watchdog attempt evidence via existing camera-health and detection-settings MCP tools and DETECTION ENGINE. Distinguish stale evidence, attempts and verified recovery. No claims of physical cause or automatic repairs.

## 0.1.126 · DETECTION ENGINE — native rejection evidence (development candidate)

- New local administrator DETECTION ENGINE panel in AI settings, with explicit manual read, per-class candidate counts and evidence-based diagnostic guidance. Distinguishes unavailable data, stream trouble, disabled detection, insufficient observations, dominant first rejection and accepted candidates requiring tracking review. No generative model, tuning or automatic writes.

- Instrument native vehicle region candidates before tracking, preserving the original decisions and filter order. Count first rejection by outside frame, not tracked, area, score, aspect ratio or mask; accepted candidates are not confirmed objects or physical passages.
- Fixed-size counters per tracker/configuration epoch, published via existing camera stats at most every five seconds. No frames, identifiers, coordinates, extra inference, new stream or persistent journal. MCP exposes bounded fresh counters and mask/ratio configuration only; stale/unavailable is not zero.
- Build-time fixture compares original and patched native filter decisions and actual detect output on synthetic candidates. Physical recall, backend comparisons, tracking/speed and camera root causes remain unvalidated. No threshold or recording changes.

## 0.1.125 · Face review workflow (development candidate)

- Visible priority workspace; explicit read-only consult, no background API requests.
- Manually defer unchanged uncertain groups for this page session, restore individually or all, and return changed evidence to review on refresh. No identity, approval, training, deletion or persisted review data.
- Inspect samples in pages of four; exclude helper previews from native card navigation. Preserve native library and manual actions.
- Recent explicit NEXO health and synthetic OCR tests now feed aggregate MCP receipts for five minutes. No automatic probes, media, identifiers or credentials exposed; no claim of real event delivery or facial protocol readiness.
- Recording diagnostics now report current native continuous/motion/event retention alongside sampled intervals, without claiming physical continuity or historical policy. Browser remembers only the selected future key duration; no automatic rotation.
- MCP key generation accepts 7, 30, 90 or 365 days; existing keys retain their expiry and read-only scope. UI shows remaining time and expiry, tool count, and tunnel renewal guidance. Keep the 7-day default and explicit confirmation. No changes to camera, detector, stream, recording or automatic image forwarding. Field acceptance pending.

## 0.1.124 · Camera control placement (development candidate)

- Place Caixas and Linha beside existing camera controls in individual live view, with a top-left fallback for grids or missing control rows. Keep sensor OSD clear of the buttons; preserve manual activation and session counting.
- Rehome controls on toolbar replacement and remove them on camera navigation. Cache-bust changed assets; no camera command, detector or recording policy changes.

## 0.1.123 · Live object labels and stream recovery (Linux AMD64 candidate)

- Opt in per camera with **Caixas** in Live, the grid or Monitor Mode. This browser preference only draws current confirmed native detections on playing video. Stationary snapshots do not receive live overlays. No new stream, inference, training, or media export.
- **Linha** in a single camera counts first crossings in either direction during this viewing session. Only use it with a stationary view. Native speed estimates require a fixed, eligible metric view with a single configured four-sided speed zone. See [field checks](LIVE_TRACKS.md).
- Group consistent matches separately in the read-only face review queue. This requires a known profile, two distinct high-scoring samples and a matching finalized native person event. Keep uncertain cases pending and retain manual review, with no automatic training, assignment or deletion.
- Reuse the rejected capture slot under sustained queue pressure. Separate stream health from vehicle configuration and expose freshness and coverage of the existing OCR scan in read-only diagnostics.
- Development only. Real stream alignment, recall, calibrated speed, continuous recording, camera recovery and rollback on hardware still require field acceptance.

## 0.1.122 — STREAM RECOVERY (development candidate, Linux AMD64)

- Pace incomplete FFmpeg frame reads while the child remains active, avoiding a tight error loop. Keep existing complete-frame heartbeat, tracking timestamps and single-reader recovery safeguards.
- Verify the packaged capture function using synthetic failed reads followed by a valid frame during image build.
- Maintenance candidate only: physical Lavandaria root cause, vehicle detection, OCR, face, tracking, speed, zones, CLASSIFY and engine benchmarks remain pending. No changes to live camera configuration or firmware.

## 0.1.121 — Diagnostics maintenance candidate (Linux AMD64)

- Refresh settings navigation and expose read-only MCP links in both menus.
- Expand MCP diagnostics to 13 tools, including stream health, system usage, recognition runtime metrics, tracking configuration and retained recording coverage. Missing, stale or partial data is not evidence of zero events or physical failure.
- Report bounded updater failure phases; new host-controller messages require a compatible host-controller deployment. No verified physical rollback is inferred.
- Maintenance candidate only: physical stream recovery, vehicle detection accuracy, OCR, facial recognition, calibrated speed, tracking and engine comparison still require field validation or further development. No automatic NEXO dispatch or training enabled.
- Sequential 0.1.120-to-0.1.121 installer candidate; no production signing, publication or installation authorized by this build.

## 0.1.120 — DETECTION ENGINE / independent operation (candidate, Linux AMD64)

- Simplified settings, first-run guide and per-camera navigation; local operation does not require NEXO or Home Assistant.
- Dedicated, revocable read-only MCP key, native HTTPS path isolation and explicit opt-in. Direct ChatGPT/OAuth integration is not certified.
- Facial review organisation retains human confirmation; no new automatic identity enrolment or training.
- Read-only retained-event detection diagnostics and local CLASSIFY reference manifest preflight with provenance, duplicate and train/validation isolation checks. No external image retrieval or training; real licences, hashes, accuracy and physical passage counts are not independently validated.
- Sequential 0.1.119 upgrade candidate with isolated HTTPS smoke and rollback verification; publication, live installation and field acceptance remain pending.

## 0.1.98 — RF-DETR MODEL LAB (Linux AMD64)

- Add experimental RF-DETR Nano COCO via OpenVINO using a pinned ONNX Community export. Verified SHA256 and sparse 80-category source metadata; expose the same 17 selected surveillance classes as SSD COCO. No PyTorch dependency, no cloud inference and no automatic detector replacement.
- Include RF-DETR in snapshot, MP4, Neural Live, benchmark and camera profile catalog. Retain one-job isolation, explicit CPU/GPU selection, memory/watchdog protections and existing Frigate/Coral recording/detection.
- Require real CPU model execution in image build, real public model-card snapshot benchmark in candidate CI, authenticated RF-DETR MP4 and local RTSP smoke. Real GPU compatibility, latency and classification accuracy on Dell still require field verification.

## 0.1.97 — DIRECTION TRACKER LAB (Linux AMD64)

- Calibrated centre-line overlay, directional first-crossing counts per temporary class/epoch/track ID, two observations per side, neutral hysteresis and no counting across missing observations or time gaps. Offline analyzed MP4 only. JSON counts and estimates; invalidate stale calibration exports. No certified speed or unique-vehicle count claim.
- Identify Intel DRM card and render nodes independently, use driver symlink basename/uevent, include visible card/render and Intel sysfs counts in GPU MQTT status. Do not alter host device mappings, acceleration or permissions. Dell GPU reading remains to be verified.
- Regression checks for perspective geometry, both directions, jitter, gaps, resets, render-only discovery, browser export and authenticated video response. Existing HA integration, recorder, and signed sequential update preserved.

## 0.1.96 — GPU TELEMETRY & SPEED TRACKER LAB (Linux AMD64)

- Dedicated MQTT alien/gpu status packet and GPU scalar in combined telemetry. Preserve publication if unrelated health diagnostics fail. Native Intel DRM counters plus bounded Intel PMU fallback where supported; unavailable remains null. No extra container privileges or automatic hardware configuration changes.
- Experimental offline SPEED TRACKER LAB: four measured points on a stationary camera's analyzed MP4, ground-plane calibration, timestamped anonymous vehicle track estimates, JSON export. Reject invalid calibration and reset on gaps. No live speed measurement, no enforcement or accuracy claim.
- HIVE Direct 0.2.12 consumer developed separately; real Dell GPU sampling, broker ACL and field calibration require validation. RF-DETR and full camera FFmpeg monitoring remain pending.

## 0.1.95 — FACE LAB & TELEMETRY (Linux AMD64)

- Local bounded JPEG/PNG and MP4/MPG/MPEG/TS diagnostic through existing face engine; aggregate results only, no enrollment or event changes. Live facial processing diagnostic counters in both modes. Actual face recognition on Dell remains unverified.
- Fix Neural received-frame counter; add session FPS, decoder errors, stall duration/count, last-frame age, stale frames. Distinguish MP4 and Live tracking controls.
- Collect available Intel DRM statistics independently of camera acceleration; normalize GPU device names and decode/encode readings. No forced hardware settings or privilege increase. HIVE 0.2.11 consumes the new topic; real GPU metrics depend on device counters.
- Preserve recorder, library, profiles and signed update/rollback. Speed calibration and RF-DETR remain pending. Full FFmpeg log monitoring remains planned.

## 0.1.94 — FIELD RELIABILITY (Linux AMD64)

- Live tracking IDs and persistent, media-free aggregate reports, including final metrics after stop, report export and session history. Diagnostic codes distinguish initialization, inference, media, timeout and memory protection errors; no silent device switch.
- Save latest benchmark results per camera/model/device, including failures. Publish GPU and Neural metrics to the configured MQTT broker, with a new standalone alien/telemetry topic. Existing stats retained unchanged. HIVE consumer and Dell hardware telemetry require field validation.
- Neural IA camera settings shared with AI LAB. Physical capability profiles verified by server readback, clearer stored/manual state and accessible save control. Browser-local control visibility remains separate from physical declarations.
- HD face mode prefers a corroborated high-resolution crop, otherwise uses the original economic path without weakening its thresholds. Add current diagnostic refresh and JSON export. Existing face library and recorder unchanged; real recognition still requires Dell validation.
- Speed tracker calibration and RF-DETR remain on the roadmap; no uncalibrated speed estimates or automatic live activation in this release.

## 0.1.93 — NEURAL LIVE (Linux AMD64)

- Save and restore per-camera AI settings. Improved layout, detection feedback and model benchmark (initialization, first inference, repeated-frame p50/p95).
- Add SSD MobileNet COCO candidate with 17 selectable categories including cars, motorcycles, dogs and cats; retain Intel specialist models. All run locally using OpenVINO and Supervision/ByteTrack.
- Opt-in one-camera Neural Live, configured go2rtc stream only, 1–30 minute sessions, matched preview, measured FPS, inference latency, CPU/RAM, dropped frames and reconnects. Model stays loaded during session. Shared one-job lock, watchdog, stop and resource protections. No automatic startup or replacement of Frigate recordings. Real-world accuracy and sustained Dell load are not certified; RF-DETR and speed calibration remain pending.

## 0.1.92 — NEURAL AWAKENING (Linux AMD64)
 
- New authenticated ALIEN AI LAB: choose a configured camera and capture its current native frame, or select a local MP4 (24 MiB, first 30 seconds). Choose one of three pinned Intel FP16 detection models, CPU or compatible GPU, confidence, FPS and vehicle/person/bike classes. Draw detection boxes and temporary track IDs, compare inference timing and export JSON.
- OpenVINO, Supervision and ByteTrack run in an isolated Python subprocess; verified model artifacts are provisioned during image build, not inference. One bounded job at a time; authenticated owner isolation, cancellation, memory/wall-time guard and disposable media. No cloud requests during analysis. No automatic detector activation, no replacement of the recording engine, no alteration of camera settings.
- Experimental laboratory only: vehicle subclasses, animals, continuous RTSP detection, calibrated speed UI and optional RF-DETR/YOLOX/Roboflow Inference backends remain future milestones. No real-world accuracy or Dell GPU performance is claimed.
- Signed sequential update from 0.1.91 through the existing ALIEN UPDATE CENTER; the usual isolated candidate build, HTTPS smoke, camera recovery and rollback checks remain mandatory.
 
## 0.1.91 — Docker layer budget recovery

- Rebuild the same 0.1.90 application and MQTT retain changes with fewer Docker filesystem layers. The Dell overlay2 driver refused the 129-layer candidate; installed 0.1.89 remains intact. Preserve every original copy, patch, compile and image test in order using read-only BuildKit context batches. Both CI variants and the Dell preparation step reject candidates over 100 layers. Stable recovery update targets 0.1.89 directly; 0.1.90 is withdrawn from the stable channel without replacing its signed assets. No changes to recording data, configuration or MQTT interval.

## 0.1.90 — MQTT retained statistics

- Retain only the existing Frigate `stats` message, so new HIVE DIRECT subscribers immediately receive the last published statistics. Other topics keep their previous retention behavior. Consumer must validate timestamp; retained data is not proof of liveness. Existing MQTT prefix, interval, credentials and camera configuration remain unchanged. Set `mqtt.stats_interval: 15` in the existing configuration if desired; no automatic configuration overwrite.

## 0.1.89 — Native Tuya and Xiaomi camera controls (Linux)

- Tuya: TinyTuya 1.21.2 local authenticated IPC query, encrypted credentials scoped to administrator and configured camera IP, standard typed DP settings with explicit mapping confirmation and expected-value/readback checks. No generic DP writes, no privacy, recording, formatting, motor or reset writes. Speaker volume is read-only until per-model range is validated; sound playback and two-way talk are not newly implemented.
- Xiaomi: vendored MIT Xiaomi Camera Native v0.3.18 protocol subset (revision f0f39e64fdafa6bff36b8717d6781592fd97f3f7, LICENSE/NOTICE preserved), six documented CS2 models. Reuse account token from active go2rtc configuration, internet required for key provisioning; local control-only authenticated connection, no media start. Explicit authorization after manufacturer tracking/patrol disabled, one manual step per click, no retry after uncertain movement. Unsupported models keep HA/ONVIF fallback. No TUTK or automatic tracking in this native driver. Real camera compatibility requires validation.
- New physical/hardware configuration panels, Xiaomi manual controls and original horizontal arrows for authorized compatible cameras. Existing camera streams and recording configuration are unchanged. Existing associated HA controls retained; add standard Tuya IPC aliases.

## 0.1.88 — SMART CAMERA PROFILE

- Linux per-camera manufacturer, model, physical type (auto/fixed/PTZ/other), and independent tri-state capabilities, stored atomically in /config/av_camera_profiles.json. Shared editor in General, Integrations, Physical configuration and Hardware. Observations from existing Tapo credential-bound cache and compatible DVR-IP hardware cache, not network probes; model hints never determine motor support alone. No change to existing recordings, streams, or Tapo authorization.
- Fixed cameras suppress movement, presets, patrol and tracking; audio and light remain independent. Video-only unknown cameras do not advertise unsupported physical commands by default; existing unclassified ONVIF/proprietary control paths retained. Explicit capabilities are declarations, not guaranteed protocol support.
- Live overlay and Tapo physical panels respect profile visibility while retaining native Frigate layout and device-specific control. Tuya/Xiaomi no longer default to ICSee physical settings when identified. Existing HA integration association remains available; native Xiaomi/Tuya control not added in this release.

## 0.1.87 — Original PTZ overlay and saved Tapo credentials

- Horizontal left/up/down/right arrows on live Tapo video, bounded manual click without a confirmation dialog, original ONVIF controls retained.
- Persistent per-camera horizontal and vertical manual PTZ inversion, using the existing PTZ settings store; presets and automatic tracking unchanged.
- Optional remembered credentials (selected by default) encrypted in /config/.av-tapo-vault with a local Fernet key; scoped to administrator, camera and IP. Directory 0700, files 0600. Disconnect deletes saved credentials. Root and full backups remain sensitive. Cached capabilities are labelled and not a live authentication result.
- Versioned interface assets and no-store for ALIEN scripts/styles.

## 0.1.86 — Common camera controls and Tapo C610

- Common live toolbar on standalone cameras with consistent PTZ, light, patrol, audio, tracking and settings icons. Existing ONVIF advanced controls remain available. Native Tapo routes to its own adapter; other cameras retain their existing control paths. Unsupported tracking routes to camera settings rather than sending an unverified command.
- Tapo authentication is reused across panels, scoped to the current authenticated browser cookie and camera IP; credentials are held in bounded server memory for up to eight hours, never stored on disk. Explicit disconnect. Cookie renewal, server restart or expiry can require reauthentication.
- Authenticated C610 exposes a clearly labelled manual experimental PTZ step when the motor capability getter fails. Query actual spotlight status and toggle once only if needed; add person detection and tracking, existing camera quick responses, where reported. Retain controls after commands, re-read only the relevant state. Real C610 command behavior remains to be tested.

## 0.1.85 — ALIEN TAPO NATIVE (experimental)

- Linux administrator-only, local Tapo Direct control on HTTPS 443 via isolated PyTapo 3.4.43. Credentials entered explicitly, never persisted; no HA required. Target resolved from configured stream, not client-supplied IP. Read-only capability probe, manual bounded motor step, existing presets, white-light state, existing native patrol and speaker/microphone volume where supported. No implicit cruise cancellation or retry of physical commands. No siren, firmware, privacy or tracking changes. Native two-way audio and Xiaomi protocol drivers remain pending. Device-specific live tests still required.
- Physical configuration and live toolbar route Tapo Direct to native panel, with HA bridge optional in hardware and PTZ settings.

## 0.1.84 — Independent live controls and camera organisation

- General camera settings can disable or re-enable a camera using the existing Frigate enabled flag, without deleting its configuration. Restart the application to apply. Disabled cameras are labelled in the inventory and excluded from Monitor. This is not a hardware power switch.
- Monitor arrangement mode supports drag-to-swap or keyboard-accessible move buttons within the visible page, persisting order locally across refreshes and groups. Rotation pauses during arrangement. Existing video players are retained during swaps.

- When the upstream ONVIF toolbar does not exist, an authenticated administrator viewing a configured camera gets independent PTZ, light, patrol, audio and settings entry points. Existing per-camera button preferences are respected. PTZ uses the scoped 0.1.83 HA bridge; other panels query existing capabilities and never invent hardware support. Existing ONVIF toolbar is unchanged.
- Browser regression covers no native toolbar, camera changes and explicit scoped PTZ dispatch. New sidebar asset avoids stale browser cache. Native Tapo and Xiaomi protocol drivers remain pending.

## 0.1.83 — Tapo / Xiaomi manual PTZ via Home Assistant (first stage)

- Discover explicit movement buttons published by Tapo Cameras Control or Xiaomi Camera Native on the associated HA device. Show only available directions; revalidate device, integration and entity before a single confirmed button press. HA acceptance does not prove physical movement. No generic button services, no automatic tracking or patrol, no new video connection.
- Identify Tapo and Xiaomi proprietary sources in Camera Manager, and expose the scoped PTZ panel. Direct vendor authentication and standalone native drivers remain future work; existing go2rtc is unchanged.

## 0.1.82 — Read-only Home Assistant entity states in OSD

- Allow sensor and binary_sensor of any device class, switches, lights, fans, climate, covers, valves, locks, media players, numeric and selection helpers and other explicitly allowed state domains in per-camera OSD. Display translated common equipment states and — when unavailable; preserve other state values and units. Do not expose personal location, free-text or camera/image domains.
- No switch service calls, no new control permissions, no changes to physical camera controls. Regression tests cover state transitions, persistent configuration and rejection of switch service calls.

## 0.1.81 — Reorder individual OSD sensors

- Per-sensor up/down controls with numbered rows, immediate preview and explicit save per camera. Boundary controls remain disabled after requests. Existing sensor labels, positions and other cameras are preserved.
- Browser tests cover both directions, save, reload, boundary controls and preview; backend tests verify ordered persistence and camera isolation. Existing Web and derived RTSP renderers already preserve list order.

## 0.1.80 — Actual video recovery and OSD frame diagnostics

- Monitor Mode distinguishes binary transport from presented video frames. Frozen playback and packet silence recover separately; a negotiated connection is not marked live before frame progress. Retry backoff resets only after 30 seconds of continuous frame progress. Native presented-frame callbacks are preferred; playback quality or current-time progress is the fallback.
- OSD probe requires actual decoded H.264 frame counts, not merely stream metadata; distinguish a registered stream with no decoded frames. Clarify existing Advanced Camera Card go2rtc configuration without modifying HA dashboards.
- Add deterministic simulated MSE/WebSocket freeze/recovery test and run existing Monitor browser navigation test in release CI. These tests are not physical camera acceptance.
- No changes to camera settings, original streams, recordings, detection, or signing trust.

## 0.1.79 — OSD positioning and HA integration cleanup

- Per-camera normalized OSD offsets with arrow controls, reset and preview, shared between dashboard, individual view, Monitor and rendered RTSP.
- Move camera-device association into Integrations; physical settings reuse it automatically.
- Explicit loopback OSD stream test, and Advanced Camera Card stream selection instructions. Existing HA dashboard is not modified automatically.
- Bounded exponential reconnection in ALIEN Monitor Mode; manual HA/API and go2rtc registry diagnostics with failure/recovery observations. Advanced Camera Card client recovery remains to be verified separately.

## 0.1.78 — Camera device settings and OSD

- Associate a camera with its existing HA device and expose actual ICSee/Tuya/Tapo settings through the HA integration. Reversible allowlisted number/select/switch controls are writable after confirmation and HA state read-back; other device states are read-only. Native proprietary Tuya/Tapo control remains a separate task.

- Add opt-in derived RTSP stream with sensor text burned into actual H.264 frames. Bounded two-stream initial limit, on-demand transcoding, original detection and recording untouched. Restart application to register the derived stream; use that stream in HA.

- Fix browser OSD positioning relative to the actual video and add dashboard tiles.
- Direct physical ICSee/DVR-IP settings: six groups of bounded reversible fields, explicit single-camera write and read-back. Unsupported fields are not shown.

## 0.1.77 — Shared Home Assistant connection and sensor OSD

- One shared HA connection and configurable per-camera sensor overlay in live and Monitor Mode. No changes to recorded video or camera firmware.
- Restore ICSee-compatible white-light control via explicitly paired HA on Linux; existing Supervisor path remains for HAOS. No inherited Linux light association.
- Restore local ONVIF day/night patrols with explicit per-session arming, HA motion/person/legacy interlocks, preset validation and fail-closed behavior. No inherited automatic movement. Proprietary Tapo PTZ still pending.

## 0.1.76 — Unified Settings

- Restore the ALIEN live camera overlay when opening cameras from Settings, including older top-level live links. Use the existing verified local audio backend for quick sounds on Linux, and explicitly report that the HA-dependent light and patrol drivers are not available on Linux. Preserve button preferences.

- Add Monitor Mode immediately after the live camera icon, opening the existing video wall directly.

- Integrate ALIEN modules into the existing Settings categories, add Integrations and remove the separate onboarding menu.
- Open camera editors in place, remove duplicate navigation and the empty legacy diagnostics view. Keep the existing backend and advanced controls.
- Use ALIEN VISION documentation and improve contrast of active menu categories.

## 0.1.75 — Automatic Update Channel

- Refresh release discovery automatically on opening the Update Center, subject to the existing host cooldown and verified update state.
- Keep explicit administrator installation consent, signature checks, backup and rollback.
- Refresh versioned camera manager assets; preserve camera configuration. No new proprietary PTZ driver in this maintenance release.

## 0.1.74 — Unified Camera Manager (candidate)

- Central Cameras entry with Add camera, list, buttons and aspect preferences for the selected camera, hardware and capabilities.
- Tapo Direct cameras no longer show irrelevant ICSee or ONVIF settings when no ONVIF is configured; explicit local port diagnostic.
- No nested full live view for PTZ. Saved browser preferences preserve existing keys. Proprietary Tapo PTZ driver is not implemented; no fake or unverified physical controls.

## 0.1.73 — Universal Camera Onboarding (Linux candidate)

- Rename TP-Link / Tapo profile, offer explicit camera addition only after successful preview.
- Fresh verification of derived local Tapo credentials; never persist the original account password. Derived credential is sensitive and admin-only.
- Preserve existing YAML, validate native schema, backup then atomic save. Battery mode registers on-demand go2rtc stream; powered NVR mode adds a camera with detection and recording disabled. Separate explicit application restart.
- Real camera enrollment and long-running battery behavior still require validation. HA deployment unchanged.

## 0.1.72 — Camera Lab & Update Repair (candidate)

- Inline Tapo test results, live image, bounded fresh TCP 8800 check, explicit diagnostic stages and copyable credential-free results.
- No continuous recording or automatic camera onboarding. A responding TCP port is not proof of authentication or video support.
- Sequential release discovery fix; existing host updater requires separate trusted maintenance. Signed production release and real Dell/C610 tests pending.

## 0.1.65 — Monitor & Export visibility fix

- Fix global and camera-specific Settings filtering by stable section IDs instead of positional indices. Monitor and migration controls visible in HA embedded global settings.
- Direct monitor link stays inside HA panel, with fullscreen permission and return to global settings. Explicit Exportar configuração and Importar configuração ZIP links; retain camera-scoped PTZ/test sections.
- Optional browser-local Monitor Autostart on the HA entry page; disabled by default, never changes host startup. Dell kiosk OS autostart remains an independent installation step.
- Regression test uses actual settings HTML with the exact embedded=1&view=global query, tests both camera modes, export navigation and browser autostart on/off.

## 0.1.64 — Monitor Direct & Export

- Dedicated live wall uses the authenticated go2rtc MSE websocket, not an embedded copy of the NVR navigation. Bounded buffer, reconnect, groups, 4/6/9 camera pages, muted streams and fullscreen. Unconfigured streams show an explicit status. Real browser/camera tests required.
- Direct visible Exportar configuração and Importar configuração buttons at the top of ALIEN VISION settings; remove upstream product name from migration labels, retain upstream credits.
- Optional Debian kiosk installer for dedicated local display user; requires existing reachable authenticated standalone server. No autostart changes to HA.

## 0.1.63 — Migration & Monitor (HA experimental)

- Admin-only encrypted configuration ZIP export, SHA-256 manifest and read-only import preview; existing YAML importer unchanged.
- Include known native configuration and ALIEN VISION persistent preferences; excludes database, recordings, model assets, audio files, runtime state and Supervisor credentials. Environment-provided secrets and hardware/NAS paths need separate provisioning.
- New Monitor Mode uses native live view, camera groups, optional timed group rotation and fullscreen. Runtime validation on HA ingress and Dell remains necessary.
- Debian offline preparation tool writes a fresh private staging directory only. Standalone installer and browser apply are not part of this release.
- No automatic changes to camera settings, MQTT identity, recording policy, or active config. Continue using existing HA app repository; back up before updating.

## 0.1.62 — Camera Lab (experimental)

- Manual single-IP port diagnostics with explicit confirmation and configured local subnet restriction.
- Temporary RTSP preview, preconfigured go2rtc stream preview, and HA camera snapshot test.
- Profiles and setup hints for Tapo battery, Xiaomi, RTSP/ONVIF, ESP32 and USB/HA.
- No production configuration changes, no continuous battery-camera recording, no automatic onboarding. Xiaomi cloud login and Tapo Direct HACS setup remain external; physical camera validation pending.

## 0.1.61 — FFmpeg GUARD (candidate)

- Independent bounded backoff for detection, recording/auxiliary FFmpeg and audio detector; monotonic deadlines, reset after 120 seconds of stability, offline status during retries and recording grace after crashes. Preserve configured retry interval as the minimum. No recording migration or camera settings change.
- Apply exact-anchor patches to the pinned Frigate 0.18.3 Docker image, not just repository source; fail the build if the runtime differs. Build and physical outage/recovery tests required before promotion.

## 0.1.60 — HA INTEGRATION COMPATIBILITY

- Frigate HA integration v5.16.0 comparison: correct mini-preview request to `height=240`, backport upstream Review API date sorting (events already supported), choose initial history hour in local time and verify selected-date offsets for Lisbon, Kolkata and Kathmandu. Existing exact timestamp index retained.
- HA client-specific fixes remain in the official integration; no bundled custom component, no change to MQTT isolation, no database or recording migration. NVR base remains 0.18.3. Preserve 0.1.59 stability fixes. Version navigation asset and panel URLs to avoid stale cache.

## 0.1.59 — SYSTEM STABILITY

- Fix blocking PTZ API (upstream dev async pattern), bound response/query timeouts and concurrent ONVIF queries, deduplicate per camera, cooldown failed requests; count unsuccessful ONVIF initialization and bound shutdown cleanup.
- Subscribe review worker to runtime object detection state. Detection OFF pauses new automatic video/audio/LPR review items and closes existing review; discard stale queued frames after state changes. Keep explicit manual API events and continuous recording independent, preserve previous items. Does not suppress external HA automations or camera-generated alerts.
- Rebuild monotonically increasing timestamps in FFmpeg PCM audio detection output only; do not modify recordings or camera settings. Redact URL credentials in go2rtc log before storage. Backport admin permission for recording snapshot submission.
- Record upstream comparison; stable base remains 0.18.3. Physical camera RTSP dropouts and actual restart/recording acceptance remain pending.

## 0.1.58 — CLEAN CAMERA NAVIGATION

- Remove unconditional navigation confirmation. Camera hub uses actual pending changes from custom PTZ, lighting, patrol, audio mapping/volume/voice and OCR forms; native Frigate pending markers and open dialogs are respected. Inline warning with explicit discard, not a blocking browser prompt. Read-only navigation and reverted edits do not warn.
- Combine duplicate audio/voice panels into one section, preserve global library, display only one advanced/native content panel at once, use safe new-window fallback instead of navigating the top HA window. Protect hub navigation from shell shortcuts. Version navigation asset and module URLs.
- Preserve manual consent for hardware operations, automatic patrol, microphone and sound; no history/recording engine or backend changes. Native complex editor acceptance in real HA remains pending.

## 0.1.57 — HISTORY ENGINE / CAMERA HUB DELIVERY

- Fix unchanged one-year-cache sidebar asset URL: new av-sidebar-0157.js, explicit camera configuration launcher, camera preselection from live view and separate History entry. Keep global library separate. Versioned embedded URLs and visible hub version. Native forms remain preselected native screens.
- Alternative manual NVR player: compact actual recording index (one hour), timeline with gaps, explicit Play after seek, original indexed MP4 read-only up to 64 MiB or bounded H.264 conversion of up to 15 seconds, optional sequential play, 1–16x requested speed and browser diagnostics. No HLS dependency, no original file modifications, no automatic codec conversion. Native review/motion preview retained. Hardware acceptance and continuous high-speed playback still pending.

## 0.1.56 — THE REORGANIZATION / CAMERA HUB

- One camera selector and bounded 1 FPS still preview, pause/resume, responsive layout. Camera-scoped PTZ inversion, light mapping, patrol, audio, voice, SD and diagnostics; global sound library separate. Native Frigate settings open on demand inside a separate embedded pane, preselecting the camera for recognition, zones, recording and ONVIF; full-screen link available. Native live/PTZ controls can open in the pane too. Native UI has its own camera selector.
- Per-camera partial light updates preserve other cameras; scoped external OCR authorization preserves global server and enable state. No new automatic actions or camera settings migration.
- Assist satellite/wake word remain pending; actual PTZ movement continues on native live view. Existing global libraries and native UI preserved.

## 0.1.55 — DUARTE CLOUD VOICE

- HA Cloud TTS, pt-PT, live HA voice catalog with a separately persisted voice for each camera; DuarteNeural is the initial default only. Reject unavailable saved voices instead of falling back. Preserve isolated go2rtc playback; no automatic voice/provider fallback. Internet needed only for cloud synthesis; no change to global HA settings, local sound library, microphone or Whisper.

## 0.1.54 — AUDIO CONSOLIDATED

- Operator physical tests: go2rtc better, HA cuts, single/split native silent, mic sample works. Default go2rtc for library, quick sounds and recorded browser messages. Direct engines remain diagnostic; no automatic retry.
- Manual Piper announcements request explicit pt_PT Tugão voice and use local TTS result via isolated go2rtc; do not change global Piper settings or fall back to Brazilian. Voice availability still needs verification.
- Manual three-second synthetic speaker alarm, distinct from native siren; no automatic triggering or unsupported siren mapping. Mobile control width and library descriptions improved.
- Includes 0.1.53 live listen and local Whisper transcription. Genuine Assist satellite and wake word remain blocked pending physical validation and separate integration work. No fake entities.

## 0.1.53 — ALIEN TALK / LOCAL HA HEARING

- Manual bounded 30-second camera microphone streaming via configured loopback restream and Web Audio. Explicit start/stop, no persistent recording, bounded server process and browser queue.
- Manual five-second camera-to-HA transcription via local Whisper STT entity only, capability check and no cloud fallback, no conversation or commands. Not an Assist satellite.
- Remove inactive Assist/Wake Word checkboxes in favor of accurate status. Direct speaker A/B and SD features preserved; physical and Ingress streaming verification pending.

## 0.1.52 — NATIVE TALK ENGINE

- Manual A/B playback engines: existing HA/ICSee, direct plain DVRIP single socket, split control/audio session, isolated go2rtc backchannel. Same prepared PCM source; direct trials limited to 30 seconds; explicit stop, no auto retry.
- Direct sender preconverts G.711, uses TCP_NODELAY, 320-byte frames, independent discard of microphone traffic, monotonic pacing without catch-up bursts, explicit Stop and diagnostics. Split profile follows documented wire observations, not verified on this hardware.
- go2rtc process isolated from production streams; loopback API and temporary config, best-effort byte observations, no proof of acoustic playback. No camera settings or recording changes.

## 0.1.51 — ALIEN ARCHIVE / SD PLAYBACK

- Play a selected native SD recording in the browser, paused by default; native video codec in MP4 and manual speed controls. Existing native/MP4 downloads remain available.
- Optional H.264 preview of the first 30 seconds (640 px maximum, 8 fps, no audio), only after an explicit request; full source download still bounded at 64 MiB. No writes to the SD card, no automatic retries, no new network ports.
- Camera selection clears stale recording tickets and playback. Synthetic FFmpeg/Chromium tests; physical DVRIP camera transfer remains to be verified.

## 0.1.50 — AUDIO STABILITY

- Prepare whole local sound as 8 kHz mono PCM WAV with voice-band filtering, gentle normalization and peak limiter before requesting HA playback. Cache keyed by source revision and profile, preserve originals; do not silently fall back to unprepared audio on errors.
- Show prepared duration, cache status and approximate HA speaker state timing; this does not verify physical playback or packet delivery. Do not retry automatically.
- Integrates audio-library analysis and batch preparation from 0.1.48. Keeps manual history from 0.1.49. ICSee DVRIP transport unchanged.

## 0.1.49 (development)

- Manual individual History playback: open paused, timeline seeks pause and require explicit Play, including position zero. Keep native HLS and speed controls, visible when paused.
- Disable automatic controller Play and recording autoplay only in Review; preserve motion previews, live streams and recordings. Next recording interval also opens paused. Previous selected speed remains available; no forced speed reset.
- Separate branch based on 0.1.47; audio mono optimization remains separately validated in 0.1.48. Real browser and hardware playback validation required.

## 0.1.47 (development)

- Isolate recurring recording playback regression: restore original Frigate HLS buffer, seek controller, playlist selection and playback behavior. Remove custom history runtime from the image. Preserve live aspect patches and all other modules.
- Version native JavaScript asset graph to prevent browser reuse of previously modified bundles. Build verifies original player anchors and absence of custom history hooks.
- No changes to recordings, motion previews, camera settings or audio library. Physical playback validation required.

## 0.1.46 (development)

- Individual recording HLS: optional native discontinuity-aware VOD route, automatic preference for Norte/Sul, normal mode remains selectable. Browser-local choice and explicit reload. No transcoding or recording changes.
- Health telemetry reports image build version instead of stale 0.1.24.
- Physical Chrome HEVC playback validation remains pending. Discontinuities may increase requests; normal route remains available.

## 0.1.45 (development)

- Recording startup/seek recovery: restore native temporary mute fallback, surface HLS/media errors, bounded watchdog for play-intent stalls including seeking, explicit Recover video action.
- Preserve user pause; no recording, configuration or motion-preview changes. Real HEVC browser validation still needed.

## 0.1.44 (development)

- User-controlled sound library: upload, rename, replace, delete, preview, enable/disable globally. Existing local sounds preserved.
- No automatic restoration on startup; explicit restoration remains available. Disabled sounds are excluded from camera playback and quick menus.
- Audio validation via bounded ffprobe, admin-only endpoint, explicit mutations, no automatic sound playback.

## 0.1.43 (development)

- Manual isolated RTSP/DVRIP comparison for a configured camera and matching profile. Embedded go2rtc uses loopback-only RTSP, temporary private config, other listeners disabled; FFmpeg stream copy, no video files.
- One extra connection at a time, bounded sample, progress statistics and cleanup. No automatic stream switch. Hardware compatibility and impact of extra sessions must be tested.

## 0.1.42 (development)

- Apply explicit per-camera display aspect preference to default/mobile live grid layout categories; custom groups unchanged.
- Manual A/B camera stability comparison from existing visible health polling, up to 30 minutes per sample. No new stream connections or automatic changes.
- Report sample FPS, low/zero FPS samples and rolling-hour counter peaks; reject stale/duplicate samples and invalidate on detected restart. No claim of actual stream repair.

## 0.1.41 (development)

- Optional per-camera live display aspect preference, including 8:9 for vertically stacked dual-lens video.
- Browser-local preference, automatic mode by default, explicit apply/reload; no configuration or recording changes.
- Individual live view only; dashboard grid and native detection dimensions remain unchanged.

## 0.1.40 (development)

- Recording timeline: cancel previous seek-play waits, bounded fallback on all browsers, cancel on pause and HLS destruction.
- Opaque contrasting camera overlay buttons; keep menu last and preserve patrol/light status colors.
- Leave motion previews, camera config and recordings unchanged.
- Real browser validation pending.

## 0.1.39 (development)

- Recording-only HLS buffer profiles and bounded stall recovery; native live player untouched.
- Browser-local history diagnostics: buffer, speed, dropped frames, stalls and recovery attempts.
- Avoid custom sidebar reconciliation for high-frequency history timeline mutations.
- Preserve all recording settings, files and camera configuration. Physical browser/Ingress performance remains to be tested.

## 0.1.38 (development)

- Always place camera control selection menu last, with hamburger icon.
- Restore bundled sound library on demand; never overwrite existing files.
- Experimental bounded native DVRIP SD download, with server-side expiring references, and read-only StorageInfo maintenance.
- Experimental MP4 export of supported native DVRIP video frames, original H.264/H.265 codec, no audio or transcoding. Original native file remains available.
- Local sound preview in browser and manual H.264 compatibility preview of one indexed NVR segment; no changes to recording settings.
- No formatting, deletion, or hardware compatibility claims.

## 0.1.37 (development)

- Mobile module launcher for all custom modules; preserve native navigation.
- Per-browser, per-camera PTZ toolbar visibility; hide zoom by default; quick sound selector uses explicitly mapped HA speaker and local library.
- Check Ingress session while visible and on resume; report 401 and reopen authenticated HA shell. No bypass or automatic command retries.
- Initial sound library: CC0 dogs barking/howling and door knock plus original synthetic doorbell. Verified at image build, copied locally on startup without overwriting existing files.
- Stream instability remains under diagnosis; no automatic changes to camera or recording config.

## 0.1.36 (consolidated development; not published)

- Correct native menu GitHub link and restart label.
- Scanner displays existing local ARP MAC entries when available; bounded ONVIF WS-Discovery with advertised metadata and local-only endpoint validation.
- Manual local sound library through HA media source; bounded native-duration siren test and stop; unsupported devices remain disabled.
- ALIEN ARCHIVE SD: read-only native DVRIP index, one channel, bounded time interval and up to 64 entries; playback pending.
- Consolidated release acceptance roadmap; no intermediate promotion.

## 0.1.35 (development)

- Audio-first camera panel with microphone and speaker volume sliders, automatic HA state query and one-click explicit association of detected compatible entities.
- Advanced entity mapping collapsed; actual Assist controls explicitly pending, not simulated as active.
- Browser tests verify initial slider values and explicit volume command.

## 0.1.34 (development)

- Experimental manual five-second browser voice message, local preview and explicit send to a mapped camera with authenticated plain DVRIP Talk capability.
- No background microphone, no persistent audio files, no automatic send or retries. HTTPS/browser microphone permission required; encrypted transport and live duplex pending.

## 0.1.33 (development)

- ALIEN TALK first stage: manual five-second microphone sample via configured loopback go2rtc restream, playback in browser, no persistent audio files or background capture.
- Existing manual local Piper speaker announcements retained; live push-to-talk not yet implemented.

## 0.1.32 (development)

- Dedicated ALIEN AUDIO module: explicit HA camera audio mappings, manual volume controls, local Piper announcements and stop when supported.
- Siren status only; no automatic sound, microphone capture or Assist activation.
- Hardware testing pending.

## 0.1.31 (development)

- Start configured-camera preview directly when selecting Ver vídeo; poll native latest.jpg at up to 2 FPS for 20 seconds, retain final image, report HTTP/image errors.
- Hide broken image placeholder and add Chromium test of decoded image delivery.
- Discovered candidates still require a documented RTSP path and authorized credentials if required.

## 0.1.30 (development)

- Dedicated ALIEN SCANNER PRO sidebar module, responsive device list and video preview.
- Show configured camera inventory before scanning; retain existing NVR controls.
- Restrict camera-management and scanner routes to Supervisor ingress; version sidebar asset to avoid stale cache.
- Network traffic inventory and ONVIF discovery remain roadmap items.

## 0.1.29 (development)

- Temporary scanner video preview: known cameras through Frigate; newly discovered RTSP candidates via bounded FFmpeg preview with explicitly supplied path/credentials.
- No automatic authentication attempts, camera registration, audio or recording. Hardware and ingress streaming validation pending.

## 0.1.28 (development)

- Experimental negotiated encrypted DVRIP compatibility after successful authentication.
- Sanitized protocol phase, reply version, return code and error classification; no credentials or packets in diagnostics.
- No recording changes. Real camera compatibility remains unverified.

## 0.1.27 (development)

- Manual bounded LAN camera port discovery on configured private /24 networks.
- Known vs unassociated candidates; no automatic onboarding or login.

## 0.1.26 (development)

- Explicit single-channel OSD title editing; fresh comparison, read-back confirmation, previous name and no automatic retry.
- Refine partial diagnostic status.

## 0.1.25 (development; not released)

- Manual read-only DVRIP diagnostic in Camera Manager.
- No stream or camera configuration changes.
- Plain DVRIP only; encrypted login and write operations pending.

# 0.1.24 — Performance & Stability
- Processa quatro consultas de histórico/VOD fora do ciclo assíncrono da API, com limite de duas simultâneas e ligações SQLite por thread. Mantém consultas, permissões e respostas originais. Não elimina nem altera a base de dados.
- Desempenho: amostras de CPU/RAM durante uma hora, média e máximo, latência/ocupação I/O dos discos observáveis no kernel, tempos de execução do histórico, avisos por câmara.
- Consulta OSD por ONVIF, manual, limitada e só de leitura. Não altera nomes nem reinicia câmaras. Suporte real depende do equipamento.
- Sem alterações automáticas ao RTSP, áudio, rondas PTZ, agentes, retenção ou NAS.
- Testes unitários e teste de concorrência FastAPI/SQLite na imagem ARM64. Ganhos reais e compatibilidade OSD a validar no equipamento.

# 0.1.23 — Menus nativos sobre os módulos
- Corrige a prioridade visual dos módulos integrados (z-index 9), abaixo da barra lateral (10) e dos menus/diálogos nativos (50). A página anterior permanece oculta e inerte.
- Abrir o menu de Definições ou Conta não fecha o módulo; Escape fecha primeiro o menu ou diálogo. Selecionar navegação nativa restaura a página.
- Testes Chromium de cliques e sobreposição em Desempenho, NEXO IA, Definições ALIEN VISION, Matrículas e NEXO CLASSIFY. URLs de recursos versionadas para evitar a cache anterior.
- Sem alterações ao processamento, PTZ, gravação, reconhecimento, NAS ou permissões.

# 0.1.22 — Botão de ronda PTZ
- Botão por câmara na barra PTZ, junto da luz, com autorização persistente independente dos perfis solares. Verde ativo, neutro desligado, amarelo regresso pendente ou pausa. Desligar solicita posição 1; aguarda fim de movimento/pessoa/ronda legada, sem desativar deteção. Pausa manual e desativação dos perfis também solicitam posição 1. Comando enviado não confirma posição física.

# 0.1.21 — Rondas PTZ de dia e de noite
- Perfis independentes por Camera-Sul/Norte, presets lidos do ONVIF, ida e volta à posição 1, tempo por posição, duração mínima de ronda e pausa configuráveis. Perfil solar via HA. Inicialmente desligados. Pausa manual temporária, aguarda movimento e ronda legada da Sul. Não altera autotracking. Teste físico de cada preset necessário.
- Preserva iluminação PTZ, matrículas, NEXO CLASSIFY e configuração existente.

# 0.1.20 — NEXO CLASSIFY
- Menu Classificação abre o laboratório NEXO de objetos, com acesso à classificação nativa/Estados. Reutiliza registo e chave local existentes. Importação em lote, exemplos múltiplos, treino e teste manual no Acer. Exige autorização de objetos no NEXO v0.5.17; não encaminha automaticamente eventos nesta versão.

# 0.1.19 — Luz branca no PTZ
- Associação explícita por câmara de entidade Home Assistant `select.*_white_light`, com verificação dos modos suportados. Botão na barra PTZ alterna entre `intelligent` e `keep_open`, sem ativar alarme sonoro ou seguimento. Não altera configuração de iluminação ao guardar; comando manual e restrito a ingress/admin.
- Mantém as funções e o tema da v0.1.18. NEXO CLASSIFY é um laboratório separado no NEXO v0.5.15.

# 0.1.18 — Interface unificada
- Paleta partilhada com o tema ativo do NVR (escuro/claro e cor selecionada). Painéis neutros e largura disponível, sem botões Voltar nos módulos principais.
- Ícones de navegação com dimensões e seleção nativas; limpa destaque anterior, oculta e torna inerte a página anterior enquanto o módulo está aberto, preserva barra de estado.
- Corrige sobreposição de elementos da biblioteca de rostos. Mantém navegação e motores existentes.

# 0.1.17 — Biblioteca de Matrículas
- Menu independente com histórico OCR candidato, filtros, registo/edição/remoção de veículos conhecidos e ligação à pesquisa do evento. Histórico existente de 24 h/200 eventos; biblioteca local separada, sem imagens.
- Inclui PTZ e splash da 0.1.16 não publicada; corrige duplicação do menu Definições na navegação.

# 0.1.16 — PTZ e arranque
- Inversão independente de PAN e TILT por câmara, aplicada aos comandos manuais do dispatcher sem reiniciar. Presets, STOP, zoom, movimento relativo e autotracking inalterados.
- Novo menu Definições ALIEN VISION na barra e nas definições nativas, com importação YAML explícita.
- Splash centrado no arranque; formulário de importação oculto até modo manual. Se o NVR não responder ou não tiver câmaras, oferece opções sem importar automaticamente.

# 0.1.15 — Encaminhamento automático de matrículas
- Seleção explícita de câmaras e servidor OCR, modo B por defeito, modo A alternativo, local sem envio. Processa eventos de carro concluídos com snapshot limpo e coordenadas válidas. Nunca envia a imagem completa da câmara. Um pedido de cada vez, tentativa limitada e registo privado de candidatos por evento (24 h, máximo 200; sem imagens).
- Sem escrita automática das matrículas na base de dados do Frigate, sem encaminhamento facial, sem alterações de configuração nativa. Ativação manual necessária. Teste real no HA ainda necessário.

# 0.1.14 — NEXO IA: opções A/B/local
- Preferência persistente B por defeito, A híbrido ou local. Teste automático com fotografia completa: B no NEXO v0.5.14, A com detetor YOLOv9 local e OCR remoto. Modelo fixado por Git blob, sem transferência cloud de imagens. Local mantém reconhecimento original.
- Deteção e recorte automáticos em testes manuais, com pré-visualização e latência. Sem despacho de eventos de câmaras, fallback automático ou alterações às configurações do Frigate.

# 0.1.13 — Teste OCR manual
- Carregar uma fotografia, selecionar a matrícula, pré-visualizar e enviar só o recorte JPEG ao NEXO já registado. Resultado candidato e latência. Sem arquivo nem envio automático.
- Corrige a imagem sintética AB1234 com fonte normal, testada com Tesseract.
- Mantém Ingress administrativo e limite de 720 KiB para JSON base64 (512 KiB de imagem).

# 0.1.12 — Correção Ingress e NEXO IA
- Carrega o script versionado através de /assets/, caminho explicitamente reescrito pelo Nginx Frigate em Ingress. Restaura logótipo, Desempenho e NEXO IA.
- Mantém a configuração de chave API, teste de ligação e OCR sintético da 0.1.11. Restringe também a rota de teste ao Ingress administrativo.
- Corrige a abertura de NEXO IA nas definições quando a barra NVR está ausente; mantém os menus existentes.
- Sem envio de imagens de câmaras para agentes; reconhecimento facial externo ainda não implementado.
- Requer build ARM64 e teste da transformação de URLs do Ingress antes de publicação.

# 0.1.11 — NEXO IA: ligação autenticada
- Chave API por servidor, persistência privada, teste de saúde e teste OCR sintético. Sem transferência automática de imagens nem alteração ao reconhecimento local. HTTP exige rede isolada.

# 0.1.10 — Correção de compilação
- Corrige a configuração Nginx dos idiomas, aceitando o bloco original sem diretiva expires e a variante com expires.
- Mantém a correção de navegação da 0.1.9 e utiliza um novo endereço para o JavaScript.
- Validação de compilação ARM64 obrigatória no ramo de correção antes da publicação.
- Sem alterações às câmaras, NAS ou reconhecimento facial.

# 0.1.9 — Navigation cache fix
- Load the custom navigation script from a new versioned root URL with the upstream no-store policy, not from the one-year assets cache.
- Disable long-lived caching for non-hashed locale JSON. Previously cached files may require a one-time hard refresh.
- Use native buttons for embedded NEXO modules; keep the NVR sidebar visible and prevent accidental full-page navigation.
- No changes to camera settings, NAS archive, face recognition or agent dispatch.

# 0.1.8 — NEXO IA & unified desktop shell
- Translate all 609 missing field labels in global and per-camera forms, complete face/LPR forms and selected advanced controls. Total 1,133 reviewed or inserted PT-PT entries across seven namespaces; unrelated field descriptions and other namespaces remain incomplete.
- Embed Desempenho and NEXO IA in the existing desktop NVR shell, retaining native navigation. Replace the exact Frigate+ settings menu action with NEXO IA when matched; retain upstream compatibility APIs.
- Persistent authenticated private-LAN IPv4 agent registry, up to 8 endpoints, configurable face/plate roles. Registration only: no external calls, credential storage, image dispatch or inference.
- NAS archive remains manual-first and MP4-only; no biometric export or retention deletion.
- Staging: browser embedding and real agent protocol validation pending.

# 0.1.7 — Português de Portugal
- Revise 302 PT-PT UI strings and add 144 missing translations in five source locale namespaces; apply all 446 entries to the pinned runtime bundle.
- Shorter menu labels; restart dialog names ALIEN VISION, explains the recording interruption and retains existing action.
- Improve facial recognition, plate reading, face library and Frigate+ descriptions; keep Frigate+ identified as an external service.
- Validate JSON keys, interpolation placeholders and inline HTML tags. New keys are inserted only if the English fallback matches placeholders and markup. Optional absent keys reported; required restart/menu keys fail build if missing.
- Preserve all camera settings, Coral, NAS scheduling and NEXO MQTT health from 0.1.6. No new AI features enabled.

# 0.1.6 — NEXO Health bridge
- Optional bounded read-only MQTT telemetry on <prefix>/nexo/health at the existing stats interval; no new ports or credentials, no media or NAS paths.
- Enabled by default for the existing configured broker; opt out via nexo_health_enabled. No changes to camera, archive or retention behavior.
- ARM64 runtime validation required.

# 0.1.5 — NAS & Identity
- Original Alien Vision iris mark and NEXO Performance entry inside the desktop sidebar; removes floating shortcut.
- NAS Manager: dedicated HA media mount ALIENVISIONBACKUP, pointing to existing BACKUP share without changing HA backup configuration.
- Persistent daily schedule, default 03:00 Europe/Lisbon. Arms after verified manual copy to designated mount; rechecks identity before scheduled copy. Bounded archive job, no overwrite or removal.
- 7-day retention preference recorded; deletion intentionally not enabled pending real NAS validation. No database or config archive yet.
- Internal Supervisor read-only NEXO health endpoint; write routes retain Ingress restriction.
- Browser, actual NAS and runtime validation required.

# 0.1.4 — NEXO Performance (staging)
- Read-only Performance Manager: camera FPS, interruptions, FFmpeg CPU, Coral latency, global CPU/RAM, storage and SQLite file size.
- Admin-only, HA Ingress-only JSON contract `nexo.alien_vision.health.v1`.
- Experimental NAS archive: explicit dry run or bounded manual copy of stable MP4 recordings to mounted SMB/NFS media. Verify SHA-256 for new copies, never overwrite or delete originals, no local fallback on mount loss. NAS must support hard-link publication. Existing equal-size files are skipped, not reverified.
- No automatic archive, database backup, retention or codec changes. Existing stream tuning preserved.
- Staging only; container build, NAS real mount and HA runtime tests required.

# 0.1.3 — Frigate compatibility mode
- Optional `frigate_compatibility` app configuration restores MQTT client ID and prefix `frigate` at startup and import.
- Keep separate database and recordings; default remains isolated.
- Optional host port 5000 remains disabled by default; prefer internal Supervisor hostname.
- Existing HA integration can be reconfigured instead of deleted. Runtime validation pending.

# 0.1.2 — Alien Vision identity
- Original cyan eye logo in the NVR and import screen; browser and launcher icons and document titles updated.
- Retain Frigate+ service name and upstream license notices.
- No changes to the video engine, detectors, YAML, database or retention.
- Container build and browser verification pending.

# 0.1.1 — Automatic NVR entry
- Open the native NVR automatically when the running API reports configured cameras.
- Keep first-run import and explicit manual reimport (?import=1).
- Retry while the API starts; do not redirect while a file is selected or being imported.
- No database or retention changes.
- ARM64 0.1.0 installation, YAML import, six camera processes and Coral discovery confirmed on test hardware; 0.1.1 runtime test pending.

# 0.1.0 — The Eyes of NEXO (experimental)
- Home Assistant app descriptor and reproducible upstream-image-based Dockerfile.
- Native Frigate interface and admin-only local YAML import page.
- Separate database, media directory, MQTT prefix and client identity.
- Atomic config saves and private timestamped backups.
- No default exposed host ports.
- Runtime build and Raspberry Pi/Coral validation pending.
