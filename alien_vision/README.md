# ALIEN VISION 0.1.2 — experimental

Independent Home Assistant app based on Frigate 0.18.3. ARM64 and AMD64 are declared; runtime testing is still required. Uses the pinned upstream container as its engine, with a small local extension for safe YAML import. The original source is maintained in this fork.

## Install / Instalar

Add the repository URL with branch: https://github.com/DanBar1971/alien-vision#alien-vision-dev in Settings > Apps > App store > Repositories. Install ALIEN VISION. Supervisor builds a small derived image locally (requires downloading the upstream image). Leave watchdog and boot disabled until testing. Start with no cameras, open the Web UI, stop the original Frigate, then select your private YAML on the import page. Restart ALIEN VISION via Supervisor. Once the API reports configured cameras, the entry page redirects to the native NVR. For manual reimport, open the app ingress URL ending in /alien-vision-import.html?import=1. The native YAML editor remains available. Do not start both apps with the same Coral.

The config lives in the app's own /addon_configs/<repository>_alien_vision. The database is /config/frigate.db inside the container. Host media is /media/alien_vision, distinct from /media/frigate. Imported MQTT topic prefix and client ID are alien_vision. HA integration must be configured separately; existing entities are not migrated automatically. No host ports are exposed by default. Ingress provides the UI; optional ports can be mapped to distinct host values.

Existing Frigate YAML is preserved except isolated database and MQTT fields. Models/certificates referenced by local paths and environment variables must be provisioned separately. Import validates with upstream Frigate schema and go2rtc restrictions. Existing Alien Vision config is backed up before replacement. The original config, DB and recordings are not imported or migrated. Backup copies are sensitive; do not share or commit them.

## Test checklist

1. Build/install succeeds, first boot UI opens without cameras.
2. Stop original Frigate and confirm Coral is free.
3. Import existing YAML and check camera count; restart, test live streams, recording and Coral.
4. Check media path, MQTT prefix and DB isolation. Test native YAML editor and restart.
5. Check RAM, CPU, logs and rollback by stopping ALIEN VISION and starting original Frigate.

## Scope

0.1.2 is a development build, not a validated production release. The original NVR UI, native config editor and detectors are reused. Independent 30-day metadata retention, database maintenance UI, NAS manager, camera discovery and local AI tuning are not implemented yet. No automated destructive maintenance is included.

Copyright and upstream license: see repository LICENSE and original Frigate notices. ALIEN VISION is an independent project.

Branding: the derived image applies an explicit patch to the pinned upstream web bundle, replacing the shared bird icon with an original eye mark and setting application titles and launcher icons. Upstream license, technical API and Frigate+ service references remain intact. Clear cached web assets if the previous icon remains after upgrade. No video or Coral performance change in this release.
