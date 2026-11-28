# ALIEN VISION — The Eyes of NEXO

Independent, local-first NVR for Home Assistant, based on the open-source Frigate project.

**Status:** development foundation; not an installable release yet.
**Target version:** 0.1.0.
**Upstream baseline:** Frigate 0.18.3, commit `a19e23ae2dd3dd1082bf82a0ad5d2b62a5813676`.
**Upstream:** https://github.com/blakeblackshear/frigate

## Design principles

- Preserve the original license, copyright notices and attribution.
- Keep the upstream `dev` branch untouched; develop on `alien-vision-dev`.
- Retain the internal `frigate` Python namespace, YAML schema, camera names, zones, masks, go2rtc, FFmpeg and supported detectors wherever possible.
- Aim for compatibility with the Frigate API, MQTT and Home Assistant integration; verify this with regression tests rather than assuming it.
- Support Home Assistant OS (ARM64 first, AMD64 next) and standalone Linux. Use an independent add-on identifier, configuration directory, database, media directory, MQTT prefix and nonconflicting ports.
- Never commit actual camera URLs, passwords, API keys, personal configuration files or surveillance media.
- Local operation without Internet after installation and model provisioning.

## Development priorities

| Milestone | Scope |
|---|---|
| 0.1.0 | Reproducible ARM64 build, isolated Home Assistant add-on, existing YAML import and validation, smoke tests |
| 0.2.0 | Database Guard and independent metadata retention |
| 0.3.0 | Memory/CPU/FFmpeg profiling, bounded cleanup, Coral performance |
| 0.4.0 | NAS Manager: export video, verified configuration backups and restore |
| 0.5.0 | Camera wizard (RTSP/ONVIF, stream probes and YAML generation) |
| 0.6.0 | Optional local AI modules with resource budgets |
| 0.7.0 | Failsafe and assisted recovery |
| 0.8.0 | Optional NEXO bridge (read-only events by default) |

## Retention and storage

Target policy: retain event metadata for 30 days, video and snapshots locally for 2–3 days (configurable). Frigate currently links event cleanup to media flags; independent retention must explicitly account for this. Start with a separate bounded metadata archive or a compatible schema extension after testing. Do not retain recording segment rows that reference deleted files simply to preserve event history. Retention for manual exports, pinned events and NAS archives needs separate explicit policies.

Keep the active SQLite database on local storage. Use consistent SQLite backups, never copy a live DB alone while ignoring WAL. Monitor DB/WAL growth, free disk space, integrity, RAM and process restarts. Rebuild indexes or compact only with safe maintenance procedures, verified backups, adequate disk space and rollback. Never automatically delete the whole active database on a timer.

NAS targets should be explicitly configured and verified before writes. Copy completed videos and protected configuration backups with integrity checks, retry on outage, avoid storing credentials in logs, and do not silently write to local storage when the NAS is unavailable.

## Performance investigation

Initial target: Raspberry Pi 5 / ARM64, 8 GB RAM, local NVMe, USB Coral Edge TPU, six cameras. Use main streams for recording without transcoding where practical, and lower-resolution substreams for detection. Keep Coral for compatible object detection models; other local AI models require separate profiling and may use CPU or other accelerators. Do not assume Pi 3/4 H.264 hardware decode presets are appropriate on Pi 5.

Audit the baseline:
- `frigate/app.py`: SQLite connection cache size, startup VACUUM and embeddings lifecycle.
- `frigate/record/cleanup.py`: cleanup batches, accumulated recording IDs and WAL checkpoint behavior.
- `frigate/events/cleanup.py`: event/media retention coupling and materialized query results.
- Measure RSS, available memory, CPU, detector latency, dropped frames, recording gaps and cleanup duration before and after each change. These are investigation targets, not proven root causes.

## Acceptance gates

Before an installable release: build the ARM64 image, validate a sanitized Frigate-compatible YAML, test camera playback and recording, Coral inference, clean shutdown/restart, HA ingress and MQTT isolation. Preserve original Frigate installation and avoid sharing its live database, media directory or Coral device concurrently.

Before database changes: test with synthetic large databases, interruption/restart, WAL, corruption detection and recovery, retention boundaries and event/media consistency. Compare performance with the upstream baseline.

Before NAS features: test unavailable mount, insufficient space, partial copy, recovery and verified restore.

Updates should use versioned container/add-on releases with rollback; any optional ZIP-based configuration updater must validate format, manifest and hashes without bypassing the Supervisor or modifying running container code.

## Security and attribution

This project is independent from upstream Frigate. The original LICENSE and notices remain authoritative for upstream code. Development must not publish credentials or private user data. Camera discovery is limited to authorized networks. NEXO integration is optional and observation-only unless explicitly authorized.

No production deployment has been validated yet.
