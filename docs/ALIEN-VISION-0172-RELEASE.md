# ALIEN VISION 0.1.72 — Candidate release checklist

- Source revision: dd79d76599e76e8a3b009a40a767c7eaf19a281f
- Target: Dell Linux amd64; predecessor 0.1.71 only.
- Candidate installer: scripts/upgrade-alien-vision-0172.sh.
- Browser, offline regression and amd64 Docker build must pass before signing.
- The owner-controlled release signer must verify the exact installer bytes and create the manifest with from_version=0.1.71, version=0.1.72, architecture=amd64, source_commit=dd79d76599e76e8a3b009a40a767c7eaf19a281f, and the installer SHA-256. Sign with the existing trusted key, never create a replacement key.
- Publish the standard three assets only after validation. The app does not depend on upstream GHCR release retagging.
- Preparation compiles the pinned source and smoke-tests the isolated container; apply backs up configuration, checks live cameras and restores the old app on failure. The known updater helper is repaired only after the production health checks. Unknown updater revisions are refused rather than overwritten.
- If the Dell is still on 0.1.69, first use the trusted one-time chain repair and install 0.1.70 then 0.1.71; do not skip a signed predecessor.
- C610: a working Tapo app does not prove that the Dell can connect to TCP 8800. Verify the camera IP in the router, LAN/VLAN isolation and whether the device exposes that port while awake. A fresh TCP connection is not proof of video/authentication. The preview remains temporary. No new camera is automatically added and no recording is enabled.
- Physical Dell and C610 verification are still required.
