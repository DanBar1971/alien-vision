# ALIEN VISION 0.1.120 — candidate, NOT released

- Stable predecessor: Linux AMD64 0.1.119, unchanged.
- Frozen application/test source: `c6dad770b9e22c8b853dc9269990d3c2f9423ae5`.
- Installer: `scripts/upgrade-alien-vision-01120.sh`; prepare/apply are separate. Do not execute on a real host without Daniel's specific approval.
- The release plan must require ancestry and equality of the frozen `alien_vision/` and `tests/` trees; the existing signed release environment and publication guard remain mandatory.
- The installer preserves the 0.1.119 template's isolated HTTPS test, cold configuration backup, Compose parity check, previous active-camera recovery check, media preservation and version-specific refusal. Failed application preserves its nonzero exit code; recovery verifies the saved previous image ID, container health and service state. A healthy service is not proof of recovered camera feeds; these require field verification.
- New offline test: `python tests/test_av_01120_installer.py` (rollback function in a temporary fixture with stubbed service/container calls; ephemeral Ed25519 test key; not a real host rollback).
- Candidate CI must pass browser, general, Docker development runtime and full release checks, including AMD64 standalone and HAOS builds, before considering publication. The publish job must remain skipped in this draft PR.
- No real Dell/Acer installation, camera change, signing with the production key, NEXO change, private data use or external exposure is authorised by this document.
- Real camera reliability, physical rollback, independent CLASSIFY accuracy and verified reference content/licences, direct ChatGPT/OAuth integration, and ARM64 field compatibility are not certified.

Do not merge or publish until the responsible human authorises it explicitly.
