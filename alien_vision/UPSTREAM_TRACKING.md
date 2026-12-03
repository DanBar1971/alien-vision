# Frigate upstream tracking

2026-12-01 — Official stable v0.18.3 (2026-11-19), a19e23ae2dd3dd1082bf82a0ad5d2b62a5813676. ALIEN VISION uses ghcr.io/blakeblackshear/frigate:0.18.3, same base. MIT license retained. Upstream dev checked through 31038a9e (2026-11-30).

- Backport upstream dev's `await asyncio.wrap_future` for PTZ info, additionally bound response and query deadlines and concurrent requests; no blind dev upgrade.
- Backport isolated recording snapshot submission admin gate from #25083 (ba5b52ec); broader authorization changes need separate compatibility review.
- Review #24793 (0dc05305) history playback after camera audio dropouts: multi-file change including migration 040, recording coverage and UI; do not cherry-pick only API code. Evaluate together in isolated upgrade branch.
- Review #25129 (a08e9568) go2rtc 1.10.0, #25068 (d20d6dcf) bounded endpoint work, #25067 (952ff4a0) exact camera preview matching, #25092 nginx fixes, #25083/#25063/#25064 access controls and #25131 web security dependency: track for subsequent validated integration. No claim these are deployed.

Policy: check official releases and relevant commits daily; record comparison, preserve local extensions, validate staging with unit, browser and ARM64 build; never deploy an untested branch or replace the live base by dev. Keep MIT and third-party notices. Do not install or restart HA automatically from monitoring.

## 2026-12-01 — Home Assistant integration v5.16.0

Source: https://github.com/blakeblackshear/frigate-hass-integration/releases/tag/v5.16.0 ; comparison v5.15.7...v5.16.0: 26 commits, 27 changed files. This is the HA client, not the NVR image. ALIEN VISION does not package custom_components/frigate.

- #1181: use `height`, not `h`, on latest.jpg for Frigate >=0.15. Correct camera hub request to height=240.
- #1185: events API already supports sort; backport upstream NVR dev ReviewQueryParams.sort and date_asc/date_desc ordering without changing camera access, user review status or limits.
- #1162: integration now uses exact epoch start/end instead of whole UTC hour, selected date's offset. ALIEN HISTORY already uses timestamps; fix default hour rounding in local time and test historical DST/non-hour offsets. No claim this fixes HEVC/HLS decoding.
- #1178 MQTT repair, #1179 local model key, translations and dependency changes belong to HA client. Keep NVR's isolated/compatibility MQTT behavior; do not make MQTT mandatory for standalone NVR. User's official integration v5.16.0 is downloaded, pending HA restart at inspection; do not restart HA automatically.
- Keep base Frigate 0.18.3 and all 0.1.59 stability patches. Stage and run unit, browser and ARM64 tests before promotion.

## 2026-12-03 — NVR dev review through 582ec9b9

Stable NVR v0.18.3 (2026-11-19), a19e23ae2dd3dd1082bf82a0ad5d2b62a5813676; ALIEN VISION 0.1.62 at 7069c3c7 retains the same image tag and HA compatibility patch. HA integration remains v5.16.0 (2026-12-01), master b62b56ab, no newer commits. No new HA client API changes. Compared NVR dev 31038a9e...582ec9b9: 29 commits, 26 translations and three functional changes.

- #25142 (0cb1e7bb): notice IDs move from URL paths to JSON bodies to avoid nginx normalization. Stable tree lacks notices.py and use-notices hook; not applicable independently. Preserve existing ALIEN VISION diagnostics and admin controls.
- #25143 (9b386aca): native FFmpeg settings widget adds explicit Auto/Disabled, preserves mode across remounts and improves inheritance/export fallback. #25145 (582ec9b9): follow-up prevents deletion of absent defaulted YAML keys and fixes record_sub inheritance. Relevant to future settings UI upgrade, not FFmpeg process recovery. Current 0.18.3 widget is older and backend FfmpegOutputArgsConfig has only detect/record, no record_sub. The upstream pair depends on newer frontend form context and schema; importing it verbatim risks unsupported configuration writes. Runtime ships prebuilt stable frontend. Defer full pair until compatible frontend build and schema-specific regression tests (default/override/undo, camera/global inheritance, actual saved YAML, Chromium and ARM64). No safe isolated runtime backport established today; no staging build or promotion. Do not change hardware acceleration or recording configuration automatically.
- No new security, ONVIF, recording engine, detection or review fixes in this delta. Earlier pending upstream items remain open; this review does not mark them implemented. No HA installation or restart.
