# ALIEN CAMERA CONTROL — native transport investigation

## First release: HA-assisted PTZ
The camera's video source does not establish its motor capabilities. The 0.1.83
panel checks the HA device association and intersects its device entities with
the known integration's entities. Only unambiguous supported directional
buttons are presented. The user confirms each step; HA acceptance is not
physical feedback. No changes to the recording path, no new streams, no
automatic motion, and no generic button proxy.

- Tapo Cameras Control: https://github.com/JurajNyiri/HomeAssistant-Tapo-Control (button.py: Move Up/Down/Left/Right; generated only when supported).
- Xiaomi Camera Native: https://github.com/Kosztyk/xiaomi_camera_native (button.py: pan_left/right, tilt_up/down; model-dependent directions).
- A renamed/localized button ID may not match the conservative suffix allowlist. Such buttons are withheld, not guessed.

## Native Tapo (next validation gate)
- https://github.com/python-kasa/python-kasa/tree/0.13.0/kasa/smartcam/modules/pantilt.py — explicit movement and preset methods; component ptz must be announced. python-kasa GPL-3.0-or-later: review packaging and notices before distributing.
- https://github.com/signerless/tolpo — reports C610 connection via python-kasa, not independent proof of motor movement on this installation.
- https://github.com/JurajNyiri/pytapo — MIT. Review constructor/transport and automatic retries: executeFunction can stop cruise on a motor-related error, so do not treat arbitrary library calls as read-only.
- Port 8800 is the media channel; do not assume PTZ commands can use it. Existing media password hashes must not be re-used as plaintext credentials. Probe one explicitly selected private host while awake; report actual authentication, model, firmware, motor capability and presets. No guessing credentials, no background retries. Test native controls one supervised step at a time after a read-only authenticated probe.

## Native Xiaomi (next validation gate)
- https://github.com/SincereXIA/xiaomi-onvif — MIT beta with patched go2rtc and ONVIF bridge; reported hardware models chuangmi.camera.079ac1 and chuangmi.camera.81ac1. Bridge exposes unauthenticated control endpoints, so isolate them. Never replace the production go2rtc binary before an isolated compatibility test; don't point two competing controllers at the same camera.
- https://github.com/Kosztyk/xiaomi_camera_native — MISS/CS2 or opt-in TUTK depending on model; reports C200, C301, C22, 2K, 2K Pro, ip029a and limited horizontal control on ipc020.
- https://github.com/AlexxIT/go2rtc/tree/master/internal/xiaomi — source URLs may include model, region, account ID and device ID; return only model to UI and never disclose URL credentials. Account authentication and refreshed session keys may require internet. Direct MIoT/MISS motor support must be verified per model/firmware. Do not copy model-specific motor IDs between models.

## Acceptance
Identify actual hardware; authenticated capability query; confirm single-step physical movement and direction, then preset read and recall. Explicitly exclude auto-tracking and patrol until tested interlocks, cancellation, ownership and safe scheduling. Validate live video, OSD and recordings unchanged in the Dell and HAOS. No claim of native control until physical tests succeed.
