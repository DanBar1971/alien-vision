# ALIEN VISION (experimental)

**First installation:** use the [Home Assistant app guide](../docs/installation/home-assistant.md) or the [standalone Linux PC guide](../docs/installation/linux.md). The guides cover ALIEN VISION 0.1.65; the sections below retain historical notes for earlier features.

Independent Home Assistant app based on Frigate 0.18.3. ARM64 and AMD64 are declared; runtime testing is still required. Uses the pinned upstream container as its engine, with a small local extension for safe YAML import. The original source is maintained in this fork.

## Migration & Monitor — 0.1.63

Open Definições ALIEN VISION → Monitor Mode / Migração → Importar / Exportar to create an encrypted ZIP or validate it without applying. The package contains camera credentials and must remain private. Save the passphrase separately. Monitor Mode wraps native live view and supports rotation of configured groups. See [MIGRATION_MONITOR.md](MIGRATION_MONITOR.md) for included files, exclusions and offline staging. Standalone installation is not included in this HA release.

## Staging warning

This branch is for development. Do not install a second ALIEN VISION beside the running instance: both use the same local media path and may contend for the Coral. Promote into the existing dev branch only after validation.

## Install / Instalar

Add the repository URL with branch: https://github.com/DanBar1971/alien-vision#alien-vision-dev in Settings > Apps > App store > Repositories. Install ALIEN VISION. Supervisor builds a small derived image locally (requires downloading the upstream image). Leave watchdog and boot disabled until testing. Start with no cameras, open the Web UI, stop the original Frigate, then select your private YAML on the import page. Restart ALIEN VISION via Supervisor. Once the API reports configured cameras, the entry page redirects to the native NVR. For manual reimport, open the app ingress URL ending in /alien-vision-import.html?import=1. The native YAML editor remains available. Do not start both apps with the same Coral.

The config lives in the app's own /addon_configs/<repository>_alien_vision. The database is /config/frigate.db inside the container. Host media is /media/alien_vision, distinct from /media/frigate. By default imported MQTT topic prefix and client ID are alien_vision. The HA app option frigate_compatibility changes both to frigate at startup and import, without changing media or database paths. HA integration must be configured separately; existing entities are not migrated automatically. No host ports are exposed by default. Ingress provides the UI; optional ports can be mapped to distinct host values.

Existing Frigate YAML is preserved except isolated database and MQTT fields. Models/certificates referenced by local paths and environment variables must be provisioned separately. Import validates with upstream Frigate schema and go2rtc restrictions. Existing Alien Vision config is backed up before replacement. The original config, DB and recordings are not imported or migrated. Backup copies are sensitive; do not share or commit them.

## Test checklist

1. Build/install succeeds, first boot UI opens without cameras.
2. Stop original Frigate and confirm Coral is free.
3. Import existing YAML and check camera count; restart, test live streams, recording and Coral.
4. Check media path, MQTT prefix and DB isolation. Test native YAML editor and restart.
5. Check RAM, CPU, logs and rollback by stopping ALIEN VISION and starting original Frigate.

## Scope

0.1.5 is a staging build, not a validated production release. The original NVR UI, native config editor and detectors are reused. Independent 30-day metadata retention, database maintenance UI, automatic NAS scheduling, camera discovery and local AI tuning are not implemented yet. No automated destructive maintenance is included.

Copyright and upstream license: see repository LICENSE and original Frigate notices. ALIEN VISION is an independent project.

Branding: the derived image applies an explicit patch to the pinned upstream web bundle, replacing the shared bird icon with an original eye mark and setting application titles and launcher icons. Upstream license, technical API and Frigate+ service references remain intact. Clear cached web assets if the previous icon remains after upgrade. No video or Coral performance change in this release.

## Replace an existing Frigate integration

Stop the original Frigate and disable its boot and watchdog before enabling `frigate_compatibility` in the ALIEN VISION app Configuration tab. Save and restart ALIEN VISION. Do not run both with the same MQTT identity or Coral. Reconfigure the existing Frigate integration in HA (do not delete it) to use the internal add-on address, for example `http://f247bcfc-alien-vision:5000` on the test installation. The internal hostname is derived from the Supervisor slug and may differ on other installations. Reload the existing integration. Verify existing entity IDs, MQTT and Advanced Camera Card. The host port 5000 is optional and disabled by default because it exposes an unauthenticated API. Prefer the internal URL; do not expose port 5000 to the Internet. This mode assumes the original MQTT prefix and client ID were both frigate. Existing camera names must match. No runtime migration test yet.

## NEXO Performance and NAS archive

Open the Performance link in the NVR or the manual import page. The admin-only Ingress endpoint GET /api/alien-vision/health returns the versioned schema nexo.alien_vision.health.v1; it contains selected stats, not camera credentials or images. NEXO should treat missing or stale statistics as unknown. Do not expose port 5000 or relax auth.

The NAS must already be mounted by HA as media (SMB/NFS), visible as a separate network mount below /av_media. Choose it in Performance Manager. Simulate a batch first; manual copy writes to ALIEN_VISION/recordings, retains the original directory layout, limits each batch to 32 files / 128 MiB and writes at up to 8 MiB/s. It checks free space, pins the mount with directory descriptors, verifies new copies by SHA-256 and publishes without overwriting via a hard link. A NAS that cannot hard-link fails safely. Existing equal-size files are skipped without rehashing; conflicts are not overwritten. No credentials, config or SQLite database are copied. Job state is in-memory and reset on restart. No background schedule or retention deletion. Test real SMB/NFS mount and permissions first; manual batches are not yet a complete backup policy.

## 0.1.5 NAS schedule

Do not change the existing HA Backup storage entry. Add a separate network storage entry with usage Media, name ALIENVISIONBACKUP, server and share matching the intended backup NAS. Use credentials only in HA's UI. The archive writes under ALIEN_VISION/recordings, not to HA backup tar files. Confirm free space and test a manual dry run and verified batch. The daily scheduler is enabled by default for 03:00 Europe/Lisbon but only arms after a successful manual copy on the designated mount; it verifies the mount identity again before scheduled jobs. No deletion, automatic SQLite backup, or local retention change yet. The default 7-day retention is a stored preference only. Configure schedule options in the HA app configuration. A 24 GiB/two-hour daily cap and free-space reserve limit impact; a partial result means further archival is required. The sidebar is enhanced with a scoped script on the pinned frontend, not a full native frontend rebuild. The health endpoint permits read-only access from the internal Supervisor proxy in addition to HA ingress. The archive and import endpoints remain ingress-only.

## 0.1.6 NEXO Health

Uses existing Frigate MQTT configuration and the normal stats cadence. Enable/disable `nexo_health_enabled` in the HA app options. Authorize `<topic_prefix>/nexo/health` in NEXO CONNECT. With compatibility enabled this is `frigate/nexo/health`. Keep normal events, motion and stats subscriptions. No extra HTTP port, credentials, camera URLs, images or NAS source paths are published. Use broker ACLs; only the NVR should publish this topic. NAS results are observations, not proof of a complete backup. No remote commands are accepted by this bridge. Runtime test on ARM64 required.

## 0.1.7 PT-PT

The five reviewed Portuguese namespaces (302 corrections and 144 new translations) are patched in the bundled upstream UI during image build, using the same strings committed to web/public/locales/pt. This is a targeted revision, not a complete linguistic audit of every locale namespace. Frigate+ remains a separately identified upstream external service; no API key or cloud integration is enabled by this release. Existing NEXO MQTT health and NAS configuration are preserved.

## 0.1.8 NEXO IA staging

The desktop sidebar opens same-origin embedded local panels. The Frigate+ settings menu is intercepted only when the exact original button is present. Original compatibility APIs remain; no cloud API key is enabled. The NEXO IA registry stores private IPv4 addresses, port and face/plate capabilities in /config/av_agents.json. No outbound traffic or inference occurs yet. Start with one Acer endpoint; a future authenticated worker protocol must be tested before actual image dispatch. Embedded UI requires browser validation. Facial and plate configuration form translations use config/global.json and config/cameras.json, not just views/settings.json. All formerly missing global/per-camera field labels have been translated. Other untranslated advanced descriptions and namespaces remain. NAS recording archive is unchanged; facial image backup still requires a separate validated implementation.

## 0.1.12 Ingress recovery

The new sidebar JS is at /assets/av-sidebar-0112.js, matching the actual upstream nginx Ingress sub_filter. The image build runs an isolated localhost nginx smoke test with the real substitution rules and built index. The test verifies both Ingress and direct URLs, script MIME type and both pages. Browser tests still use a fixture of the desktop and settings shell; the real HA browser must be checked after installation. NEXO agent registration, API key and manual health/synthetic OCR tests from 0.1.11 are retained. The Acer's OCR engine must be installed locally; external facial recognition is not implemented. No camera imagery is dispatched. NAS settings are unchanged.

## 0.1.24 Performance & Stability

Recording history and VOD metadata queries use a two-task worker limiter and thread-local database connections; underlying query semantics and auth are unchanged. The Performance panel reports API latency (not browser playback), rolling resource history from stats emission and kernel disk counters. Samples are temporary and expire after one hour. No synthetic disk workload, no automatic camera changes, no DB migration. The ONVIF OSD button only reads existing camera profiles/overlays using the existing authenticated controller with a bounded timeout. It does not set OSD or prove support for SetOSD. Actual camera stream loss and browser playback require on-device validation.
