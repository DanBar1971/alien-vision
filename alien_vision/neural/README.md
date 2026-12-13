# ALIEN NEURAL VISION 0.1.92-dev.1
Experimental offline engineering candidate. This is not a signed Linux release and does not change the running NVR. Based on av-linux-v0.1.91.
 
## AI Lab (developer CLI)
Uses local video files and local Intel Open Model Zoo IR weights only. No Roboflow account, network inference, camera access, auto-download, face recognition, plate recognition, or modification of the live database. Reports contain anonymous per-run tracks, timestamps and boxes; do not commit real reports or footage.
 
In an isolated Python 3.11 environment:
 
    python -m venv .venv
    .venv/bin/python -m pip install -r alien_vision/neural/requirements.txt
    .venv/bin/python -m unittest discover -s alien_vision/neural -p 'test_*.py'
 
Provision XML + BIN from the official Open Model Zoo model manifest and verify the vendor checksums separately. Supported IR models: person-vehicle-bike-detection-2001, -2002 and person-vehicle-bike-detection-crossroad-0078. These models distinguish vehicle/person/bike, not car versus truck or dog versus cat. A different model is required for those subclasses. Record model hashes and dependency lock before a production build.
 
    .venv/bin/python alien_vision/neural/lab.py --video /path/authorized.mp4 --model /path/person-vehicle-bike-detection-2001.xml --output /path/new-report.jsonl --device CPU --fps 8
 
Use --device GPU only after probing compatible Intel drivers. No silent CPU fallback. --max-seconds defaults to 120; report output is exclusive-create. Speed is disabled unless an explicit calibration JSON is supplied. Optional JSON format: {"image_points":[[0.3,0.2],[0.7,0.2],[0.9,0.8],[0.1,0.8]],"ground_points_m":[[0,0],[4,0],[4,12],[0,12]]}. The points above are invented examples, never use them as a real calibration. Measure all four real planar points; fixed camera only; disable on PTZ/zoom movement. Only report an estimate on a continuously observed vehicle track within the zone; no enforcement use. PTS are video timestamps, not inference wall time.
 
## Model documentation
- https://docs.openvino.ai/2023.3/omz_models_model_person_vehicle_bike_detection_2001.html
- https://docs.openvino.ai/2023.3/omz_models_model_person_vehicle_bike_detection_2002.html
- https://docs.openvino.ai/2023.3/omz_models_model_person_vehicle_bike_detection_crossroad_0078.html
- https://github.com/roboflow/supervision
- https://github.com/roboflow/trackers
 
The pinned direct dependencies are candidates; resolution, licenses of the actual model artifacts, runtime and Dell performance still require validation. No runtime is installed by the existing NVR at this stage.

## 0.1.92-dev.2 integrated candidate
Standalone AMD64 Docker builds provision all three official FP16 model pairs at build time with pinned Intel SHA-384 hashes and sizes. The authenticated ALIEN AI LAB is accessible through Modules and Settings > AI. A single user-selected camera snapshot or a local MP4 (24 MiB, first 30 seconds) can be processed on demand; CPU or compatible GPU, confidence and classes selectable. No camera switching or detector activation; no new RTSP connection, no cloud, no changes to Frigate recordings. Images are obtained via the existing camera snapshot API. A one-job broker deletes temporary data after completion/cancellation; results are held in memory temporarily. For actual video playback, the browser overlays raw detections and exports per-frame tracks. Speed remains offline CLI experimental, not in this UI. Runtime dependencies are isolated from the main NVR. Real-model smoke uses synthetic pixels, not labeled real footage. Do not mark as stable until CI, full Docker/HTTPS tests and Dell benchmark are validated.

## 0.1.92 release candidate
The actual update uses the existing signed sequential Linux installer, with real model CPU smoke during candidate Docker build and an authenticated synthetic MP4 HTTP job during isolated HTTPS tests. These check runtime compatibility, not real-world accuracy. Use the existing Update Center only after the stable release is published. Dell prepare must pass before switching the running NVR. GPU remains experimental.

## 0.1.93-dev.1 — live worker foundation
See ../NEURAL_ROADMAP.md. Experimental bounded developer worker accepts only a local go2rtc alias and verified Intel XML model, uses a one-frame mailbox, source timestamps, per-class ByteTrack and reconnect backoff. Results are anonymous JSON to stdout; no image files or automatic events. Not an integrated service; do not activate in production. A future authenticated broker must resolve aliases from camera configuration, enforce one shared exclusive job with AI LAB, impose hard resource/heartbeat guards and supply matching preview frames. The CLI itself does not verify alias-to-camera association; it is a developer-only prototype. No speed estimate in live mode yet.

## RF-DETR Nano candidate
Pinned ONNX Community FP32 model, 384x384 RGB, sparse COCO IDs. Optional local catalog entry only if the ONNX artifact exists; runtime rechecks SHA256 before loading. Same snapshot, MP4, Live, camera profiles and benchmark paths as existing models. CPU/GPU explicit, no silent fallback. The existing worker memory cap and one-job limit remain in place. Model compile and CPU graph checks must pass before publishing an image. Real Dell CPU/GPU performance and classification precision are not yet established. No PyTorch dependency or camera data sent outside the host.
