# ALIEN CAMERA LAB 0.1.62 (experimental)

Open the existing camera discovery menu. The new lab is above the original scanner.

- Manual IP: only an individual host on a private /24 already derived from configured ONVIF camera hosts. Confirm the probe. An open TCP port is a candidate, not protocol or device verification.
- RTSP: after port 554 is found, specify the documented path and authorized camera credentials. Preview uses the existing bounded FFmpeg session, no recording.
- Xiaomi: go2rtc supports Xiaomi Mi Home sources; consult https://github.com/AlexxIT/go2rtc/tree/master/internal/xiaomi. Set up a compatible go2rtc version, log in with the appropriate account/region, and configure the named source using the normal configuration workflow. The lab tests preconfigured named streams through the local RTSP restream. It does not configure cloud accounts or guarantee connectivity when Internet is absent.
- Tapo battery/solar: see https://github.com/JurajNyiri/HomeAssistant-Tapo-Control. Set up Tapo: Cameras Control in HA, enable third-party compatibility if available, and test the camera HD/SD Direct entity using HA snapshot. It may fail if the entity cannot provide a JPEG/PNG. The lab does not implement Tapo Direct decryption or an RTSP bridge, nor keep a battery camera streaming.
- ESP32/MJPEG and USB: configure supported source in go2rtc/Frigate first, or use a HA camera entity. Native USB discovery and direct MJPEG probing are not implemented here.

No credentials or image files are stored by the lab. Existing FFmpeg RTSP preview may temporarily expose its input URL to privileged process inspection; use isolated trusted hosts. The lab does not modify camera configuration. Use the existing configuration editor to add a camera after validation.

## Acceptance checklist on real hardware

For each camera record model and firmware, protocol, preview result, time to first frame, HD/SD, audio, PTZ, reconnection, offline behavior, CPU/RAM, and battery drain if applicable. These are manual checks; they are not claims of support. Validate the ARM64 image before installing. Keep 0.1.61 and the existing configuration backup as rollback. No physical cameras have been tested by this commit.
