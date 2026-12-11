# ALIEN VISION — NEURAL EVOLUTION
Candidate 0.1.92-rc.1 | baseline signed Linux 0.1.91 | 2026-12-11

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
- Candidate source commit baa1d449d5b7fe9bcb12fa9bf514a25c8ee8f7a6: [GitHub Actions run 48760332060](https://github.com/DanBar1971/alien-vision/actions/runs/48760332060) completed successfully.
- Candidate workflow covers unit tests, Python compilation, dependency installation/check and synthetic OpenVINO CPU + ByteTrack API smoke; this is not inference accuracy, a Dell benchmark, or full NVR regression.
- Remaining for 0.1.92: actual model provisioning/inference with verified hashes and labels, offline authorized clip benchmark and annotated results, authenticated AI Lab page/job API, model/device and camera selector, cancellation and bounded resources, integration and regression tests, signed sequential installer and production release. The released version remains 0.1.91 until all relevant gates pass.
 
## Update Center contract
Read from actual .github/workflows/alien-vision-linux-release.yml and scripts/upgrade-alien-vision-0191.sh. The production branch remains untouched. Next signed release must use a version-specific installer with OLD=alien-vision-local:0.1.91, NEW=alien-vision-local:0.1.92, SOURCE pinned to the tested source commit (no later differences under alien_vision or tests). The release-candidate config.yaml is now 0.1.92; release remains conditional on all automated gates and signed publication. The Dell installer prepare stage runs real local-model checks in the isolated candidate before apply, and post-install benchmark uses authorized real footage. The experimental Lab is never automatically activated. Ensure exact version checks and preserve Compose/volumes/credentials, backup cold config, build candidate with layer count <=100, run isolated HTTPS smoke and full regression; fail closed and rollback. Add neural unit/dependency and UI tests into production checks before signing. Publish the exact three existing assets: alien-vision-linux-manifest.json, alien-vision-linux-manifest.sig, alien-vision-linux-upgrade.sh. Sign via existing protected environment; never copy or expose signing key. Do not mark this candidate as stable; no manual ZIP or SSH for routine installation. No automatic live detector activation; user chooses camera after install.

## Integrated candidate 0.1.92-dev.2
- Added authenticated standalone AMD64 AI LAB, selected-camera snapshot and 24 MiB local MP4 (first 30 s, up to 300 frames), class selection, CPU/GPU selection, confidence, overlays and JSON reports. Existing go2rtc/Frigate capture is unchanged. This is on-demand, not live replacement.
- Provision pinned Intel FP16 artifacts from official manifests; verify sizes and SHA-384, package original license, isolate dependencies, no cloud calls during inference.
- One local job at a time; authenticated owner isolation, bounded file, CPU/wall time and memory guard, cancellation and temporary file removal. Compare model timing on same input; no claim of measured recall.
- New CI includes real-model synthetic media smoke, browser UI mock, broker validation and full authenticated image smoke to be exercised by release workflow. The actual Dell workload and real footage accuracy remain unvalidated.
- Speed/continuous RTSP and RF-DETR/YOLOX/Inference adapters remain on the roadmap. Scope of first installable release is opt-in laboratory, never an automatic replacement of existing detections.
 
## Outstanding
Actual Dell installed version and health, GPU support, model weights and licenses, dependency resolution, recorded authorized test clips, existing Frigate config/detection baseline, end-to-end live benchmarks. The candidate contains integrated code; the installed stable version remains unchanged until signed publication.
