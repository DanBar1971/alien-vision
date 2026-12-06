# ALIEN VISION 0.1.73 — Universal Camera Onboarding
- Candidate source: cdc2bf84d28186615d4fa00afa7be309080aa897; upgrade predecessor: 0.1.72, Dell Linux amd64.
- Tapo / TP-Link profile. After successful direct preview, Add camera opens an explicit form. Battery mode saves a named on-demand go2rtc source only; NVR mode adds a regular camera and can keep it awake. Recording and detection are disabled initially.
- The original account password is never persisted. The local protocol credential (SHA256 or MD5 derivative) is verified by decoding a fresh real image before writing it. This derivative remains a sensitive credential; protect configuration and backups.
- Preserve all existing configuration sections, validate native schema, reject duplicates, backup and atomic write. Reboot of the OS is never requested; separate explicit application restart.
- CI must pass browser, native schema, isolated HTTPS runtime and Docker build. Live C610 enrollment and long-running operation remain to be tested on the Dell.
- Sign exact installer with existing trusted Ed25519 key. Manifest version 0.1.73, from_version 0.1.72, architecture amd64, source_commit cdc2bf84d28186615d4fa00afa7be309080aa897.
- Publish only the three standard release assets, without overwriting existing releases.
