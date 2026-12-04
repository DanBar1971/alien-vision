# Migration & Monitor — 0.1.63 HA experimental

This release provides export, read-only import preview and Monitor Mode on HA. No live restore or standalone deployment is included.

## HA migration
The Settings page links to an admin-only encrypted ZIP export and read-only validation. The ZIP stores an AES-256-GCM encrypted JSON payload with per-file hashes, random salt and nonce, and scrypt-derived key. Only the explicit allowlist in av_migration.py is included; the original camera credentials may be inside the encrypted payload. Do not upload the archive to GitHub or log it. Keep the passphrase separately. No historical database, media, model files, sound assets, HA tokens or runtime state are included. Environment-based secrets and NAS mounts must be provisioned again. The export is not a transactional snapshot across concurrently edited files; avoid editing while exporting.

To prepare offline on Debian in a fresh directory, install python3-cryptography and python3-ruamel.yaml and run:
    python3 av_migration.py prepare ALIEN-VISION-config.zip --target ./migration-staging

The script prompts for the passphrase and writes private files only into a new directory. It never writes to the running config. Review the YAML and adapt the Pi-specific decoder to Intel VAAPI; verify Coral USB, NAS and MQTT identity. The portable options are staged separately and must not automatically arm a NAS job. Validate using the native Frigate schema and do not start a second NVR with the same MQTT ID or cameras until the old instance has been stopped. Browser apply and native HA-to-standalone integration/auth remain to be implemented.

## Monitor
Settings links to an independent monitor page wrapping the existing Frigate live view; it uses the native camera groups, selected stream settings and a single iframe. Choose groups, optional timed rotation, fullscreen or direct native view. Browser tests on HA ingress and the Dell are required. No fixed camera count, hardware decode, or automatic reconnect guarantee is claimed. Kiosk launch on the Dell must use a dedicated non-root user and retain normal authentication; never expose port 5000 or store a password in the launcher.

## Validation and next stage
The build gate runs unit tests and ARM64/AMD64 image builds. Real authenticated ingress, live cameras, export of actual config and Dell runtime still need local validation. Complete standalone compose, authentication and service bridges, browser import/apply with rollback before deployment on the Dell.
