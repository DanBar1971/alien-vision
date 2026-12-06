# ALIEN UPDATE CENTER — Linux maintenance (0.1.68 candidate)

## First installation on the Dell
The one-time pinned upgrade `scripts/upgrade-alien-vision-0168.sh` supports
`prepare` and `apply`. Preparation leaves the current NVR running, checks
the exact Compose diff, runs offline regression tests and builds and smoke-tests
a network-isolated candidate. Apply makes a cold configuration/database backup,
changes only the image/build version and the two dedicated update mounts, then
checks health and HTTPS authentication. A failure during the switch requests
rollback to the previous image and configuration. This does not roll back OS
packages or media files written during the failed candidate's lifetime.

The Linux-only Settings entry uses the original authenticated HTTPS listener.
The container receives a read-only status directory and a request-only inbox.
It never receives the host Docker socket, shell access, signing key, root policy,
or private controller directory. The root-owned host controller accepts only
check / prepare / apply and independently revalidates the target, nonce, policy,
signature, and SHA-256. A compromised web container can submit these fixed
requests when the host policy permits them; the signing key remains the trust
boundary. Automatic app installation is not enabled in this candidate.

## Debian
The host maintenance script uses Debian's unattended-upgrades. This controller
reports cached package counts and effective APT settings; it does not execute
APT or reboot the host. Critical kernel, SSH, networking and Docker package
updates require supervised maintenance. Other security updates can still restart
services. The reboot-required file is advisory.

## Owner-controlled release signing (not provisioned by bootstrap)
Generate an Ed25519 signing key on a separate trusted machine, not in this repo,
not inside the NVR container, and not in ChatGPT:

```sh
umask 077
openssl genpkey -algorithm ED25519 -out alien-update-private.pem
openssl pkey -in alien-update-private.pem -pubout -out alien-update-public.pem
```

Keep the private key offline and backed up. Transfer only the public key to the
Dell after independently verifying its fingerprint. Install it as root-owned
0644 `/etc/alien-vision/update-public.pem` in root-owned directories that are not
group/world-writable. The bootstrap does not enable privileged install requests.
Once the owner has reviewed the release-signing process, explicitly enable
`/etc/alien-vision/update-policy.json` containing exactly
`{"web_install_enabled":true}` (root-owned mode 0600). Missing policy or key
blocks installation. Set the value false to disable web install requests.
The web application cannot change this policy.

A release needs a reviewed, version-specific installer that supports prepare
and apply, pins its source commit, checks the installed predecessor, verifies
backup and isolated tests, and implements rollback. It must not reboot the
host. Use a digest-pinned base image for production releases where possible;
the current bootstrap inherits the existing Frigate 0.18.3 tag and is not a
fully reproducible image build.

On the trusted signing machine, create the manifest with these exact fields,
using the actual version, predecessor, source commit, and installer SHA-256:

```json
{
  "schema": "alien-vision-linux-update-v1",
  "version": "0.1.69",
  "from_version": "0.1.68",
  "architecture": "amd64",
  "source_commit": "<40 lowercase hexadecimal digits>",
  "installer": "alien-vision-linux-upgrade.sh",
  "installer_sha256": "<64 lowercase hexadecimal digits>"
}
```

Sign the exact manifest bytes:

```sh
openssl pkeyutl -sign -inkey alien-update-private.pem -rawin \
  -in alien-vision-linux-manifest.json -out alien-vision-linux-manifest.sig
```

Publish a stable GitHub Release (not draft or prerelease) tagged
`av-linux-v0.1.69` with these three exact asset names:
`alien-vision-linux-manifest.json`,
`alien-vision-linux-manifest.sig`, `alien-vision-linux-upgrade.sh`.
Use the correct next version and predecessor; never reuse an existing release
tag or sign an unreviewed installer. The controller checks the stable channel,
verifies the manifest and installer, and does not install a downgrade. The
owner must approve the prepare and apply actions in the browser.

## Validation and support
The eight cryptographic unit tests use disposable test keys, not production
trust material. Run the bridge tests and image smoke test in the pinned
bootstrap before production deployment. Inspect the host service via
`journalctl -u alien-vision-update.service --no-pager` for diagnostics.
Private installer logs are under `/var/lib/alien-vision-updater/private`; do not
publish them without checking for credentials or private paths. Do not mount
that directory in the Web App. There is no automatic Linux reboot.

This is a candidate for the one-time bootstrap; an actual signed stable release
and owner-provisioned trust key are necessary to test a complete browser-driven
upgrade. The PTZ mode, HD facial capture and NEXO CLASSIFY changes are separate
from this maintenance candidate.
