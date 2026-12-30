# Live detection and field acceptance

## Using the camera view

1. Open a playing camera. Select **Caixas** to show the native model class, a short temporary track suffix and the latest detection score. The setting is per camera and browser. On individual camera views the controls join the existing control row when it is visible; otherwise they use the upper-left corner, away from the sensor OSD. Selecting the button again stops reads for that camera. The grid and Monitor Mode share the preference.
2. On a stationary view, open one camera and select **Linha**. Mark the two ends of the segment. The A and B markers show which side each direction starts from. **Retirar linha** clears this session. Keep the camera and its zoom fixed during the count.
3. No objects, disabled detection, unavailable data, a paused feed and denied access are distinct states. A still preview has no synchronized boxes. Open the live player. A label requires an active tracked class. It cannot make a rejected vehicle appear.
4. A speed with an approximation sign comes from native estimates. It requires an eligible fixed camera, metric units, exactly one enabled measured four-sided zone, a current active vehicle in that zone and at least four speed samples. Check field measurements independently. The counting line alone never calibrates speed.

The detector and player may have different latencies, resolutions, or crops. Coordinates assume the same field of view. A buffered, cropped, mirrored, rotated or delayed stream can misalign boxes. Check the corners and moving objects before using counts. The overlay is local to the page and does not alter recordings, snapshots, thresholds, training, or notifications.

## Face review workspace

The priority workspace opens visibly on the face library; select **Consultar / atualizar fila** to fetch existing metadata. The default review filter groups uncertain attempts by event. **Adiar nesta sessão** removes an unchanged group from the priority view only, not from native history. Restore from **Adiados nesta sessão** or **Repor todos os adiados**. New evidence returns the group to review, and navigating away clears the in-memory deferrals. Use **Ver amostras** to inspect local thumbnails for a group in pages of up to four without jumping to the native grid; requests are same-origin and only made after an explicit click. **Abrir cartão nativo** retains existing manual review actions. Page controls expose all groups; no automatic deletion, enrollment, training, selection or change to the original native library. The evidence receipt reports how many candidate events were retrieved; unchecked candidates remain in review (at most 200 event metadata requests per refresh, newest first).

## Implementation and limits

- The authenticated administrator route checks each requested camera before reading metadata. The MCP key cannot read boxes. There is no frame copy, new stream, third-party SDK, extra inference, or NEXO requirement. Native IDs, sub-labels, recognized plates and identities are excluded. The short suffix can collide. Counting uses the full opaque token.
- One request at a time for up to 16 visible selected cameras, 64 inspected tracks each. A busy frame lock is skipped. Data older than 1.25 seconds is cleared, including request delay. Hide the tab to suspend reads.
- The counter uses the bottom centre, a finite segment, a neutral band and two observations on each side. Missing observations, partial lists or gaps over 750 ms break continuity. Only the first crossing per class and temporary ID is counted, with a limit of 4,096. Leaving the view, disabling boxes, changing the player or removing the line resets the session. ID switches and missed samples can affect totals. Counts are separate from retained zone events.
- Use the existing native tracker in normal playback. ByteTrack in Neural Live is a separate experimental path. Do not mix its IDs with the native tracker.

## Roadmap review against 0.1.122

| Area | Candidate change or current capability | Next acceptance step |
| --- | --- | --- |
| Capture | Rejected frames reuse their unqueued slot, with a deterministic full-queue regression. Stream state is independent of vehicle classes. | Compare input, processed and skipped FPS, stalls, reconnects and retained segment coverage over equivalent windows. Isolate input loss from backpressure. Do not infer the physical cause from one sample. |
| Detection | Live overlays and consistent vehicle aliases in diagnostic filters. | Test authorized daylight and night passages at different distances. Compare ground truth, native detections, retained events and notification receipts separately before tuning any thresholds. |
| Tracking and zones | Native boxes, temporary IDs and session-only directional counts. Historical per-zone summaries remain independent. | Test occlusion, class changes, dense traffic, reversed direction, stopped vehicles, stream delay and ID changes. Persistent crossing history and cross-camera identity are outside this change. |
| Speed | Conditional native estimates and existing offline four-point calibration. | Validate measured geometry and error against an independent reference at several distances. No enforcement use. |
| OCR and NEXO | Report freshness, partial coverage and pending work from the existing local scan. Existing multi-frame review is manual. | Confirm local and remote outcomes separately on authorized PT/EU samples. No new automatic forwarding, retries, or trust in unverified candidates. |
| Face and CLASSIFY | Pending and consistent native matches are grouped separately in read-only review. Local holdout checks retained. No name or plate in live overlays. | Validate library quality and independent licensed test examples. No automatic enrollment or training. Remote face capability requires a working protocol. |
| Detector comparison | Coral remains unchanged. Existing experimental OpenVINO, YOLOX and RF-DETR paths remain separate. | Compare the same labeled local clips, recall, false positives, latency and resource use under recording load. |
| Update | Separate sequential candidate and isolated tests. | Check both packaged images, authentication, backup and rollback. Publication and installation are separate decisions. |

## Reference implementations

The supplied examples show related techniques. Their exact reel provenance is unconfirmed. No code, weights or camera data were copied from or sent to these projects.

- [YOLO26 tracking example](https://github.com/brjthomas/MooseDetector/blob/58e1496436ea4a4f21bbf0769671d29b6f477e95/docs/ultralytics_tracking_example.py) and [Ultralytics tracking](https://docs.ultralytics.com/modes/track/).
- [Supervision LineZone](https://github.com/roboflow/supervision/blob/c1abb034c29e304722436813e0ffe213677a961e/src/supervision/detection/zones/line_zone.py).
- [Vehicle speed example with a similar drawing helper](https://github.com/EdManDev/Python_code_ML/blob/e80e7a3ac014affa3383b202e20b489c7c9b7db8/image/CameraComputervisionYOLOv8python-ai.py) and [Supervision speed estimation](https://github.com/roboflow/supervision/blob/develop/examples/speed_estimation/ultralytics_example.py).
