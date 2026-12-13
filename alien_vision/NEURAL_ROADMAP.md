# ALIEN VISION — NEURAL EVOLUTION
Candidate 0.1.93-rc.1 | baseline signed Linux 0.1.92 | 2026-12-11

Goal: independent local-first NVR; preserve user investment (camera profiles, PTZ, talk/listen, history, HA/MQTT, gateway, recordings). Never claim perfect recognition. Replace Frigate by verified subsystems, not a big-bang rewrite.

## Releases and gates
- 0.1.92: offline lab, benchmark baseline vs CPU/OpenVINO and candidate RF-DETR/YOLOX; secure authenticated AI Lab UI and local jobs. Add settings with one opt-in selected camera, classes, detection FPS, stop, resource budget. No production switch; initial code only in this candidate.
- 0.1.93: independent one-camera worker using existing local go2rtc restream, latest-frame bounded queue, monotonic/source timestamp handling, per-class tracker, reconnect/backoff, watchdog. Compare detections without triggering automations; no camera credentials in logs. Process isolation and CPU/RAM caps.
- 0.1.94: calibrated speed, direction and unique counts on authorized private fixed-camera zone. Reject PTZ/zoom change, low quality, gaps and invalid timestamps. Verify with independent reference. Local anonymized MQTT with separate namespace, opt-in, no retained identity/media.
- 0.1.95: neural events API, overlay and review, manual correct/false-positive/missed labels and dataset export. Compare 100+ independently labeled vehicle passages including day/night; measure event-level precision/recall, speed MAE, inference percentiles, CPU/RAM, frame loss and NVR recording continuity. Target >=95% vehicle recall, >=98% precision, <=5 km/h speed MAE and 72h stability; not guarantees. Never tune on final holdout set.
- 0.2.x: independent FFmpeg recording (copy main stream), SQLite event/index storage, playback, export and retention with protected recordings, disk quotas, health and HA adapters. Migrate one camera only after parallel regression and rollback tests; do not share live databases or media writes.
- 0.3.x: remove Frigate runtime only after every required feature and all cameras are validated, preserved history is accessible, recovery and upgrade are tested. Keep upstream attribution and license notices for retained code. Maintain the existing user-facing URL and Update Center.

## Roboflow ecosystem — agreed architecture (2026-12-11)
The user approved a modular, local-first approach using Roboflow open-source components rather than rebuilding every computer-vision primitive. These are engineering decisions, not claims that all components already run on the Dell.
 
| Component | Role | Decision |
|---|---|---|
| [Supervision](https://github.com/roboflow/supervision) | Model-agnostic detections, zones, filters, annotations, counting, evaluation | Core library; keep model adapters independent |
| [Trackers](https://github.com/roboflow/trackers) | ByteTrack object association | Core tracker; tune for actual processing FPS and short passages |
| [OpenVINO](https://github.com/openvinotoolkit/openvino) | Local Intel CPU/iGPU inference | First benchmark backend; probe drivers and never silently fall back |
| [RF-DETR](https://github.com/roboflow/rf-detr) | Object detector | Candidate Nano first; compare with local OpenVINO/ONNX execution where supported |
| [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) | Lightweight object detector | Candidate Nano/Tiny; measure recall and cost |
| [Roboflow Inference](https://github.com/roboflow/inference) | Alternative inference runtime, RTSP pipelines, REST API, composable Workflows | Evaluate as isolated optional backend, not an obligatory extra server |
| [roboflow-python](https://github.com/roboflow/roboflow-python) | SDK for hosted projects, datasets, model training and deployment | Optional future explicit integration; NOT a Supervision dependency |
| [Notebooks](https://github.com/roboflow/notebooks) | Examples and reference implementations | Reference, not production dependency |
| [Speed example](https://github.com/roboflow/supervision/blob/develop/examples/speed_estimation/rfdetr_example.py) | Perspective mapping, tracking, speed and annotation | Reference; adapt to source timestamps and validated calibration |
 
### Backend evaluation and privacy
- Provide one normalized detection contract (class mapping, score, bounding box, source timestamp, model/backend ID); choose one active detector per selected camera by default. Share Supervision post-processing and tracking where feasible; avoid double tracking if an Inference workflow already tracks.
- In AI Lab use identical authorized clips, independent ground truth and comparable metrics. Evaluate OpenVINO vs RF-DETR/YOLOX adapters vs optional Roboflow Inference. Keep Coral available for existing Frigate baseline.
- Evaluate Roboflow Inference local CPU deployment, actual Intel acceleration support, RTSP stability, model availability, workflow definitions, per-model and core/optional component licensing, memory, CPU/GPU, latency and isolation on the Dell. Do not assume its entire ecosystem is MIT or that all workflows work offline.
- Model provisioning may require a one-time download. After provisioning, the production candidate must pass an offline test with no outbound requests, API key, account or paid compute requirement for the chosen core engine. If a candidate requires credentials or cloud services, do not make it the default.
- No surveillance images, videos, camera credentials or personal datasets sent to Roboflow or any third party by default. Any future SDK/cloud training integration is separately opt-in, with user authorization and clear privacy/licensing checks. Never commit private footage or local reports to the public repository.
- Preserve go2rtc as shared stream distribution during migration; no duplicate camera connections unless explicitly required and measured. Keep signed Update Center and rollback unchanged.
 
### Current verified status
- [0.1.92 release](https://github.com/DanBar1971/alien-vision/releases/tag/av-linux-v0.1.92) published 2026-12-11 10:53 UTC; signed production workflow [48767216836](https://github.com/DanBar1971/alien-vision/actions/runs/48767216836) passed. Both image builds, isolated HTTPS authenticated synthetic video job and signature passed. Each image had 22 filesystem layers in PR validation.
- 0.1.92 provides manual local camera snapshot / MP4 analysis, three Intel models, OpenVINO, Supervision and ByteTrack. The user confirmed the AI LAB is accessible on the installed Dell and completed all six CPU/GPU snapshot analyses. Real-world accuracy and sustained video performance are not yet validated.
- 0.1.93 development starts from the signed 0.1.92 release merge (5a7e912d22734d09620c762393d0e8c068d09852). Production remains 0.1.92.
 
## Update Center contract
Keep the signed sequential Linux update and existing controller. Read actual .github/workflows/alien-vision-linux-release.yml and scripts/upgrade-alien-vision-0192.sh. For 0.1.93, use OLD=alien-vision-local:0.1.92, NEW=alien-vision-local:0.1.93, SOURCE pinned to the tested source commit (no later differences under alien_vision or tests). Change config.yaml only when a release candidate is prepared. Preserve Compose, volumes, credentials, previous recordings, backup, <=100 filesystem layers, isolated HTTPS smoke, camera recovery and rollback. Publish existing manifest, signature and installer only via protected workflow. No SSH or alternate updater in routine use. Never auto-enable Neural Live after installation or on restart without a separately validated persistent-mode design.
 
## Integrated candidate 0.1.92-dev.2
- Added authenticated standalone AMD64 AI LAB, selected-camera snapshot and 24 MiB local MP4 (first 30 s, up to 300 frames), class selection, CPU/GPU selection, confidence, overlays and JSON reports. Existing go2rtc/Frigate capture is unchanged. This is on-demand, not live replacement.
- Provision pinned Intel FP16 artifacts from official manifests; verify sizes and SHA-384, package original license, isolate dependencies, no cloud calls during inference.
- One local job at a time; authenticated owner isolation, bounded file, CPU/wall time and memory guard, cancellation and temporary file removal. Compare model timing on same input; no claim of measured recall.
- New CI includes real-model synthetic media smoke, browser UI mock, broker validation and full authenticated image smoke to be exercised by release workflow. The actual Dell workload and real footage accuracy remain unvalidated.
- Speed/continuous RTSP and RF-DETR/YOLOX/Inference adapters remain on the roadmap. Scope of first installable release is opt-in laboratory, never an automatic replacement of existing detections.
 
## 0.1.93 — NEURAL LIVE (implementation plan)
 
Objective: independent streaming detector, one selected camera, while retaining Frigate as baseline/recording engine. Continue manual AI LAB from 0.1.92 without regression.
 
### Milestones and acceptance gates
1. Stream inventory: map configured camera name to its configured go2rtc live.streams aliases or same-name stream; server-side allowlist, fixed loopback RTSP endpoint, no client URL or camera credentials. User picks one stream; no automatic camera changes.
2. Stream worker: separate process, one decoder thread, latest-frame mailbox (capacity one, overwrite old frames), target FPS 2–10 (default 5), CPU OpenVINO first, optional GPU only when supported. Use source PTS + monotonic receive time, new track epoch on reconnect/discontinuity, suppress stale results, never derive speed from nominal FPS. Exponential capped reconnect; watchdog kills an unresponsive process; no direct connection to a camera.
3. Tracking: existing three Intel FP16 models; class filters, normalized detections, ByteTrack IDs per class and epoch, configurable confirmation policy evaluated against short vehicle passages. No automatic actions or MQTT event emission. Track counts are not verified vehicle counts.
4. Broker: admin-only start/status/stop; shared exclusive lock with AI LAB; bounded CPU threads and RSS guard, lease/heartbeat, explicit stop and cleanup. No unlimited retries on resource or inference failure. Runtime off at boot, no persistent footage, no raw RTSP URLs in API/logs. Stop on low RAM, heartbeat loss or lease expiry. No external API or credentials.
5. UI: Neural Live inside AI LAB (camera/stream, CPU/GPU, model, FPS, confidence, classes, start/stop, preview, overlays, track IDs, state, actual FPS, inference ms, dropped frames and reconnects). Use a frame matched to detection results; do not overlay stale boxes over an asynchronous stream. Compare against Frigate without changing its configuration.
6. CI: synthetic producer overflow, timestamp jumps, stale frames, class filters, reconnect/backoff, stop, owner isolation, job lock contention, real model on local RTSP fixture, authenticated HTTPS API and browser tests. Build both images, <=100 layers, signed sequential installer. Test isolated with no external network.
7. Dell acceptance: test one authorized fixed camera, 30 min baseline comparison then 72 h stability; measure CPU/RAM, actual FPS, recording continuity, missed detections and false positives with labeled ground truth. If overloaded, lower FPS/choose lighter model or stop. No performance guarantee.
 
### Dell field benchmark — 2026-12-11, 0.1.92
User-reported screenshots from the same outdoor camera snapshot, confidence 45%, vehicle/person enabled, one frame per run. All six analyses completed. No footage, camera identifiers, or images are included in this repository.

| Model | CPU inference ms | GPU inference ms | CPU wall s | GPU wall s |
|---|---:|---:|---:|---:|
| Intel 2001 | 24.33 | 283.87 | 0.41 | 4.16 |
| Intel 2002 | 50.13 | 313.23 | 0.37 | 4.22 |
| Intel Crossroad 0078 | 92.95 | 342.03 | 0.62 | 4.69 |

These are single-frame cold-job measurements, not sustained FPS or precision. All returned no visible detection boxes in the supplied scene; zero temporary tracks is expected for snapshot mode and is not an accuracy metric. GPU runtime works, but first inference was slower. Default to Intel 2001 / CPU / 5 FPS for the initial live test; keep other devices and models selectable. Benchmark repeated frames after warm-up, record first-frame and steady-state p50/p95 separately, actual end-to-end FPS, CPU/RSS and dropped frames. Use the same authorized clip containing vehicles for all models, with independent labels; never choose based on latency alone. Compare CPU/GPU under existing recording load.
 
### UI feedback from installed 0.1.92
- Provide explicit save/restore camera-specific model, device, confidence, FPS and classes; persist preferences only, never automatically start a worker.
- Fix misaligned track-ID checkbox; only enable for video/live results.
- Make the capture/analyze workflow explicit, distinguish refresh status from analysis, and show zero detections explicitly. Improve preview size and comparison table readability.
- Consider a sequential benchmark action across models and devices using identical input, with cancel/resource guard and warm-up separated from measurement. No concurrent inference jobs by default.
- First 0.1.93 candidate workflow [48769558765](https://github.com/DanBar1971/alien-vision/actions/runs/48769558765) passed; live RTSP runtime and integrated service still untested.

### Initial development scope
The first commit adds the streaming primitives and bounded developer worker plus deterministic tests. It does NOT integrate a start/stop service or change the installed app, enable cameras, or publish a release. The worker is an engineering prototype, not a production daemon; API, UI, authenticated ownership, shared job lock, hard watchdog and RTSP fixture tests are remaining release gates.
 
### After 0.1.93
- 0.1.94 SPEED TRACKER: fixed private authorized zone, four-point metric calibration, source timestamp validation, direction and line-crossing counts, independent speed reference. Disable on PTZ/zoom or stale tracks.
- 0.1.95 NEURAL LEARNING: events and review, false positive/missed detection annotation, RF-DETR/YOLOX/optional Roboflow Inference comparison, local dataset export and MQTT Discovery with explicit enablement.
- 0.2.x ALIEN NVR: independent recordings, index/history, playback, retention, storage and HA adapters; migrate one camera after regression.
- 0.3.x INDEPENDENCE: retire Frigate only after verified feature parity and rollback.
 
## Outstanding
Confirm NVR recording continuity, steady-state Dell latency and accuracy with real authorized test clips and baseline; 0.1.93 full broker/UI/live tests and signed release are not complete.

## 0.1.93-dev.2 changes requested by user
- Implemented persistent validated camera preferences in /config/av-neural-profiles.json; save/reset are administrator-only and do not start a worker. Improved checkbox alignment, explicit zero-result message, larger preview and comparison table.
- Implemented sequential CPU/GPU benchmark on the same captured image: initialization, first inference and 12 subsequent samples (median/p95), one process/model at a time; cancellable. Not an accuracy or sustained stream benchmark.
- Added candidate SSD MobileNet V1 COCO ONNX adapter via OpenVINO with pinned size/hash from ONNX Model Zoo, class-aware selection (17 exposed categories including car, motorcycle, bicycle, dog, cat, bird, truck, bus). Existing Intel models retain their 3 native categories. CPU/GPU compatibility and real model tests are required before promotion; no fake classes.
- Live worker keeps one compiled detector in memory for the session; now reports measured rolling FPS, first/steady inference, initialization, process CPU average, peak RSS and dropped frames. Continuous authenticated broker, preview matching and live UI remain to implement; no release or production change yet.

## 0.1.93-dev.3
Live start/stop/status API, configured go2rtc stream allowlist, shared exclusive broker, bounded 1–30 minute sessions, watchdog and matched preview implemented in candidate. Full RTSP fixture, authenticated end-to-end, resource validation and release gates pending. RF-DETR Nano remains a priority comparison candidate, not replaced by SSD; evaluate local verified ONNX export via OpenVINO and preserve Supervision/ByteTrack interface. No claim of RF-DETR runtime yet.

## 0.1.93 release candidate
Candidate CI passed on 2dd523e28604a5acec26b69f43348f74fc05f1fd, including real COCO CPU synthetic inference. Add browser coverage for profile save and live start/stop, and require an authenticated real RTSP test with a generated local test pattern in an isolated Docker container. Stop after 35 s without fresh frames, retain bounded sessions. No real camera access or accuracy claim. RF-DETR remains pending. Release is conditional on full CI and signing.

## 0.1.94 — FIELD RELIABILITY + SPEED TRACKER groundwork (2026-12-11)
0.1.93 signed production release published 11:58:55 UTC, user confirmed installed. Field results: Intel 2001 CPU p50 19.03 ms / GPU 10.43 ms; Intel 2002 48.84 / 16.45; Crossroad 72.54 / 32.84; SSD MobileNet COCO CPU 30.27 ms, GPU failed (cause unknown). Cold GPU initialization ~4 s, steady GPU faster. No accuracy claim.
- Fix Live terminal metrics and persisted private aggregate reports, export benchmark including failures, show Live tracking IDs. Add safe worker failure categories rather than raw stderr. No silent CPU substitution.
- Extend existing MQTT stats path with sanitized GPU and Neural telemetry (no images or identities); add standalone topic <configured prefix>/alien/telemetry. HIVE consumer must be independently validated. Stats interval governs publication; missing GPU values remain null.
- Fix HD-only early return by keeping original economic recognition as fallback when no verified HD crop. Preserve all original recognition thresholds and per-camera enablement; HD diagnostics refresh, real recognition not yet verified.
- Verify camera profile writes by rereading, display saved/manual count, retain existing settings. Need field reproduction of missing capabilities and camera-specific Neural editor next. No private images stored in repo.
- Speed tracker remains next roadmap objective after reliable tracking and calibration; no fabricated speed from FPS, PTZ invalidates calibration. RF-DETR remains pending. Candidate not released.

0.1.94-dev.2 adds dedicated Neural IA camera editor with server readback (shared with Lab), profile capability readback test, report persistence/owner filtering tests, safe MQTT payload test, HD fallback control-flow check, and browser regression coverage. Candidate validation pending. Physical capability declarations and per-browser button visibility are distinct; never silently infer hardware capabilities from button preferences.

0.1.94-dev.3 retains the latest benchmark per camera/model/device including errors (bounded 64 rows), exposes sanitized benchmark summaries to MQTT, adds facial diagnostic export and moves the physical-profile save control above the long capability form. Release smoke now requires retained final Live metrics/report. Keep 0.1.94 as field reliability gate before exposing calibrated speed to normal users; existing offline SpeedWindow and four-point calibration remain experimental. No change to Frigate's original recorder/detector configuration.

0.1.94-dev.4 reduces Live polling payload: summary metadata only, complete report on authorized export; cache immutable report snapshots by file mtime. Browser checks download and final metrics. HD fallback test executes pinned upstream process_frame with a mocked face crop and verifies the native classifier is called, not only syntax. MQTT publication follows configured stats interval. Real Dell GPU compatibility/HD recognition and HIVE consumer remain field acceptance gates.

## 0.1.95 candidate — field telemetry correction
0.1.94 installed field report: Intel 2001 CPU, 5 FPS target, 61.66s, 290 processed, rolling 4.98 FPS, 457 mailbox discards, 0 reconnects, p50 45.75ms, p95 117.46ms, process CPU 84.3% (one core=100%), RSS 504.3MiB. Anonymous candidate vehicle and temporary track observed; no accuracy claim. Received counter incorrectly stayed zero because only waiting-state reports included it. Fix streaming packet and require positive received counter in real RTSP smoke. Clarify MP4 vs Live track toggle. Existing Frigate GPU collection depends on camera hwaccel arguments, so use upstream DRM sampler independently when standalone, enabled, Intel device present, and no existing valid Intel reading; bound retries on failure, preserve raw stats and no extra privileges. Accept Intel(R) GPU names and export decoder/encoder usage when available. HIVE APK 0.2.11 on phonebox/hive-direct consumes new exact telemetry topic. Field broker and GPU counters still require verification. SPEED TRACKER and RF-DETR remain pending; do not promote uncalibrated speed.

0.1.95 candidate: add FACE LAB manual local photo/video diagnostic via existing face engine, bounded 24 MiB, first 15s/6 samples, no enrollment, no events, no identity names or images in export. Instrument native face-processing exits, including no face attribute, missing person crop, too-small face and threshold result. User reports person events but no face attempts, exact cause unverified. HIVE 0.2.11 build passed. Fix missing os import in telemetry unit test. Release pending.

0.1.95 field evidence: Camera-Sul 148 processed over 61.56s (2.40 session FPS), last rolling 4.4 FPS, p50 39.64ms, zero reported reconnects; intervals without fresh frames, stale received counter. Kitchen HEVC hardware decoder failures followed by RTSP timeout and 404 for both streams; LAB H264 missing PPS and timeout. No face error in submitted logs. Add Neural decoder errors, stall count/seconds, last-frame age, stale frames and session FPS to reports/MQTT. These are Neural stream health, not all Frigate FFmpeg logs. Full per-camera FFmpeg counters and hardware fallback remain planned; no automatic codec change. FACE LAB real synthetic media tests and browser export; admin-only HTTP access checks. No private media committed.

Release gate: real synthetic JPEG/PNG/MP4/MPG/TS decoding and Face Lab diagnostic contract inside the exact disposable production container; mock engine only, no face library or claim of real recognition. Local FFmpeg 7.1.5 decoding commands also passed all five formats. Candidate host FFmpeg may be absent, so isolated smoke must run this test rather than silently skip.

## 0.1.96 — GPU observability + SPEED TRACKER groundwork
0.1.95 signed release published 2026-12-11 14:51:44 UTC. User reports GPU metrics still absent. Add explicit GPU status and dedicated MQTT diagnostic, preserve combined telemetry even if storage/health diagnostics fail, add bounded Intel PMU fallback without privilege escalation. Verify actual Dell counter visibility and broker delivery before claiming field resolution. Advance offline speed calibration independently of live tracking; only publish calibrated estimates after validation, never infer from FPS alone.

0.1.96-dev.2: offline SPEED TRACKER LAB in AI LAB, four measured rectangular ground-plane corners on a paused analyzed MP4, stationary-camera confirmation, homography and timestamp-based track windows, gaps/epoch/region exclusions, JSON estimates. No Live speed yet, no MQTT speed alerts, no enforcement claims. Unit geometry and source-gap tests, browser and HTTPS regressions required.

## 0.1.97 candidate — directional counting in SPEED TRACKER LAB
0.1.96 published 2026-12-12 18:50:35 UTC; installed confirmed. MQTT field validation confirmed both GPU and combined topics, initially disabled. User enabled GPU stats; subsequent broker sample at 20:02:49 UTC reported device_not_visible and null utilization, so real GPU counters remain a separate unresolved field gate. Do not silently force hardware access or change camera acceleration. HA Core/Supervisor healthy; device integration warnings are independent of VISION. Add first confirmed crossing per anonymous class/epoch/track at calibrated transverse midpoint, with two observations on each side, hysteresis, gap/absence/epoch reset and directional counts/export. Offline only; no live speed or unique-vehicle accuracy claim. RF-DETR/YOLOX comparison and local review remain next goals. No private camera data committed.

0.1.97-dev.2: calibrated centre line inverse projection and overlay; invalidate old exports when dimensions/confirmation change. GPU discovery now considers render-only sysfs entries and independent inaccessible nodes; publish DRM visibility counts in diagnostic state. A subsequent actual 0.1.96 telemetry sample at 20:06:49 UTC still reported device_not_visible; six cameras near target 5 FPS, Lavandaria 0 FPS/104 stalls last hour. No actual host mapping verified. No changes to camera settings or HA configuration. Tests pending.

0.1.97-dev.3: browser regression for direction counts display/export and invalidation on calibration edits; exact authenticated real-video smoke checks count response contract. Prevent calibration changes during calculation. No release before validation.

## 0.1.98 candidate — MODEL COMPARISON / RF-DETR
User confirms 0.1.97 installed. Research RF-DETR Nano Apache-2.0, pinned ONNX Community FP32 export (immutable revision and SHA256), 384px RGB rescaling per export metadata, 91 sparse COCO IDs including background. Candidate OpenVINO adapter uses exact input/output names, top 300 sigmoid-ranked query/class pairs, normalized boxes and the existing 17-class contract. No PyTorch/cloud inference dependencies. First gate: fetch metadata and model, verify SHA256, run genuine OpenVINO CPU graph on synthetic images and unit tests. Do not expose candidate to production until this passes. Next integrate existing snapshot/MP4/live broker with its memory and timeout limits, benchmark CPU/GPU, and validate on real authorized data. No claim of better real-world accuracy or Dell FPS yet.

0.1.98-dev.2: actual pinned export metadata lists 80 named sparse COCO IDs 1..90, omitting 10 unused IDs and background. Verify that table rather than requiring 91 metadata rows. Graph output dimensionality remains a separate hard check. Candidate CPU inference pending.

0.1.98-dev.3: candidate integration into existing detector dispatch, snapshot/video/live workers, catalog, camera profiles and model label. Docker will provision the exact graph and run an isolated real CPU graph test before building a release. Existing default model, broker resource limits and automatic-start policy unchanged. No production merge or release until real candidate and official checks succeed.

0.1.98-dev.4: first genuine OpenVINO CPU graph test passed (GitHub run 49080928994: initialization 4.47 s, one synthetic inference 86.20 ms on CI runner). Not Dell performance. Add candidate test of the public cats.jpg from the export model card through real snapshot worker, 12 warm benchmark iterations, check named cat detection, no private media. Existing runtime integration remains in validation.

0.1.98 release source: integrated real OpenVINO CPU smoke passed on run 49081020645, 86.02 ms synthetic inference, 5.43s initialization, peak RSS 566.4 MiB on the CI runner. No Dell performance claim. Preserve Intel authenticated video regression, add authenticated RF-DETR MP4 and RF-DETR RTSP/profile/stop validation. Signed sequential release requires all candidate and official checks.
