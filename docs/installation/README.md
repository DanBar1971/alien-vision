# Install ALIEN VISION for the first time

ALIEN VISION is an independent, experimental NVR based on Frigate 0.18.3. These instructions were written for ALIEN VISION 0.1.65. Choose **one** installation path for each NVR host:

| Where the NVR will run | Follow this guide | What installs it |
| --- | --- | --- |
| A Linux PC with Docker Engine and Docker Compose | [Linux PC](linux.md) | [Standalone Linux installer](../../scripts/install-alien-vision-linux.sh) |
| Home Assistant OS with Supervisor, on AMD64 or ARM64 | [Home Assistant app](home-assistant.md) | The Home Assistant App Store, using the ALIEN VISION repository and its app manifest |

On **Home Assistant Container**, apps are not available. Install ALIEN VISION as a separate container using the Linux path, then configure the Home Assistant integration separately if needed.

## Before you begin

- Use the `alien-vision-dev` branch for these ALIEN VISION guides. The repository's default `dev` branch is the upstream Frigate fork, not this installation channel.
- Start with a new, empty ALIEN VISION configuration and no hardware accelerator. Verify the first boot and UI before adding a camera. MQTT is optional for standalone NVR use and is needed for the usual Home Assistant entity integration.
- Keep existing Frigate configuration, storage, and credentials separate. Do not copy its database or reuse its MQTT identity as part of a first install. Do not attach the same Coral device to both NVRs.
- Do not expose the unauthenticated port 5000 or publish camera ports to the Internet. On Home Assistant use Ingress; on Linux start with the authenticated UI over loopback.
- An install requires downloading base image layers. Keep camera credentials, configuration backups and recordings private. Never include them in GitHub issues or commits.

For an existing deployment, see [Migration and Monitor Mode](../../alien_vision/MIGRATION_MONITOR.md). Migration, NAS backups, kiosk mode and changing an existing integration are separate from the first install.
