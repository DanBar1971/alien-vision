# Install ALIEN VISION on a Linux PC

This guide installs ALIEN VISION 0.1.65 for the first time on a Linux computer, without Home Assistant Supervisor. It builds the ALIEN VISION image from the pinned project source, using the Frigate 0.18.3 base declared in that source. It does not install an upstream Frigate-only container or the development Compose environment.

Choose the [Home Assistant app guide](home-assistant.md) instead if your NVR will run on Home Assistant OS. Never run this script in the Home Assistant Terminal app.

## 1. Prepare the host

- Use native 64-bit Linux on an AMD64/x86_64 or ARM64/aarch64 PC. The install starts with no cameras and no hardware passthrough. Generic x86/ARM targets do not imply support for all accelerators or GPUs.
- Install Git, curl, a local Docker Engine, and the Docker Compose v2 plugin. Use the [official Docker installation guide](https://docs.docker.com/engine/install/) for your distribution. Confirm `docker info` and `docker compose version` work for your user.
- Provide Internet access to GitHub and GitHub Container Registry during the first build. Allow free space for both the base image and its build layers, and separately size storage for recordings. Start with one camera when sizing memory and CPU.
- Choose a new directory with an existing parent on the Linux host's local disk. Do not select an existing Frigate path. If Frigate is already running on this PC, choose a free localhost port such as `18971` and leave the old instance untouched.

## 2. Download, review, and run

In a terminal on the Linux host:

```bash
curl -fL -o install-alien-vision-linux.sh \
  https://raw.githubusercontent.com/DanBar1971/alien-vision/alien-vision-dev/scripts/install-alien-vision-linux.sh
less install-alien-vision-linux.sh
bash install-alien-vision-linux.sh --directory "$HOME/alien-vision"
```

The installer stages the exact `0.1.65` source revision, validates the generated Compose file, builds it locally, and starts the new service. The first build can take several minutes. It does not install system packages, open the firewall, change Home Assistant, mount accelerators, or configure a service to run on boot. Its only published endpoint is authenticated HTTPS at `https://127.0.0.1:8971/`. It does not publish ports `5000`, `8554`, or `8555`.

Options:

| Option | What it does |
| --- | --- |
| `--directory PATH` | Selects a new folder. Default: `$HOME/alien-vision`. Existing folders and symlinks are refused. |
| `--port 18971` | Changes the host loopback HTTPS port. The container still uses 8971. |
| `--prepare-only` | Fetches the source and writes the local deployment files; does not run Docker. |
| `--help` | Prints usage without making changes. |

The project is named `alien-vision-linux`. If an instance with that Compose project name already exists, the installer refuses to start another. Do not rerun this first-install script as an updater.

## 3. Verify and sign in

```bash
cd "$HOME/alien-vision"
docker compose ps
docker compose logs --tail 200 alien-vision
```

Wait for the NVR to finish starting. Locate the built-in `admin` password in the first-boot logs. Read it privately; do not share raw logs, screenshots, or credentials. Open **https://127.0.0.1:8971/** in the browser on the Linux PC, sign in, and change the initial password under **Settings → Users**.

The inherited NVR generates a self-signed certificate by default. On the host, compare the SHA-256 fingerprint presented by the local service with the certificate inside the container before trusting it:

```bash
port=8971
openssl s_client -connect "127.0.0.1:$port" </dev/null 2>/dev/null |
  openssl x509 -noout -fingerprint -sha256
docker compose exec -T alien-vision   openssl x509 -in /etc/letsencrypt/live/frigate/fullchain.pem -noout -fingerprint -sha256
```

If they differ, stop and investigate. For normal use, especially a remote connection, use a certificate trusted by your browser with a SAN matching the address or hostname you use. Do not turn authentication off, use blanket TLS bypasses, or expose the internal port. For authenticated access from another PC, put the service behind an explicitly configured trusted HTTPS endpoint or use an SSH tunnel to the host loopback port with a trusted certificate. It is not reachable over the LAN by default. See upstream [authentication](https://docs.frigate.video/configuration/authentication/) and [TLS](https://docs.frigate.video/configuration/tls/) for supported options.

Check that:

- The web interface shows ALIEN VISION branding and requires authentication for configuration.
- The initial camera list is empty; this is normal and does not indicate a failed install.
- The published bind is loopback-only. Keep `5000` private; it is an unauthenticated internal API.
- An existing Frigate service or Home Assistant app has not changed.

## 4. Add and verify one camera

1. Open the **native NVR configuration editor** under Settings. Follow the [Frigate getting-started guide](https://docs.frigate.video/guides/getting_started/) for one RTSP camera. Use a dedicated camera account where possible. Do not paste credentials into shared chats or commit them to GitHub.
2. Keep MQTT disabled until you have a separate, reachable broker configured. The installer does not install a broker. Use the default isolated MQTT identity `alien_vision`; do not share the same MQTT client ID with another running NVR.
3. Save and restart if the editor asks. Verify one live stream and check logs. If needed, then enable and verify recording, detection, or hardware acceleration individually. Do not pass an accelerator through to both NVRs at once. The initial storage and shared-memory settings are starting points, not tuning for a full camera fleet.
4. For a local display, open **/alien-vision-monitor.html** on the same authenticated URL after login. The [optional Debian monitor kiosk](../../alien_vision/standalone/MONITOR.md) is a separate host setup: it changes the graphical boot target, requires the default port 8971, and is never installed by this script.

The Linux path supports the ALIEN VISION-branded authenticated NVR, the native editor, and the browser Monitor page. It does **not** make Supervisor-only features work outside Home Assistant. The pinned image restricts custom import/export and other ALIEN API routes, such as Camera Lab controls, NEXO agent functions, and HA-dependent lights/TTS/snapshots, to its existing Home Assistant ingress paths. Do not remove those restrictions to make a button work. Configure the standalone instance with the native editor, or choose the Home Assistant app if you depend on those extensions.

## Storage, recovery, and future updates

| Local path | Purpose |
| --- | --- |
| `config/` | Configuration, users/database, and related private data. |
| `media/alien_vision/` | Recordings and exports, isolated from other installations. |
| `source/` | Pinned image source, including its Dockerfile. |
| `compose.yaml` | Local service definition. |

- **Failed build:** from the instance directory, run `docker compose config -q` then `docker compose build`. Resolve the stated error before starting.
- **Port already in use:** edit only the host port in `compose.yaml`, keeping the bind at `127.0.0.1` and the target at 8971. Use the matching HTTPS URL.
- **Resume from preparation:** from the instance directory, run `docker compose config -q`, `docker compose build`, then `docker compose up -d --no-build --wait --wait-timeout 180`.
- **Stop or roll back:** run `docker compose down` from this instance directory. This removes its container and network, not the bind-mounted config and media. Do not delete the data directory until you have verified your backups. The installer did not modify the old NVR, so there is no migration to undo.
- **Before an update:** stop this instance and back up `config/` and required media to private storage. Do not point a first-install script at existing data. The Compose restart policy starts as `"no"`; consider `unless-stopped` only after a stable trial.
