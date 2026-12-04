# Install ALIEN VISION on Home Assistant

This is a **first-time installation** on Home Assistant OS. ALIEN VISION is an experimental, local network video recorder (NVR) based on Frigate 0.18.3. The app and a standalone Linux installation are two deployment options, not two copies to run by default.

[![Add the ALIEN VISION repository in My Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FDanBar1971%2Falien-vision%23alien-vision-dev)

The button opens the repository dialog on **your** Home Assistant. Review and confirm the URL, then use **Install** in the App Store. It does not silently install or start anything.

## Before installing

- Use Home Assistant OS with Supervisor, the **Apps** screen, and a Home Assistant administrator account. The app supports `amd64` (64-bit Intel/AMD) and `aarch64` (64-bit ARM, such as a Raspberry Pi 5 running 64-bit Home Assistant OS). Home Assistant Container has no Supervisor App Store; use the [standalone Linux guide](linux.md) on its Linux host instead.
- Home Assistant must be able to reach GitHub and GitHub Container Registry during the first install. Leave enough local disk space for the container build and media. No SSH, Docker installation on Home Assistant OS, Home Assistant Marketplace entry, HACS, NEXO server, MQTT broker, Coral, or camera is needed for the initial empty boot.
- Back up Home Assistant before installing. ALIEN VISION is a third-party app; its manifest requests camera/video and USB access, selected hardware devices, `PERFMON`, and access to Supervisor and Home Assistant APIs. Install from the exact project repository and review the permission prompts. Do not lower Supervisor protection to get the first boot working.
- If a recorder already serves your cameras, leave its configuration and data alone. You can validate ALIEN VISION's empty boot without transferring the recorder. Do not assign both recorders the same Coral or restream ports, and do not import the same MQTT identity. A migration is a separate, planned change.

## Install from the App Store

1. Open **Settings → Apps → Install app** (older versions may use **Add-ons** and **Add-on Store**). In the App Store menu, open **Repositories**.
2. Add this exact URL, including the branch suffix:

   ```text
   https://github.com/DanBar1971/alien-vision#alien-vision-dev
   ```

   The unqualified URL follows the upstream-oriented `dev` branch and is not the ALIEN VISION App Store feed. Use the same URL on subsequent visits; different URLs or branches can create separate app identities. If this repository is already listed, do not add a second copy.
3. Find **ALIEN VISION** under **ALIEN VISION - Experimental** and choose **Install**. Supervisor builds the app from `alien_vision/Dockerfile`, which uses the pinned Frigate 0.18.3 base. It is not a standalone image download; the first install can take several minutes.
4. Before starting it, leave **Start on boot**, **Watchdog**, and **Auto update** off while validating the app. In **Configuration**, keep `frigate_compatibility: false`. Leave optional host ports unassigned. For a first install without NAS archiving, leave storage unconfigured and turn off `nas_schedule_enabled` if enabled.
5. Choose **Start** and check **Log**. Once the service is ready, select **Open Web UI**. You can turn on **Show in sidebar** for convenience. Home Assistant Ingress provides administrator access through your existing Home Assistant login; it is not necessary to publish a host port.
6. Confirm the ALIEN VISION splash opens and the engine reports that no cameras are configured. Select **Open NVR interface** (*Abrir interface NVR* if shown in Portuguese). Refresh only after the app has had time to start. Treat a red error, restart loop, or unreachable UI as a failed check, not as permission to import a configuration again.

## Add one new camera

Start with one camera that you own or are authorized to manage. Use the NVR's native YAML editor. This minimal example is for live-view testing only; it deliberately leaves MQTT, recording, and object detection disabled:

```yaml
mqtt:
  enabled: false

record:
  enabled: false

cameras:
  test_camera:
    ffmpeg:
      inputs:
        - path: "rtsp://CAMERA_USER:CAMERA_PASSWORD@camera.example.invalid:554/STREAM_PATH"
          roles:
            - detect
    detect:
      enabled: false
```

Replace the example RTSP address locally with your camera's real stream URL. `camera.example.invalid` is a placeholder, not a working address. Quote the URL and URL-encode special characters in embedded credentials when needed. Use a dedicated camera account where possible. Do not paste the real YAML, URLs, credentials, or Ingress URL into public issues or commits.

Save in the native editor, restart **ALIEN VISION** if prompted, and verify that the camera opens in live view and that the app log has no repeated FFmpeg errors. Turn on recording, detection, or additional cameras separately after this check. Observe storage use before enabling recording and choose a retention policy for your system.

**Using an existing configuration?** Stop here if the other recorder must remain live. Make a separate migration plan before importing its YAML or encrypted ZIP, reusing its MQTT identity, changing any Home Assistant integration, or transferring an accelerator. YAML import does not migrate the old database, recordings, Home Assistant entities, or the files referenced by paths in the YAML. See [Migration and Monitor Mode](../../alien_vision/MIGRATION_MONITOR.md).

## Access and storage

| Item | First-install behavior |
| --- | --- |
| Web UI | Use **Open Web UI** through Home Assistant Ingress. The entry page is `/alien-vision-import.html` inside the app. |
| Host network | Off; all optional host ports are unassigned by default. Keep them unassigned for the initial test. |
| Optional ports | `8971/tcp` is the authenticated API/UI endpoint. `8554/tcp` is RTSP restreaming. `8555/tcp` and `8555/udp` are WebRTC. Do not expose `5000/tcp`: it serves the unauthenticated API. If you later enable an optional service, use distinct host ports and keep it on a trusted network. Do not port-forward these services to the Internet. |
| Configuration and database | The app has its own Home Assistant app configuration directory, mapped to `/config` in the container; its database is `/config/frigate.db` **inside that app**. Do not point it at another recorder's configuration or database. |
| Recordings | Home Assistant media folder `/media/alien_vision`, separate from existing `/media/frigate`. The app uses that location through its own internal media link. Do not assume a Home Assistant backup includes all recorded media. |
| MQTT | Off in the empty first-boot configuration. With compatibility off, the identity is `alien_vision` for both topic prefix and client ID. The Home Assistant integration is a separate configuration step; installation of the app does not add camera entities. |

## If first boot fails

- **App not listed:** check that you have Home Assistant OS, that the branch suffix is present, and that your architecture is supported. Refresh the store without adding a duplicate repository.
- **Install/build fails:** check Supervisor logs, disk space, DNS, and connectivity to GitHub and GHCR. Retry after fixing the reported condition. Do not work around a build failure by running unidentified images or changing host protections.
- **Ingress does not open:** verify the app is running and open it from its app page while logged into Home Assistant as an administrator. Check its log before trying optional network ports.
- **Live view fails:** check camera reachability, stream path, credentials, and the camera's connection limit. If imported hardware, model, or certificate paths are not available in the app, fix those paths in the app's own configuration instead of sharing the original recorder's directories.
- **To roll back the trial:** stop ALIEN VISION and leave its boot/watchdog switches off. This does not stop or change an existing Frigate app. Back up any new ALIEN VISION settings or media separately before uninstalling. Do not delete the original recorder's directories.

References: [Home Assistant app repositories and branch URLs](https://contributors.home-assistant.io/apps/guides/repository/) · [Home Assistant apps and integrations](https://www.home-assistant.io/docs/apps-and-integrations/) · [Frigate getting started](https://docs.frigate.video/guides/getting_started/).
