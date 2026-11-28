# 0.1.3 — Frigate compatibility mode
- Optional `frigate_compatibility` app configuration restores MQTT client ID and prefix `frigate` at startup and import.
- Keep separate database and recordings; default remains isolated.
- Optional host port 5000 remains disabled by default; prefer internal Supervisor hostname.
- Existing HA integration can be reconfigured instead of deleted. Runtime validation pending.

# 0.1.2 — Alien Vision identity
- Original cyan eye logo in the NVR and import screen; browser and launcher icons and document titles updated.
- Retain Frigate+ service name and upstream license notices.
- No changes to the video engine, detectors, YAML, database or retention.
- Container build and browser verification pending.

# 0.1.1 — Automatic NVR entry
- Open the native NVR automatically when the running API reports configured cameras.
- Keep first-run import and explicit manual reimport (?import=1).
- Retry while the API starts; do not redirect while a file is selected or being imported.
- No database or retention changes.
- ARM64 0.1.0 installation, YAML import, six camera processes and Coral discovery confirmed on test hardware; 0.1.1 runtime test pending.

# 0.1.0 — The Eyes of NEXO (experimental)
- Home Assistant app descriptor and reproducible upstream-image-based Dockerfile.
- Native Frigate interface and admin-only local YAML import page.
- Separate database, media directory, MQTT prefix and client identity.
- Atomic config saves and private timestamped backups.
- No default exposed host ports.
- Runtime build and Raspberry Pi/Coral validation pending.
