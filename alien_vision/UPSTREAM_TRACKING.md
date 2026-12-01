# Frigate upstream tracking

2026-12-01 — Official stable v0.18.3 (2026-11-19), a19e23ae2dd3dd1082bf82a0ad5d2b62a5813676. ALIEN VISION uses ghcr.io/blakeblackshear/frigate:0.18.3, same base. MIT license retained. Upstream dev checked through 31038a9e (2026-11-30).

- Backport upstream dev's `await asyncio.wrap_future` for PTZ info, additionally bound response and query deadlines and concurrent requests; no blind dev upgrade.
- Backport isolated recording snapshot submission admin gate from #25083 (ba5b52ec); broader authorization changes need separate compatibility review.
- Review #24793 (0dc05305) history playback after camera audio dropouts: multi-file change including migration 040, recording coverage and UI; do not cherry-pick only API code. Evaluate together in isolated upgrade branch.
- Review #25129 (a08e9568) go2rtc 1.10.0, #25068 (d20d6dcf) bounded endpoint work, #25067 (952ff4a0) exact camera preview matching, #25092 nginx fixes, #25083/#25063/#25064 access controls and #25131 web security dependency: track for subsequent validated integration. No claim these are deployed.

Policy: check official releases and relevant commits daily; record comparison, preserve local extensions, validate staging with unit, browser and ARM64 build; never deploy an untested branch or replace the live base by dev. Keep MIT and third-party notices. Do not install or restart HA automatically from monitoring.
