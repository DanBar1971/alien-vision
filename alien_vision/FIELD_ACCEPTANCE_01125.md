# ALIEN VISION 0.1.125 — field acceptance, 2026-12-30

Read-only live observations (not physical acceptance):
- VISION 0.1.124: seven video streams around 5 FPS; Lavandaria 0 interruptions/reconnects in last hour. LAB 18 interruptions and 23 reconnects, detection disabled. Coral inference 18.74 ms.
- Norte/Sul: retained vehicle history reports zero events in last 24h, not zero physical passages. Detect 640x720, 5 FPS, car area 5000–100000, score .5, threshold .8. NEXO Sentinel reported one vehicle in its own 24h window; these are different scopes, no event-level correspondence verified.
- NEXO 1.2.29: live VISION health received; Sentinel MQTT connected/subscribed. Remote face engine installed but library/protocol not ready; plate and object engine report ready; dispatch disabled. Local VISION faces enabled on six cameras; OCR local enabled on two, no eligible scan events in sample. No remote delivery verified.
- CLASSIFY: examples are sparse, leave-one-out is not independent validation; no automatic training or model activation.

## Next field checks
1. Verify the MCP key status in Definitions > Optional connections > ALIEN VISION MCP. Select duration for the next key only; existing key and expiry unchanged. If rotating, replace credential in the existing trusted tunnel and verify read-only tools. Do not send secrets via chat, URL or logs. Disabling MCP and saving revokes the key immediately. Seven days remains the default; choose longer only for trusted deployments.
2. After authentication, refresh tools in the existing ChatGPT plugin. Server advertises 13: camera health, system health, recognition metrics, tracking status and recording health supplement the existing eight. Client discovery may still require refresh; no claim that client imported all 13.
3. LAB: compare stream interruptions, processing and recording coverage over 24h using the added diagnostics; inspect local logs for decoder vs RTSP reconnect causes. No credential/stream/firmware changes until cause is established. Confirm Lavandaria sustained stability.
4. Norte/Sul: record independently observed vehicle passages in a fixed view; compare native events, bounding boxes, rejected samples and retained recording. Do not lower filters on live cameras without an evidence-backed isolated test and rollback.
5. Faces: use review workspace with local thumbnails and manual labels only. Remote integration requires a documented authenticated local image protocol, approved profile library and independent evaluation; no copying or automatic biometric enrollment.
6. OCR/NEXO: first confirm health/authentication; then use an authorized synthetic plate fixture in an isolated environment to verify dispatch acknowledgement and persistence. Do not switch on real image forwarding or notifications based on readiness flags.
7. For candidate inference and CLASSIFY use licensed object samples, independent holdout, local-only processing and resource limits. Preserve the existing Coral/Frigate production path.

This checklist is not a completed physical test, speed calibration, engine integration or production configuration change.

## Manual health / synthetic OCR diagnostic receipts
The existing NEXO IA administrator test controls now populate a bounded in-memory aggregate for up to five minutes. MCP reads do not initiate network requests. Registry edits and expiry invalidate receipts. A synthetic match is not a real plate delivery; remote engine readiness is not a supported face protocol. Do not copy real frames to exercise this feature.

## Follow-up after MCP refresh — 30 December
All 13 client tools responded on installed 0.1.124. CPU 58.3%, RAM 84.2%, Intel GPU 12.03% at sampling; Coral 17.5 ms. LAB: 16 reported stalls, 26 reconnects. Norte/Sul retained vehicle events zero; Norte inference observed. No speed-calibrated zones. Recording DB coverage lower bounds in the last sampled hour: Norte 41.986%, Sul 1.203%, Lavandaria 29.439%, LAB 22.569%. Missing intervals do not prove recording failure. Current native continuous, motion, alert and detection retention settings are now projected alongside coverage, with an explicit historical-configuration caveat. The user's preferred future key duration is 365 days; the browser can remember the selected duration without saving credentials. Legacy issuance defaults remain seven days.
