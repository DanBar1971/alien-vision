# Standalone Linux parity / release acceptance

This branch is a development candidate, NOT a published release. Do not deploy it using git pull on a running NVR.

## Scope of current changes
- Preserve native live and classification navigation. Place custom configuration links under the native Settings page. Keep face library reachable independently of NEXO CLASSIFY.
- Opt-in standalone image build (AV_STANDALONE=1): only the camera inventory and manual PTZ settings endpoints have a new external HTTPS path, with enabled authentication and named administrator role required. Other HA-specific routes remain restricted.
- Cache late successful ONVIF capability replies while retaining a bounded UI wait and bounded concurrency. Show unavailable status and manual page refresh for configured ONVIF cameras without a toolbar. No invented capabilities or movement commands.
- Read-only stable GitHub release discovery, with installation deliberately disabled.

## Release blockers
- Build both HA and standalone images. Verify default HA route restrictions have not changed.
- Test HTTPS endpoints with no session, viewer, administrator, spoofed headers, auth disabled, internal HTTP listener, and real CSRF protection. No Docker socket in the web application.
- Verify navigation with real compiled Frigate 0.18.3 desktop and mobile UI, including unsaved edits, correct native live icon position, native face library, native classification and custom camera configuration. Test cache invalidation when a camera is edited.
- Confirm the Settings group remains accessible when ONVIF is down; test both axes independently on each rotating camera. Do not send PTZ commands automatically.
- Verify Camera Lab, Object Lab, facial library migration, recordings/playback (including HEVC browser support), snapshots, audio detection and camera-dependent controls. Design separate authenticated local adapters where Supervisor is required.
- Implement secure host updater: signed release manifest with pinned offline public key, immutable image digest per architecture, monotonic version, staged image, free-space and mount checks, backup config/database/Compose and app-specific settings, transaction lock, health checks and rollback. Keep the existing systemd supervisor, USB, GPU, TLS, IP and recording mounts; never reinstall or reboot the OS. Expose status and bounded update requests to authenticated admin UI through a narrowly scoped local interface, not arbitrary shell or Docker access. Explicit opt-in for automatic installation.
- Test MQTT/HA compatibility and NEXO CORE integration without duplicate client IDs or exposing the unauthenticated API.
- No personal configuration, camera passwords, face images or recordings in GitHub.

## Unit tests
Run `python3 tests/test_av_linux_parity.py` from repository root. Tests are not a substitute for the real Docker/HTTPS and browser matrix above.
