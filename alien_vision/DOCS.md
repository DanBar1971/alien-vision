# ALIEN VISION: first install

ALIEN VISION is an experimental local NVR. This app is for **Home Assistant OS** on **amd64** or **aarch64**. Use **Open Web UI** from Home Assistant to connect through administrator-only Ingress.

## Start here

1. Click **Install** in the App Store if the app is not already installed. Supervisor builds the image from the app's Dockerfile and downloads its pinned base from GitHub Container Registry.
2. Leave **Start on boot**, **Watchdog**, and **Auto update** off while testing. Keep Frigate compatibility off and leave all optional host ports unassigned.
3. Press **Start**, check **Log**, and then press **Open Web UI**. The first boot starts without cameras or MQTT.
4. Add and test one camera in the native NVR YAML editor before enabling detection or recording.

[Open the full Home Assistant first-install manual](https://github.com/DanBar1971/alien-vision/blob/alien-vision-dev/docs/installation/home-assistant.md) for a one-camera example, troubleshooting, and an explanation of where files are stored.

## Keep existing installations separate

Do not mount an existing Frigate configuration or recording folder or assign the same Coral to both recorders. ALIEN VISION uses its own app configuration directory and `/media/alien_vision`. Migration, MQTT compatibility, and the Home Assistant integration are optional and separate from first installation.

Leave host port **5000** unassigned. It is unauthenticated outside Ingress. If an install fails, check the app and Supervisor logs without posting camera URLs, passwords, or other credentials.
