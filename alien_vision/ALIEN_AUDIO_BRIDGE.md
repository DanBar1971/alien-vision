# ALIEN AUDIO — Assist bridge

## Goal
Expose compatible network cameras as local Home Assistant voice satellites, not just audio players.

## Implementation
- Reuse Frigate/go2rtc audio sources and server-side credentials. Never expose passwords in UI, logs or discovery payloads; do not assume ONVIF and DVRIP credentials are identical.
- Validate actual microphone input and backchannel playback separately; support native DVRIP/ONVIF where available and optionally existing explicitly mapped HA media_player entities. Do not create misleading entities for unsupported hardware.
- Prefer maintained OHF-Voice/Linux Voice Assistant ESPHome satellite protocol or native HA AssistSatelliteEntity integration; evaluate per-camera virtual audio adapters. Wyoming satellite is a legacy fallback, not the default.
- Separate per-camera enable/mute, volume, push-to-talk, selected Assist pipeline, optional local wake-word detection, and TTS/announcement playback. Initial mode disabled; wake-word activation separately opt-in. Avoid echo and self-triggering by suspending capture during playback, bounded buffers and reconnect backoff.
- Respect existing permissions; no automatic sirens/security actions, no continuous audio export or additional recording by default.
- Keep video recording unaffected; limit concurrent audio sessions and prefer existing restreams. No new public network ports by default.

## Acceptance criteria
- HA exposes real assist_satellite entities for verified camera input/output, working pipeline, and idle/listening/processing/responding states.
- Manually initiated conversation captures speech and returns TTS on selected camera, then returns to idle. Local wake word tested separately.
- Tests cover disconnections, simultaneous requests, mute, echo prevention and credential redaction; manual verification of audio and latency on hardware before release.

## References
- https://contributors.home-assistant.io/core/entities/assist-satellite/
- https://github.com/OHF-Voice/linux-voice-assistant
- https://github.com/AlexxIT/go2rtc
- https://github.com/dbuezas/icsee-ptz
