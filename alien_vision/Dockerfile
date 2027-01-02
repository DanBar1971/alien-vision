FROM ghcr.io/blakeblackshear/frigate:0.18.3
ARG BUILD_ARCH
ARG BUILD_VERSION=0.1.79
ARG AV_STANDALONE=0
ENV ALIEN_VISION_STANDALONE=${AV_STANDALONE}
ENV ALIEN_VISION_VERSION=${BUILD_VERSION}
LABEL io.hass.type="app" io.hass.arch="${BUILD_ARCH}" io.hass.version="${BUILD_VERSION}" org.opencontainers.image.title="ALIEN VISION" org.opencontainers.image.source="https://github.com/DanBar1971/alien-vision"
USER root

# Optional Intel PMU fallback for standalone AMD64; no additional privileges.
RUN if [ "$AV_STANDALONE" = 1 ] && [ "$BUILD_ARCH" = amd64 ] && ! command -v intel_gpu_top >/dev/null 2>&1; then apt-get update && apt-get install -y --no-install-recommends intel-gpu-tools && rm -rf /var/lib/apt/lists/*; fi

# BuildKit read-only context; preserve original copy/patch/test ordering.
# Group operations into bounded layers, not one layer per copied file or test.
# The source context is mounted only during build and is not retained in the image.
# Batch 1: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( python3 -c 'from cryptography.hazmat.primitives.ciphers import Cipher; from cryptography.fernet import Fernet' ) \
    && ( python3 /av-build-context/patch_yolox_confidence.py && python3 -m py_compile /opt/frigate/frigate/detectors/plugins/openvino.py ) \
    && ( cp -a --no-preserve=ownership /av-build-context/av_detection_audit.py /opt/frigate/frigate/util/av_detection_audit.py && PYTHONPATH=/opt/frigate python3 /av-build-context/patch_detection_audit.py && python3 -m py_compile /opt/frigate/frigate/util/av_detection_audit.py /opt/frigate/frigate/util/object.py /opt/frigate/frigate/video/detect.py /opt/frigate/frigate/camera/__init__.py /opt/frigate/frigate/stats/util.py ) \
    && ( mkdir -p '/opt/frigate' && cp -a --no-preserve=ownership '/av-build-context/LICENSE.icsee-ptz' '/opt/frigate/LICENSE.icsee-ptz' ) \
    && ( mkdir -p '/opt/frigate' && cp -a --no-preserve=ownership '/av-build-context/LICENSE.icsee-playback' '/opt/frigate/LICENSE.icsee-playback' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_import.py' '/opt/frigate/frigate/api/av_import.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_camera_enroll.py' '/opt/frigate/frigate/api/av_camera_enroll.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_update.py' '/opt/frigate/frigate/api/av_update.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api/' && cp -a --no-preserve=ownership '/av-build-context/av_face_hd.py' '/av-build-context/av_face_settings.py' '/av-build-context/av_face_lab.py' '/opt/frigate/frigate/api/' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_face_hd.py' '/tmp/patch_face_hd.py' ) \
    && ( python3 /tmp/patch_face_hd.py && rm /tmp/patch_face_hd.py  && python3 -m py_compile /opt/frigate/frigate/api/av_face_hd.py /opt/frigate/frigate/api/av_face_settings.py /opt/frigate/frigate/data_processing/real_time/face.py ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-update.html' '/opt/frigate/web/alien-vision-update.html' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-docs.html' '/opt/frigate/web/alien-vision-docs.html' ) \
    && ( cp -a --no-preserve=ownership '/av-build-context/av_mcp.py' '/opt/frigate/frigate/api/av_mcp.py' ) \
    && ( python3 -m py_compile /opt/frigate/frigate/api/av_update.py /opt/frigate/frigate/api/av_mcp.py ) \
    && ( python3 /av-build-context/patch_mcp_auth.py && python3 -m py_compile /opt/frigate/frigate/api/auth.py )

# Batch 2: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_migration.py' '/opt/frigate/frigate/api/av_migration.py' ) \
    && ( mkdir -p '/opt/frigate/web/' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-migration.html' '/av-build-context/alien-vision-monitor.html' '/opt/frigate/web/' ) \
    && ( python3 -m py_compile /opt/frigate/frigate/api/av_migration.py ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_agent_registry.py' '/opt/frigate/frigate/api/av_agent_registry.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_dispatch.py' '/av-build-context/av_plate_multiframe.py' '/av-build-context/av_zone_counts.py' '/av-build-context/av_live_tracks.py' '/opt/frigate/frigate/api/' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_plates.py' '/opt/frigate/frigate/api/av_plates.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api/' && cp -a --no-preserve=ownership '/av-build-context/av_lights.py' '/av-build-context/av_ha_link.py' '/av-build-context/av_osd_stream.py' '/av-build-context/av_ha_camera_controls.py' '/av-build-context/av_tapo_native.py' '/av-build-context/av_tapo_worker.py' '/av-build-context/av_tuya_ipc.py' '/av-build-context/av_vendor_control.py' '/av-build-context/av_vendor_worker.py' '/opt/frigate/frigate/api/' ) \
    && ( mkdir -p '/opt/av-vendor/xiaomi_camera_native' && cp -a --no-preserve=ownership /av-build-context/vendor/xiaomi_camera_native/. '/opt/av-vendor/xiaomi_camera_native/' ) \
    && ( if [ "$AV_STANDALONE" = 1 ]; then python3 -m pip install --no-cache-dir --target /opt/av-tuya-deps tinytuya==1.21.2 && python3 -I -c 'import sys; sys.path.insert(0,"/opt/av-tuya-deps"); import tinytuya' && python3 -I -c 'import sys; sys.path.insert(0,"/opt/av-vendor"); from xiaomi_camera_native.protocol.miss import MissClient; from xiaomi_camera_native.protocol.cloud import XiaomiCloud'; fi ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-tapo-panel.js' '/opt/frigate/web/assets/av-tapo-panel-0189.js' ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-vendor-panel.js' '/opt/frigate/web/assets/av-vendor-panel-0189.js' ) \
    && ( if [ "$AV_STANDALONE" = 1 ]; then python3 -m pip install --no-cache-dir --target /opt/av-tapo-deps pytapo==3.4.43 python-kasa==0.13.0 && python3 -I -c 'import sys; sys.path.insert(0,"/opt/av-tapo-deps"); from pytapo import Tapo'; fi )

# Batch 3: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( python3 -m py_compile /opt/frigate/frigate/api/av_tapo_native.py /opt/frigate/frigate/api/av_tapo_worker.py /opt/frigate/frigate/api/av_tuya_ipc.py /opt/frigate/frigate/api/av_vendor_control.py /opt/frigate/frigate/api/av_vendor_worker.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_osd_startup.py' '/tmp/patch_osd_startup.py' ) \
    && ( python3 /tmp/patch_osd_startup.py && rm /tmp/patch_osd_startup.py && python3 -m py_compile /opt/frigate/frigate/api/av_osd_stream.py /usr/local/go2rtc/create_config.py ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-ha.html' '/opt/frigate/web/alien-vision-ha.html' ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-sensor-osd.js' '/opt/frigate/web/assets/av-sensor-osd-0179.js' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_objects.py' '/av-build-context/av_neural.py' '/av-build-context/av_speed_lab.py' '/opt/frigate/frigate/api/' ) \
    && ( mkdir -p '/opt/frigate/frigate/api/' && cp -a --no-preserve=ownership '/av-build-context/av_patrol.py' '/av-build-context/av_local_patrol.py' '/opt/frigate/frigate/api/' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-objects.html' '/av-build-context/alien-vision-neural.html' '/opt/frigate/web/' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-plates.html' '/av-build-context/alien-vision-events.html' '/opt/frigate/web/' ) \
    && ( mkdir -p '/opt/frigate/frigate/ptz' && cp -a --no-preserve=ownership '/av-build-context/av_ptz.py' '/opt/frigate/frigate/ptz/av_ptz.py' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_ptz.py' '/tmp/patch_ptz.py' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-history.html' '/opt/frigate/web/alien-vision-history.html' )

# Batch 4: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-cameras.html' '/opt/frigate/web/alien-vision-cameras.html' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-settings.html' '/opt/frigate/web/alien-vision-settings.html' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-scanner.html' '/opt/frigate/web/alien-vision-scanner.html' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-audio.html' '/opt/frigate/web/alien-vision-audio.html' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-sd.html' '/opt/frigate/web/alien-vision-sd.html' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_sd_index.py' '/opt/frigate/frigate/api/av_sd_index.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_sd_transfer.py' '/opt/frigate/frigate/api/av_sd_transfer.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_history_preview.py' '/opt/frigate/frigate/api/av_history_preview.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_audio.py' '/opt/frigate/frigate/api/av_audio.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_native_talk.py' '/opt/frigate/frigate/api/av_native_talk.py' ) \
    && ( python3 -m py_compile /opt/frigate/frigate/api/av_native_talk.py ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_talk.py' '/opt/frigate/frigate/api/av_talk.py' )

# Batch 5: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_voice_stt.py' '/opt/frigate/frigate/api/av_voice_stt.py' ) \
    && ( python3 -m py_compile /opt/frigate/frigate/api/av_talk.py /opt/frigate/frigate/api/av_voice_stt.py ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_ptt.py' '/opt/frigate/frigate/api/av_ptt.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api/' && cp -a --no-preserve=ownership '/av-build-context/av_camera_profiles.py' '/av-build-context/av_monitor.py' '/av-build-context/av_record_worker.py' '/av-build-context/av_osd.py' '/av-build-context/av_camera_manager.py' '/av-build-context/av_device_settings.py' '/av-build-context/av_camera_scanner.py' '/av-build-context/av_camera_preview.py' '/opt/frigate/frigate/api/' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_record_worker.py' '/tmp/patch_record_worker.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_ptz_info.py' '/opt/frigate/frigate/api/av_ptz_info.py' ) \
    && ( mkdir -p '/opt/frigate/frigate/review' && cp -a --no-preserve=ownership '/av-build-context/av_review_gate.py' '/opt/frigate/frigate/review/av_review_gate.py' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_system_stability.py' '/tmp/patch_system_stability.py' ) \
    && ( python3 /tmp/patch_system_stability.py && rm /tmp/patch_system_stability.py  && python3 -m py_compile /opt/frigate/frigate/api/media.py /opt/frigate/frigate/api/av_ptz_info.py /opt/frigate/frigate/review/maintainer.py /opt/frigate/frigate/review/av_review_gate.py /opt/frigate/frigate/events/audio.py /opt/frigate/frigate/ptz/onvif.py  && bash -n /etc/s6-overlay/s6-rc.d/go2rtc-log/run ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_hass_compat.py' '/tmp/patch_hass_compat.py' ) \
    && ( python3 /tmp/patch_hass_compat.py && rm /tmp/patch_hass_compat.py  && python3 -m py_compile /opt/frigate/frigate/api/review.py /opt/frigate/frigate/api/defs/query/review_query_parameters.py ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_performance.py' '/opt/frigate/frigate/api/av_performance.py' )

# Batch 6: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_stream_probe.py' '/opt/frigate/frigate/api/av_stream_probe.py' ) \
    && ( test -x /usr/local/go2rtc/bin/go2rtc && python3 -m py_compile /opt/frigate/frigate/api/av_stream_probe.py ) \
    && ( mkdir -p '/opt/frigate/frigate/api' && cp -a --no-preserve=ownership '/av-build-context/av_nexo_health.py' '/opt/frigate/frigate/api/av_nexo_health.py' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_nexo_health.py' '/tmp/patch_nexo_health.py' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-agents.html' '/opt/frigate/web/alien-vision-agents.html' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-performance.html' '/av-build-context/alien-vision-detection-engine.html' '/opt/frigate/web/' ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-stability.js' '/opt/frigate/web/assets/av-stability-0142.js' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/import_endpoint.py' '/tmp/av_import_endpoint.py' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision-import.html' '/opt/frigate/web/alien-vision-import.html' ) \
    && ( mkdir -p '/usr/local/bin' && cp -a --no-preserve=ownership '/av-build-context/av-entrypoint.sh' '/usr/local/bin/av-entrypoint.sh' ) \
    && ( mkdir -p '/opt/frigate' && cp -a --no-preserve=ownership '/av-build-context/av_seed_sounds.py' '/opt/frigate/av_seed_sounds.py' ) \
    && ( mkdir -p '/opt/frigate' && cp -a --no-preserve=ownership '/av-build-context/SOUNDS.md' '/opt/frigate/av-sound-credits.md' )

# Batch 7: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( python3 /opt/frigate/av_seed_sounds.py build ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/restrict_import.py' '/tmp/restrict_import.py' ) \
    && ( cp -a --no-preserve=ownership '/av-build-context/av-live-tracks.js' '/opt/frigate/web/assets/av-live-tracks-01124.js' ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-sidebar.js' '/opt/frigate/web/assets/av-sidebar-01126.js' ) \
    && ( cp -a --no-preserve=ownership '/av-build-context/av-face-review.js' '/opt/frigate/web/assets/av-face-review-01125.js' ) \
    && ( if [ "$AV_STANDALONE" = 1 ]; then sed -i 's/const avStandalone = false;/const avStandalone = true;/' /opt/frigate/web/assets/av-sidebar-01126.js; fi ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-theme.js' '/opt/frigate/web/assets/av-theme-0167.js' ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-theme.css' '/opt/frigate/web/assets/av-theme-0167.css' ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-native-tokens.css' '/opt/frigate/web/assets/av-native-tokens-0167.css' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/unify_ui.py' '/tmp/unify_ui.py' ) \
    && ( mkdir -p '/opt/frigate/web' && cp -a --no-preserve=ownership '/av-build-context/alien-vision.svg' '/opt/frigate/web/alien-vision.svg' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/brand_frontend.py' '/tmp/brand_frontend.py' ) \
    && ( mkdir -p '/opt/frigate/web/assets' && cp -a --no-preserve=ownership '/av-build-context/av-aspect.js' '/opt/frigate/web/assets/av-aspect-0141.js' ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_history_bundle.py' '/tmp/patch_history_bundle.py' )

# Batch 8: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( python3 /tmp/patch_history_bundle.py && rm /tmp/patch_history_bundle.py ) \
    && ( mkdir -p '/tmp/' && cp -a --no-preserve=ownership '/av-build-context/patch_pt_locale.py' '/av-build-context/pt_pt_overrides.json' '/tmp/' ) \
    && ( test -f /opt/frigate/frigate/api/app.py && grep -q 'def _restricted_go2rtc_response' /opt/frigate/frigate/api/app.py  && printf '\n\n' >> /opt/frigate/frigate/api/app.py  && cat /tmp/av_import_endpoint.py >> /opt/frigate/frigate/api/app.py  && python3 /tmp/patch_ptz.py  && python3 -m py_compile /opt/frigate/frigate/comms/dispatcher.py /opt/frigate/frigate/ptz/av_ptz.py  && rm /tmp/patch_ptz.py  && python3 /tmp/patch_record_worker.py  && rm /tmp/patch_record_worker.py  && python3 -m py_compile /opt/frigate/frigate/api/av_monitor.py /opt/frigate/frigate/api/av_osd.py /opt/frigate/frigate/api/av_camera_manager.py /opt/frigate/frigate/api/av_camera_scanner.py /opt/frigate/frigate/api/av_camera_preview.py /opt/frigate/frigate/api/av_audio.py /opt/frigate/frigate/api/av_talk.py /opt/frigate/frigate/api/av_ptt.py /opt/frigate/frigate/api/av_sd_index.py /opt/frigate/frigate/api/av_record_worker.py /opt/frigate/frigate/api/record.py /opt/frigate/frigate/api/media.py  && python3 /tmp/patch_nexo_health.py  && python3 -m py_compile /opt/frigate/frigate/stats/emitter.py /opt/frigate/frigate/api/av_nexo_health.py  && rm /tmp/patch_nexo_health.py  && python3 /tmp/restrict_import.py  && rm /tmp/restrict_import.py  && python3 -m py_compile /opt/frigate/frigate/api/app.py /opt/frigate/frigate/api/av_import.py /opt/frigate/frigate/api/av_performance.py /opt/frigate/frigate/api/av_agent_registry.py /opt/frigate/frigate/api/av_dispatch.py /opt/frigate/frigate/api/av_plate_multiframe.py /opt/frigate/frigate/api/av_zone_counts.py /opt/frigate/frigate/api/av_live_tracks.py /opt/frigate/frigate/api/av_plates.py /opt/frigate/frigate/api/av_lights.py /opt/frigate/frigate/api/av_objects.py /opt/frigate/frigate/api/av_patrol.py  && rm /tmp/av_import_endpoint.py  && python3 /tmp/brand_frontend.py  && rm /tmp/brand_frontend.py  && python3 /tmp/patch_pt_locale.py  && rm /tmp/patch_pt_locale.py /tmp/pt_pt_overrides.json  && chmod 0755 /usr/local/bin/av-entrypoint.sh ) \
    && ( if [ "$AV_STANDALONE" = 1 ]; then sed -i 's/const avStandalone = false;/const avStandalone = true;/' /opt/frigate/web/alien-vision-settings.html /opt/frigate/web/alien-vision-cameras.html /opt/frigate/web/alien-vision-scanner.html; fi ) \
    && ( python3 /tmp/unify_ui.py && rm /tmp/unify_ui.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_ingress_image.py' '/tmp/test_ingress_image.py' ) \
    && ( python3 /tmp/test_ingress_image.py && rm /tmp/test_ingress_image.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_record_worker_image.py' '/tmp/test_record_worker_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_record_worker_image.py && rm /tmp/test_record_worker_image.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_hass_compat_image.py' '/tmp/test_hass_compat_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_hass_compat_image.py && rm /tmp/test_hass_compat_image.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_ffmpeg_guard.py' '/tmp/patch_ffmpeg_guard.py' )

# Batch 9: 12 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( python3 /tmp/patch_ffmpeg_guard.py && rm /tmp/patch_ffmpeg_guard.py  && python3 -m py_compile /opt/frigate/frigate/video/ffmpeg.py /opt/frigate/frigate/events/audio.py /opt/frigate/frigate/util/restart_backoff.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/patch_capture_recovery.py' '/tmp/patch_capture_recovery.py' ) \
    && ( python3 /tmp/patch_capture_recovery.py && rm /tmp/patch_capture_recovery.py  && python3 -m py_compile /opt/frigate/frigate/video/ffmpeg.py ) \
    && ( cp -a --no-preserve=ownership /av-build-context/av_recovery_audit.py /opt/frigate/frigate/util/av_recovery_audit.py && python3 /av-build-context/patch_recovery_audit.py && python3 -m py_compile /opt/frigate/frigate/video/ffmpeg.py /opt/frigate/frigate/camera/__init__.py /opt/frigate/frigate/stats/util.py /opt/frigate/frigate/util/av_recovery_audit.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_capture_recovery_image.py' '/tmp/test_capture_recovery_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_capture_recovery_image.py && rm /tmp/test_capture_recovery_image.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_tapo_preview_image.py' '/tmp/test_tapo_preview_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_tapo_preview_image.py && rm /tmp/test_tapo_preview_image.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_local_parity_image.py' '/tmp/test_local_parity_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_local_parity_image.py && rm /tmp/test_local_parity_image.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_camera_reboot_image.py' '/tmp/test_camera_reboot_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_camera_reboot_image.py && rm /tmp/test_camera_reboot_image.py ) \
    && ( python3 -m py_compile /opt/frigate/frigate/api/av_device_settings.py /opt/frigate/frigate/api/av_ha_camera_controls.py )

# Batch 10: 10 original operations
RUN --mount=type=bind,source=.,target=/av-build-context \
    ( mkdir -p '/tmp/' && cp -a --no-preserve=ownership '/av-build-context/test_device_settings.py' '/av-build-context/test_ha_camera_controls.py' '/tmp/' ) \
    && ( PYTHONPATH=/opt/frigate/frigate/api python3 /tmp/test_device_settings.py && PYTHONPATH=/opt/frigate/frigate/api python3 /tmp/test_ha_camera_controls.py && rm /tmp/test_device_settings.py /tmp/test_ha_camera_controls.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_osd_stream.py' '/tmp/test_osd_stream.py' ) \
    && ( PYTHONPATH=/opt/frigate/frigate/api AV_TEST_FFMPEG="$(python3 /usr/local/ffmpeg/get_ffmpeg_path.py)" python3 /tmp/test_osd_stream.py && rm /tmp/test_osd_stream.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_face_hd_image.py' '/tmp/test_face_hd_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_face_hd_image.py && rm /tmp/test_face_hd_image.py ) \
    && ( mkdir -p '/tmp' && cp -a --no-preserve=ownership '/av-build-context/test_tapo_enroll_image.py' '/tmp/test_tapo_enroll_image.py' ) \
    && ( PYTHONPATH=/opt/frigate python3 /tmp/test_tapo_enroll_image.py && rm /tmp/test_tapo_enroll_image.py ) \
    && ( mkdir -p '/tmp/' && cp -a --no-preserve=ownership '/av-build-context/patch_mqtt_stats_retain.py' '/av-build-context/test_mqtt_stats_retain.py' '/tmp/' ) \
    && ( python3 /tmp/test_mqtt_stats_retain.py && python3 /tmp/patch_mqtt_stats_retain.py  && python3 -m py_compile /opt/frigate/frigate/comms/dispatcher.py  && rm /tmp/patch_mqtt_stats_retain.py /tmp/test_mqtt_stats_retain.py )
# Optional isolated Linux AMD64 Neural runtime; no changes to upstream Python packages.
RUN --mount=type=bind,source=.,target=/av-build-context \
    if [ "$AV_STANDALONE" = 1 ] && [ "$BUILD_ARCH" = amd64 ]; then \
        mkdir -p /opt/av-neural && cp -a /av-build-context/neural/. /opt/av-neural/ && \
        python3 -m pip install --no-cache-dir --ignore-installed --target /opt/av-neural/deps -r /opt/av-neural/requirements.txt && \
        python3 /opt/av-neural/provision.py /opt/av-neural/models && \
        python3 /opt/av-neural/coco_model.py /opt/av-neural/models && \
        python3 /opt/av-neural/rfdetr_model.py /opt/av-neural/models && \
        AV_RFDETR_TEST_MODELS=/opt/av-neural/models PYTHONPATH=/opt/av-neural/deps python3 /opt/av-neural/test_rfdetr_model.py && \
        AV_NEURAL_TEST_MODELS=/opt/av-neural/models PYTHONPATH=/opt/av-neural/deps python3 -m unittest discover -s /opt/av-neural -p 'test_*.py'; \
    fi
ENTRYPOINT ["/usr/local/bin/av-entrypoint.sh"]
