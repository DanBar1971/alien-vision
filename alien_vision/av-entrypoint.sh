#!/bin/bash
set -euo pipefail
# Frigate uses /media/frigate internally. The host's original directory
# is never mounted at that location. Refuse unexpected paths.
mountpoint -q /config || { echo "[ALIEN VISION] Missing /config mount"; exit 1; }
mountpoint -q /av_media || { echo "[ALIEN VISION] Missing media mount"; exit 1; }
target=/av_media/alien_vision
if [ -L "$target" ]; then echo "[ALIEN VISION] Refusing symbolic media target"; exit 1; fi
mkdir -p "$target" /media /tmp/cache
# Sound examples are installed only upon explicit user request. Never repopulate deleted sounds.
mkdir -p /av_media/ALIEN_AUDIO || echo "[ALIEN VISION] Sound directory unavailable; continuing NVR startup"
if [ -L /media/frigate ]; then
  [ "$(readlink /media/frigate)" = "$target" ] || exit 1
else
  if [ -e /media/frigate ]; then rmdir /media/frigate; fi
  ln -s "$target" /media/frigate
fi
# Do not mount /homeassistant: upstream migration must not move original files.
# Enforce isolated DB/MQTT even after native YAML editor changes.
python3 /opt/frigate/frigate/api/av_import.py
echo "[ALIEN VISION] Starting isolated Frigate engine"
exec /init "$@"
