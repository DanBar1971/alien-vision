FROM ghcr.io/blakeblackshear/frigate:0.18.3
ARG BUILD_ARCH
ARG BUILD_VERSION=0.1.79
ARG AV_STANDALONE=0
ENV ALIEN_VISION_STANDALONE=${AV_STANDALONE}
ENV ALIEN_VISION_VERSION=${BUILD_VERSION}
LABEL io.hass.type="app" io.hass.arch="${BUILD_ARCH}" io.hass.version="${BUILD_VERSION}" org.opencontainers.image.title="ALIEN VISION" org.opencontainers.image.source="https://github.com/DanBar1971/alien-vision"
USER root
RUN python3 -c 'from cryptography.hazmat.primitives.ciphers import Cipher; from cryptography.fernet import Fernet'
COPY LICENSE.icsee-ptz /opt/frigate/LICENSE.icsee-ptz
COPY LICENSE.icsee-playback /opt/frigate/LICENSE.icsee-playback
COPY av_import.py /opt/frigate/frigate/api/av_import.py
COPY av_camera_enroll.py /opt/frigate/frigate/api/av_camera_enroll.py
COPY av_update.py /opt/frigate/frigate/api/av_update.py
COPY av_face_hd.py av_face_settings.py /opt/frigate/frigate/api/
COPY patch_face_hd.py /tmp/patch_face_hd.py
RUN python3 /tmp/patch_face_hd.py && rm /tmp/patch_face_hd.py \
    && python3 -m py_compile /opt/frigate/frigate/api/av_face_hd.py /opt/frigate/frigate/api/av_face_settings.py /opt/frigate/frigate/data_processing/real_time/face.py
COPY alien-vision-update.html /opt/frigate/web/alien-vision-update.html
COPY alien-vision-docs.html /opt/frigate/web/alien-vision-docs.html
RUN python3 -m py_compile /opt/frigate/frigate/api/av_update.py
COPY av_migration.py /opt/frigate/frigate/api/av_migration.py
COPY alien-vision-migration.html alien-vision-monitor.html /opt/frigate/web/
RUN python3 -m py_compile /opt/frigate/frigate/api/av_migration.py
COPY av_agent_registry.py /opt/frigate/frigate/api/av_agent_registry.py
COPY av_dispatch.py /opt/frigate/frigate/api/av_dispatch.py
COPY av_plates.py /opt/frigate/frigate/api/av_plates.py
COPY av_lights.py av_ha_link.py av_osd_stream.py av_ha_camera_controls.py av_tapo_native.py av_tapo_worker.py av_tuya_ipc.py av_vendor_control.py av_vendor_worker.py /opt/frigate/frigate/api/
COPY vendor/xiaomi_camera_native /opt/av-vendor/xiaomi_camera_native
RUN if [ "$AV_STANDALONE" = 1 ]; then python3 -m pip install --no-cache-dir --target /opt/av-tuya-deps tinytuya==1.21.2 && python3 -I -c 'import sys; sys.path.insert(0,"/opt/av-tuya-deps"); import tinytuya' && python3 -I -c 'import sys; sys.path.insert(0,"/opt/av-vendor"); from xiaomi_camera_native.protocol.miss import MissClient; from xiaomi_camera_native.protocol.cloud import XiaomiCloud'; fi
COPY av-tapo-panel.js /opt/frigate/web/assets/av-tapo-panel-0189.js
COPY av-vendor-panel.js /opt/frigate/web/assets/av-vendor-panel-0189.js
# Linux only, isolated package target: never alter Frigate dependencies.
RUN if [ "$AV_STANDALONE" = 1 ]; then python3 -m pip install --no-cache-dir --target /opt/av-tapo-deps pytapo==3.4.43 python-kasa==0.13.0 && python3 -I -c 'import sys; sys.path.insert(0,"/opt/av-tapo-deps"); from pytapo import Tapo'; fi
RUN python3 -m py_compile /opt/frigate/frigate/api/av_tapo_native.py /opt/frigate/frigate/api/av_tapo_worker.py /opt/frigate/frigate/api/av_tuya_ipc.py /opt/frigate/frigate/api/av_vendor_control.py /opt/frigate/frigate/api/av_vendor_worker.py
COPY patch_osd_startup.py /tmp/patch_osd_startup.py
RUN python3 /tmp/patch_osd_startup.py && rm /tmp/patch_osd_startup.py && python3 -m py_compile /opt/frigate/frigate/api/av_osd_stream.py /usr/local/go2rtc/create_config.py
COPY alien-vision-ha.html /opt/frigate/web/alien-vision-ha.html
COPY av-sensor-osd.js /opt/frigate/web/assets/av-sensor-osd-0179.js
COPY av_objects.py /opt/frigate/frigate/api/av_objects.py
COPY av_patrol.py av_local_patrol.py /opt/frigate/frigate/api/
COPY alien-vision-objects.html /opt/frigate/web/alien-vision-objects.html
COPY alien-vision-plates.html /opt/frigate/web/alien-vision-plates.html
COPY av_ptz.py /opt/frigate/frigate/ptz/av_ptz.py
COPY patch_ptz.py /tmp/patch_ptz.py
COPY alien-vision-history.html /opt/frigate/web/alien-vision-history.html
COPY alien-vision-cameras.html /opt/frigate/web/alien-vision-cameras.html
COPY alien-vision-settings.html /opt/frigate/web/alien-vision-settings.html
COPY alien-vision-scanner.html /opt/frigate/web/alien-vision-scanner.html
COPY alien-vision-audio.html /opt/frigate/web/alien-vision-audio.html
COPY alien-vision-sd.html /opt/frigate/web/alien-vision-sd.html
COPY av_sd_index.py /opt/frigate/frigate/api/av_sd_index.py
COPY av_sd_transfer.py /opt/frigate/frigate/api/av_sd_transfer.py
COPY av_history_preview.py /opt/frigate/frigate/api/av_history_preview.py
COPY av_audio.py /opt/frigate/frigate/api/av_audio.py
COPY av_native_talk.py /opt/frigate/frigate/api/av_native_talk.py
RUN python3 -m py_compile /opt/frigate/frigate/api/av_native_talk.py
COPY av_talk.py /opt/frigate/frigate/api/av_talk.py
COPY av_voice_stt.py /opt/frigate/frigate/api/av_voice_stt.py
RUN python3 -m py_compile /opt/frigate/frigate/api/av_talk.py /opt/frigate/frigate/api/av_voice_stt.py
COPY av_ptt.py /opt/frigate/frigate/api/av_ptt.py
COPY av_camera_profiles.py av_monitor.py av_record_worker.py av_osd.py av_camera_manager.py av_device_settings.py av_camera_scanner.py av_camera_preview.py /opt/frigate/frigate/api/
COPY patch_record_worker.py /tmp/patch_record_worker.py
COPY av_ptz_info.py /opt/frigate/frigate/api/av_ptz_info.py
COPY av_review_gate.py /opt/frigate/frigate/review/av_review_gate.py
COPY patch_system_stability.py /tmp/patch_system_stability.py
RUN python3 /tmp/patch_system_stability.py && rm /tmp/patch_system_stability.py \
    && python3 -m py_compile /opt/frigate/frigate/api/media.py /opt/frigate/frigate/api/av_ptz_info.py /opt/frigate/frigate/review/maintainer.py /opt/frigate/frigate/review/av_review_gate.py /opt/frigate/frigate/events/audio.py /opt/frigate/frigate/ptz/onvif.py \
    && bash -n /etc/s6-overlay/s6-rc.d/go2rtc-log/run
COPY patch_hass_compat.py /tmp/patch_hass_compat.py
RUN python3 /tmp/patch_hass_compat.py && rm /tmp/patch_hass_compat.py \
    && python3 -m py_compile /opt/frigate/frigate/api/review.py /opt/frigate/frigate/api/defs/query/review_query_parameters.py
COPY av_performance.py /opt/frigate/frigate/api/av_performance.py
COPY av_stream_probe.py /opt/frigate/frigate/api/av_stream_probe.py
RUN test -x /usr/local/go2rtc/bin/go2rtc && python3 -m py_compile /opt/frigate/frigate/api/av_stream_probe.py
COPY av_nexo_health.py /opt/frigate/frigate/api/av_nexo_health.py
COPY patch_nexo_health.py /tmp/patch_nexo_health.py
COPY alien-vision-agents.html /opt/frigate/web/alien-vision-agents.html
COPY alien-vision-performance.html /opt/frigate/web/alien-vision-performance.html
COPY av-stability.js /opt/frigate/web/assets/av-stability-0142.js
COPY import_endpoint.py /tmp/av_import_endpoint.py
COPY alien-vision-import.html /opt/frigate/web/alien-vision-import.html
COPY av-entrypoint.sh /usr/local/bin/av-entrypoint.sh
COPY av_seed_sounds.py /opt/frigate/av_seed_sounds.py
COPY SOUNDS.md /opt/frigate/av-sound-credits.md
RUN python3 /opt/frigate/av_seed_sounds.py build
COPY restrict_import.py /tmp/restrict_import.py
COPY av-sidebar.js /opt/frigate/web/assets/av-sidebar-0189.js
RUN if [ "$AV_STANDALONE" = 1 ]; then sed -i 's/const avStandalone = false;/const avStandalone = true;/' /opt/frigate/web/assets/av-sidebar-0189.js; fi
COPY av-theme.js /opt/frigate/web/assets/av-theme-0167.js
COPY av-theme.css /opt/frigate/web/assets/av-theme-0167.css
COPY av-native-tokens.css /opt/frigate/web/assets/av-native-tokens-0167.css
COPY unify_ui.py /tmp/unify_ui.py
COPY alien-vision.svg /opt/frigate/web/alien-vision.svg
COPY brand_frontend.py /tmp/brand_frontend.py
COPY av-aspect.js /opt/frigate/web/assets/av-aspect-0141.js
COPY patch_history_bundle.py /tmp/patch_history_bundle.py
RUN python3 /tmp/patch_history_bundle.py && rm /tmp/patch_history_bundle.py
COPY patch_pt_locale.py pt_pt_overrides.json /tmp/
RUN test -f /opt/frigate/frigate/api/app.py && grep -q 'def _restricted_go2rtc_response' /opt/frigate/frigate/api/app.py \
    && printf '\n\n' >> /opt/frigate/frigate/api/app.py \
    && cat /tmp/av_import_endpoint.py >> /opt/frigate/frigate/api/app.py \
    && python3 /tmp/patch_ptz.py \
    && python3 -m py_compile /opt/frigate/frigate/comms/dispatcher.py /opt/frigate/frigate/ptz/av_ptz.py \
    && rm /tmp/patch_ptz.py \
    && python3 /tmp/patch_record_worker.py \
    && rm /tmp/patch_record_worker.py \
    && python3 -m py_compile /opt/frigate/frigate/api/av_monitor.py /opt/frigate/frigate/api/av_osd.py /opt/frigate/frigate/api/av_camera_manager.py /opt/frigate/frigate/api/av_camera_scanner.py /opt/frigate/frigate/api/av_camera_preview.py /opt/frigate/frigate/api/av_audio.py /opt/frigate/frigate/api/av_talk.py /opt/frigate/frigate/api/av_ptt.py /opt/frigate/frigate/api/av_sd_index.py /opt/frigate/frigate/api/av_record_worker.py /opt/frigate/frigate/api/record.py /opt/frigate/frigate/api/media.py \
    && python3 /tmp/patch_nexo_health.py \
    && python3 -m py_compile /opt/frigate/frigate/stats/emitter.py /opt/frigate/frigate/api/av_nexo_health.py \
    && rm /tmp/patch_nexo_health.py \
    && python3 /tmp/restrict_import.py \
    && rm /tmp/restrict_import.py \
    && python3 -m py_compile /opt/frigate/frigate/api/app.py /opt/frigate/frigate/api/av_import.py /opt/frigate/frigate/api/av_performance.py /opt/frigate/frigate/api/av_agent_registry.py /opt/frigate/frigate/api/av_dispatch.py /opt/frigate/frigate/api/av_plates.py /opt/frigate/frigate/api/av_lights.py /opt/frigate/frigate/api/av_objects.py /opt/frigate/frigate/api/av_patrol.py \
    && rm /tmp/av_import_endpoint.py \
    && python3 /tmp/brand_frontend.py \
    && rm /tmp/brand_frontend.py \
    && python3 /tmp/patch_pt_locale.py \
    && rm /tmp/patch_pt_locale.py /tmp/pt_pt_overrides.json \
    && chmod 0755 /usr/local/bin/av-entrypoint.sh
RUN if [ "$AV_STANDALONE" = 1 ]; then sed -i 's/const avStandalone = false;/const avStandalone = true;/' /opt/frigate/web/alien-vision-settings.html /opt/frigate/web/alien-vision-cameras.html /opt/frigate/web/alien-vision-scanner.html; fi
RUN python3 /tmp/unify_ui.py && rm /tmp/unify_ui.py
COPY test_ingress_image.py /tmp/test_ingress_image.py
RUN python3 /tmp/test_ingress_image.py && rm /tmp/test_ingress_image.py
COPY test_record_worker_image.py /tmp/test_record_worker_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_record_worker_image.py && rm /tmp/test_record_worker_image.py
COPY test_hass_compat_image.py /tmp/test_hass_compat_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_hass_compat_image.py && rm /tmp/test_hass_compat_image.py
COPY patch_ffmpeg_guard.py /tmp/patch_ffmpeg_guard.py
RUN python3 /tmp/patch_ffmpeg_guard.py && rm /tmp/patch_ffmpeg_guard.py \
    && python3 -m py_compile /opt/frigate/frigate/video/ffmpeg.py /opt/frigate/frigate/events/audio.py /opt/frigate/frigate/util/restart_backoff.py
COPY patch_capture_recovery.py /tmp/patch_capture_recovery.py
RUN python3 /tmp/patch_capture_recovery.py && rm /tmp/patch_capture_recovery.py \
    && python3 -m py_compile /opt/frigate/frigate/video/ffmpeg.py
COPY test_capture_recovery_image.py /tmp/test_capture_recovery_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_capture_recovery_image.py && rm /tmp/test_capture_recovery_image.py
COPY test_tapo_preview_image.py /tmp/test_tapo_preview_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_tapo_preview_image.py && rm /tmp/test_tapo_preview_image.py
COPY test_local_parity_image.py /tmp/test_local_parity_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_local_parity_image.py && rm /tmp/test_local_parity_image.py
COPY test_camera_reboot_image.py /tmp/test_camera_reboot_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_camera_reboot_image.py && rm /tmp/test_camera_reboot_image.py
RUN python3 -m py_compile /opt/frigate/frigate/api/av_device_settings.py /opt/frigate/frigate/api/av_ha_camera_controls.py
COPY test_device_settings.py test_ha_camera_controls.py /tmp/
RUN PYTHONPATH=/opt/frigate/frigate/api python3 /tmp/test_device_settings.py && PYTHONPATH=/opt/frigate/frigate/api python3 /tmp/test_ha_camera_controls.py && rm /tmp/test_device_settings.py /tmp/test_ha_camera_controls.py
COPY test_osd_stream.py /tmp/test_osd_stream.py
RUN PYTHONPATH=/opt/frigate/frigate/api AV_TEST_FFMPEG="$(python3 /usr/local/ffmpeg/get_ffmpeg_path.py)" python3 /tmp/test_osd_stream.py && rm /tmp/test_osd_stream.py
COPY test_face_hd_image.py /tmp/test_face_hd_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_face_hd_image.py && rm /tmp/test_face_hd_image.py
COPY test_tapo_enroll_image.py /tmp/test_tapo_enroll_image.py
RUN PYTHONPATH=/opt/frigate python3 /tmp/test_tapo_enroll_image.py && rm /tmp/test_tapo_enroll_image.py
COPY av_hive_telemetry.py /opt/frigate/frigate/api/av_hive_telemetry.py
COPY patch_hive_telemetry.py test_hive_telemetry.py /tmp/
RUN python3 /tmp/patch_hive_telemetry.py && python3 -m py_compile /opt/frigate/frigate/stats/emitter.py /opt/frigate/frigate/comms/mqtt.py /opt/frigate/frigate/api/av_hive_telemetry.py \
    && PYTHONPATH=/opt/frigate/frigate/api:/tmp python3 /tmp/test_hive_telemetry.py && rm /tmp/patch_hive_telemetry.py /tmp/test_hive_telemetry.py
ENTRYPOINT ["/usr/local/bin/av-entrypoint.sh"]
