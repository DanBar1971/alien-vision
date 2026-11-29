# ALIEN voice interoperability — shared contract v1 (2026-11-29)
Status: design/acceptance agreement, not a released bridge.

## Ownership
- ALIEN VISION / AUDIO / TALK: configured camera restream, physical microphone and speaker transport, manual diagnostic, mute and per-camera mapping.
- Home Assistant Assist: actual satellite registration, selected pipeline, wake-word/STT/TTS routing, lifecycle and permissions. Reuse an existing compatible satellite protocol or native Assist integration; do not create fake MQTT assist_satellite entities.
- ALIEN CORE / NEXO: FIVE EARS authorized device catalog, room mapping and read-only conversation, HEARING and configured VOICE profiles; WAKE LAB owns custom model development. Preserve the existing wake word "Olá NEXO" as the intended selection, pending real model validation. Do not fork wake training or create a competing conversation engine.

## Confirmed interfaces at NEXO v0.5.24
- HEARING expects PCM signed 16-bit mono at 16 kHz, 0.1–20 seconds; HA PT/PT-PT STT pipeline. This matches ALIEN TALK capture format. The current Vision sample is wrapped in WAV for browser playback.
- FIVE EARS POST /api/ears/ping and /api/ears/conversation require the dedicated authorization key and origin checks. Conversation accepts text plus device_id or satellite_id, checks enabled/allowlist, returns answer and accepted. It is read-only, not an unrestricted actuator. Never spoof an existing device ID.
- NEXO VOICE supports local eSpeak or HA TTS engine/voice and selected profile. /api/voice/test and /api/chat/speak are administrator-session/CSRF protected browser endpoints, not service-to-service APIs. Do not reuse session cookies or expose them. HA pipeline TTS is the initial interoperable response; matching NEXO custom postprocessing needs a separately reviewed bounded authenticated renderer or supported TTS integration.
- A configured key or model file is not proof of wake detection. Verify supported model format/runtime and physical device recognition. Reuse HA-selected wake word, do not hardcode a model ID.

## Sequencing
1. Validate Vision microphone sample and manual Piper speaker output separately on authorized cameras.
2. Live listen / push-to-talk via explicit authorized backchannel with stop, bounded timeout, no unintended playback or recordings. Avoid simultaneous speaker/mic feedback.
3. Register a genuine HA satellite per supported camera; unique stable identity and explicit per-camera opt-in. Select existing PT-PT pipeline, authorize the new real device in FIVE EARS, then test manual conversation.
4. Only after manual success: optional wake-word activation, local processing, echo guard, disconnect handling, no raw audio history by default. Wake Lab model compatibility and false-trigger/recognition tests on actual hardware.
5. Align response voice with the NEXO voice profile without exposing keys, bypassing access checks or duplicating a voice engine. Manual Piper is a diagnostic fallback, not proof of identical voice.

## Acceptance
Separate CI from hardware. Verify microphone PCM, playback, actual Assist entity, state transitions, pipeline selection, FIVE EARS authorization/denial, Portuguese response on the originating camera, local wake-word performance, and no regression of recording. Default off for new voice capture and wake activation. No automatic sirens or security commands. No new public ports. Never commit real IPs, credentials, recorded audio or private device IDs.
