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
