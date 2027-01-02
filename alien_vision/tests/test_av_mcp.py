"""MCP diagnostic contract, privacy projection and explicit opt-in regressions."""
import json
import os
import runpy
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_mcp as m


class TestMcp(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"settings.json"
        p=patch.object(m,"PATH",self.path)
        p.start()
        self.addCleanup(p.stop)
        self.camera=N(enabled=True,detect=N(enabled=True,width=640,height=720,fps=5),
                      objects=N(track=["car","person"],filters={"car":N(min_area=5000,max_area=100000,min_score=.5,threshold=.8)}),
                      face_recognition=N(enabled=True),rtsp="rtsp://secret:password@example.invalid")
        self.config=N(cameras={"Norte":self.camera},detectors={"coral":N(type="edgetpu")},
                      face_recognition=N(enabled=True),lpr=N(enabled=True))
        self.stats={"service":{"last_updated":time.time(),"version":"0.18.3","uptime":20},
                    "cameras":{"Norte":{"camera_fps":5,"process_fps":5,"detection_fps":1,"skipped_fps":0,"url":"secret"}},
                    "detectors":{"coral":{"inference_speed":12,"token":"secret"}}}

    def call(self,name):
        return m.diagnostics(name,self.config,self.stats,
              registry=lambda:{"processing_mode":"B","servers":[{"key_configured":True,"token":"secret","ip":"192.168.1.9"}]},
              dispatch=lambda:{"enabled":True,"standalone_confirmed":True,"cameras":["Norte"],"server":"192.168.1.9"},
              update=lambda:{"available":True,"pending":True,"pending_age_s":240,"nonce":"secret","message":"secret"})

    def test_update_failure_status_allowlist(self):
        def read(code,rollback):
            return m.diagnostics("vision_update_status",self.config,self.stats,
                                 update=lambda:{"failure_code":code,"rollback_status":rollback,
                                                "message":"secret","nonce":"secret"})
        d=read("apply_installer","unconfirmed")
        self.assertEqual(d["failure_code"],"apply_installer")
        self.assertEqual(d["rollback_status"],"unconfirmed")
        self.assertNotIn("secret",json.dumps(d))
        d=read("secret","restored")
        self.assertIsNone(d["failure_code"])
        self.assertIsNone(d["rollback_status"])

    def test_system_health_is_bounded_and_fresh(self):
        self.stats["cpu_usages"]={"frigate.full_system":{"cpu":"24.5","mem":"60.1","cmd":"secret"},
                                 "123":{"cpu":"99","cmd":"secret"}}
        self.stats["service"]["storage"]={"/media/frigate/recordings":{"total":1000,"used":300,"free":700,"path":"secret"},
                                          "/private/secret":{"total":123}}
        self.stats["gpu_usages"]={"secret-device":{"vendor":"intel","gpu":"17.5%","mem":"","extra":"secret"}}
        result=self.call("vision_system_health")
        self.assertEqual(result["cpu_percent"],24.5)
        self.assertEqual(result["memory_percent"],60.1)
        self.assertEqual(result["storage"]["recordings"]["free_mib"],700)
        self.assertIsNone(result["storage"]["clips"]["free_mib"])
        self.assertEqual(result["gpus"],[{"vendor":"intel","gpu_percent":17.5,"memory_percent":None}])
        self.assertNotIn("secret",json.dumps(result))
        self.stats["service"]["last_updated"]-=900
        result=self.call("vision_system_health")
        self.assertIsNone(result["cpu_percent"])
        self.assertIsNone(result["gpus"])
        self.assertIsNone(result["storage"]["recordings"]["free_mib"])

    def test_recognition_runtime_metrics_not_precision(self):
        self.stats["embeddings"]={"face_recognition_speed":24,"face_recognition":0,
                                  "plate_recognition_speed":38,"plate_recognition":2,
                                  "identity":"secret","plate":"secret"}
        d=self.call("vision_recognition_metrics")
        self.assertEqual(d["face"]["frames_per_second"],0)
        self.assertEqual(d["ocr"]["processing_ms"],38)
        self.assertIsNone(d["ocr"]["plate_detector_ms"])
        self.assertFalse(d["precision_validated"])
        self.assertIsNone(d["success_rate"])
        self.assertNotIn("secret",json.dumps(d))
        self.stats["service"]["last_updated"]-=900
        self.assertIsNone(self.call("vision_recognition_metrics")["ocr"]["processing_ms"])

    def test_tracking_counts_configuration_without_geometry(self):
        self.camera.zones={"secret-zone":N(distances=["1","2","3","4"],speed_threshold=10),
                           "other":N(distances=["1","0","3","4"],speed_threshold=None)}
        self.camera.record=N(enabled=True)
        d=self.call("vision_tracking_status")
        row=d["cameras"][0]
        self.assertEqual(row["configured_zones"],2)
        self.assertEqual(row["zones_with_four_positive_distances"],1)
        self.assertEqual(row["zones_with_speed_threshold"],1)
        self.assertTrue(row["record_enabled"])
        self.assertFalse(d["speed_calibration_verified"])
        self.assertNotIn("secret",json.dumps(d))
        self.camera.zones=None
        self.assertIsNone(self.call("vision_tracking_status")["cameras"][0]["configured_zones"])

    def test_recording_coverage_merges_intervals_and_protects_privacy(self):
        end=10000
        start=end-3600
        self.camera.record=N(enabled=True)
        def reader(keys,a,b):
            self.assertEqual(keys,["Norte"])
            self.assertEqual((a,b),(start,end))
            return [{"camera":"Norte","start_time":start-10,"end_time":start+100,"path":"secret"},
                    {"camera":"Norte","start_time":start+50,"end_time":start+200},
                    {"camera":"Norte","start_time":end-50,"end_time":end+100}]
        with patch.object(m.time,"time",return_value=end+60):
            result=m.diagnostics("vision_recording_health",self.config,self.stats,recording_intervals=reader)
        d=result["cameras"][0]["retained_coverage"]
        self.assertTrue(result["history"]["available"])
        self.assertEqual(d["segments_sampled"],3)
        self.assertEqual(d["covered_seconds_lower_bound"],250)
        self.assertEqual(d["uncovered_seconds"],3350)
        self.assertFalse(result["history"]["physical_continuity_verified"])
        self.assertNotIn("secret",json.dumps(result))

    def test_recording_policy_distinguishes_continuous_motion_events_and_unknown(self):
        def policy():
            return self.call("vision_recording_health")["cameras"][0]["current_recording_policy"]
        self.assertEqual(policy()["policy"],"unknown")
        self.camera.record=N(enabled=True,continuous=N(days=1),motion=N(days=0),
                             detections=N(retain=N(days=10,mode="motion")),
                             alerts=N(retain=N(days=10,mode="all")))
        self.assertEqual(policy()["policy"],"continuous")
        self.assertTrue(policy()["continuous_retention_covers_sample_window"])
        self.camera.record.continuous.days=.01
        self.assertFalse(policy()["continuous_retention_covers_sample_window"])
        self.camera.record.continuous.days=0
        self.assertEqual(policy()["policy"],"events")
        self.assertFalse(policy()["continuous_retention_covers_sample_window"])
        self.camera.record.motion.days=2
        self.assertEqual(policy()["policy"],"motion_and_events")
        self.camera.record.enabled=False
        self.assertEqual(policy()["policy"],"disabled")
        self.camera.record.enabled=True
        self.camera.record.continuous.days=float("nan")
        self.assertEqual(policy()["policy"],"unknown")
        self.assertIsNone(policy()["continuous_retention_covers_sample_window"])
        self.camera.record.alerts.retain.mode="secret"
        self.assertNotIn("secret",json.dumps(policy()))
        self.assertEqual(policy()["scope"],"current_config_only")

    def test_recording_coverage_empty_missing_partial_and_invalid(self):
        def read(reader):
            return m.recording_coverage(["Norte","Sul"],reader,10000)
        scope,counts=read(lambda *args:[])
        self.assertTrue(scope["available"])
        self.assertEqual(counts["Sul"]["covered_seconds_lower_bound"],0)
        self.assertEqual(counts["Sul"]["uncovered_seconds"],3600)
        scope,counts=read(None)
        self.assertFalse(scope["available"])
        self.assertEqual(counts,{})
        row={"camera":"Norte","start_time":7000,"end_time":7010}
        with patch.object(m,"MAX_RECORDING_ROWS",1):
            scope,counts=read(lambda *args:[row,row])
            self.assertTrue(scope["limited"])
            self.assertEqual(counts["Norte"]["covered_seconds_lower_bound"],10)
            self.assertIsNone(counts["Sul"]["uncovered_seconds"])
            self.assertFalse(counts["Sul"]["complete_within_retained_scope"])
        for bad in ({"camera":"Norte","start_time":7000,"end_time":float("nan")},
                    {"camera":"other","start_time":7000,"end_time":7010}):
            scope,counts=read(lambda *args:[bad])
            self.assertFalse(scope["available"])
            self.assertEqual(counts,{})
        def fail(*args):
            raise OSError("secret")
        self.assertFalse(read(fail)[0]["available"])

    def test_enable_is_explicit_and_fail_closed(self):
        self.assertFalse(m.enabled())
        for body in ({},{"enabled":True},{"enabled":True,"confirmed":False},{"enabled":1,"confirmed":True},{"enabled":True,"confirmed":True,"scope":"write"}):
            with self.assertRaises(ValueError): m.save_settings(body)
        self.assertFalse(m.enabled())
        m.save_settings({"enabled":True,"confirmed":True})
        self.assertTrue(m.enabled())
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        m.save_settings({"enabled":False,"confirmed":True})
        self.assertFalse(m.enabled())
        self.path.write_text("invalid")
        self.assertFalse(m.enabled())

    def test_symlink_is_not_followed(self):
        other=self.path.with_name("other")
        other.write_text('{"enabled":true}')
        self.path.symlink_to(other)
        self.assertFalse(m.enabled())
        m.save_settings({"enabled":False,"confirmed":True})
        self.assertEqual(other.read_text(),'{"enabled":true}')

    def test_dedicated_key_lifecycle_and_exact_scope(self):
        with self.assertRaises(ValueError):
            m.rotate_key({"confirmed":True})
        m.save_settings({"enabled":True,"confirmed":True})
        with self.assertRaises(ValueError):
            m.rotate_key({"confirmed":False})
        issued=m.rotate_key({"confirmed":True})
        token=issued["key"]
        auth="Bearer "+token
        self.assertTrue(issued["key_active"])
        self.assertNotIn(token,self.path.read_text())
        self.assertNotIn("key",m.settings())
        self.assertNotIn("digest",m.settings())
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        for method in ("GET","POST"):
            self.assertTrue(m.key_authorized(auth,m.KEY_URL,method))
        for url in ("/api/config","/api/alien-vision/mcp/settings",
                    "/api/alien-vision/mcp/key","/api/alien-vision/mcp/",
                    "/api/alien-vision/mcp?other=1","/api/alien-vision/mcp/../update",
                    "/clips/faces/train/example.webp",None):
            self.assertFalse(m.key_authorized(auth,url,"POST"))
        self.assertFalse(m.key_authorized(auth,m.KEY_URL,"PUT"))
        self.assertFalse(m.key_authorized("Bearer avmcp_"+"x"*43,m.KEY_URL,"POST"))
        with patch.object(m.time,"time",return_value=issued["key_expires_at"]):
            self.assertFalse(m.key_authorized(auth,m.KEY_URL,"POST"))
            self.assertFalse(m.settings()["key_active"])
        new=m.rotate_key({"confirmed":True})["key"]
        self.assertFalse(m.key_authorized(auth,m.KEY_URL,"POST"))
        self.assertTrue(m.key_authorized("Bearer "+new,m.KEY_URL,"POST"))
        m.save_settings({"enabled":False,"confirmed":True})
        m.save_settings({"enabled":True,"confirmed":True})
        self.assertFalse(m.key_authorized("Bearer "+new,m.KEY_URL,"POST"))

    def test_key_expiry_choices_preserve_existing_record_and_reject_bad_inputs(self):
        m.save_settings({"enabled":True,"confirmed":True})
        with patch.object(m.time,"time",return_value=1800000000):
            initial=m.rotate_key({"confirmed":True})
            self.assertEqual(initial["key_expires_at"],1800000000+7*86400)
            self.assertEqual(initial["key_ttl_days_choices"],[7,30,90,365])
            snapshot=self.path.read_bytes()
            for days in (0,-1,8,366,True,30.0,"30",None):
                with self.assertRaises(ValueError):
                    m.rotate_key({"confirmed":True,"ttl_days":days})
                self.assertEqual(self.path.read_bytes(),snapshot)
            for days in (7,30,90,365):
                old=initial["key"]
                initial=m.rotate_key({"confirmed":True,"ttl_days":days})
                self.assertEqual(initial["key_expires_at"],1800000000+days*86400)
                self.assertEqual(m.settings()["key_remaining_seconds"],days*86400)
                self.assertFalse(m.key_authorized("Bearer "+old,m.KEY_URL,"POST"))
                self.assertTrue(m.key_authorized("Bearer "+initial["key"],m.KEY_URL,"POST"))
                self.assertNotIn(initial["key"],self.path.read_text())
                self.assertEqual(set(json.loads(self.path.read_text())),{"enabled","digest","expires_at"})
        with patch.object(m.time,"time",return_value=initial["key_expires_at"]):
            self.assertFalse(m.settings()["key_active"])
            self.assertEqual(m.settings()["key_remaining_seconds"],0)

    def test_malformed_key_record_fails_closed(self):
        for record in ({"enabled":1},{"enabled":True,"digest":"bad","expires_at":9999999999},
                       {"enabled":True,"digest":"a"*64,"expires_at":True}):
            self.path.write_text(json.dumps(record))
            self.assertFalse(m.enabled())
            self.assertFalse(m.settings()["key_active"])

    def test_nginx_exact_linux_routes_retain_tls_and_authentication(self):
        root=Path(__file__).resolve().parents[2]
        original=(root/"docker/main/rootfs/usr/local/nginx/conf/nginx.conf").read_text()
        patch_script=root/"alien_vision/restrict_import.py"
        nginx=Path(self.tmp.name)/"nginx.conf"
        for standalone in ("1","0"):
            nginx.write_text(original)
            with patch("pathlib.Path",return_value=nginx),patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":standalone}):
                runpy.run_path(str(patch_script))
            result=nginx.read_text()
            for endpoint,limit in (("mcp","16k"),("mcp/settings","4k"),("mcp/key","4k")):
                exact="location = /api/alien-vision/"+endpoint+" {"
                if standalone=="0":
                    self.assertNotIn(exact,result)
                    continue
                self.assertEqual(result.count(exact),1)
                # End at the location closing brace, not the inner if block.
                block=result.split(exact,1)[1].split(chr(10)+"        }",1)[0]
                self.assertIn('if ($server_port != 8971) { return 403; }',block)
                self.assertIn('if ($scheme != https) { return 403; }',block)
                self.assertIn("include auth_request.conf;",block)
                self.assertIn("client_max_body_size "+limit+";",block)
                self.assertIn("proxy_pass http://frigate_api/alien-vision/"+endpoint+";",block)
                self.assertIn("include proxy.conf;",block)
                self.assertNotIn("auth_request off",block)
            if standalone=="1":
                self.assertIn("location ^~ /api/alien-vision/ { return 403; }",result)

    def test_diagnostics_are_allowlisted(self):
        for name in m.TOOLS:
            value=json.dumps(self.call(name))
            for forbidden in ("secret","password","rtsp://","192.168.1.9","nonce","token"):
                self.assertNotIn(forbidden,value)
        self.assertEqual(self.call("vision_detection_settings")["cameras"][0]["filters"]["car"]["min_area"],5000)
        self.assertEqual(self.call("vision_cameras")["cameras"][0]["camera_fps"],5)
        self.assertEqual(self.call("vision_update_status")["pending_age_s"],240)
        self.assertFalse(self.call("vision_nexo_status")["connection_tested"])
        self.assertFalse(self.call("vision_faces_status")["remote_face_available"])

    def test_nexo_and_ocr_unknown_are_not_zero_or_disabled(self):
        def run(name, registry=None, dispatch=None):
            return m.diagnostics(name,self.config,self.stats,registry=registry,dispatch=dispatch)
        def fail():
            raise OSError("private endpoint")
        for reader in (None,fail,lambda:{"servers":None},lambda:{"servers":[None]}):
            result=run("vision_nexo_status",reader)
            self.assertIsNone(result["registered"])
            self.assertIsNone(result["keys_configured"])
            self.assertFalse(result["registry_available"])
            self.assertNotIn("private endpoint",json.dumps(result))
        empty=run("vision_nexo_status",lambda:{"servers":[]})
        self.assertEqual(empty["registered"],0)
        self.assertEqual(empty["keys_configured"],0)
        self.assertIsNone(run("vision_nexo_status",lambda:{"servers":[{}]})["keys_configured"])
        self.assertIsNone(run("vision_ocr_status",fail,fail)["dispatch_enabled"])
        self.assertIsNone(run("vision_ocr_status",lambda:{"processing_mode":"B"},
                              lambda:{"enabled":True})["dispatch_enabled"])
        off=run("vision_ocr_status",lambda:{"processing_mode":"B"},lambda:{"enabled":False})
        self.assertIs(off["dispatch_enabled"],False)
        self.assertIsNone(off["remote_dispatch_enabled"])
        on=self.call("vision_ocr_status")
        self.assertIs(on["dispatch_enabled"],True)
        self.assertIs(on["standalone_confirmed"],True)
        self.assertFalse(on["connection_tested"])
        self.assertFalse(on["delivery_verified"])
        self.assertIsNone(on["remote_dispatch_enabled"])

    def test_remote_probe_projection_does_not_assert_image_delivery(self):
        summary={"eligible":1,"tested":1,"succeeded":1,"ttl_s":300,"oldest_age_s":5,
                 "face":False,"plate":True,"detector":True,"objects":True,
                 "dispatch_enabled":False,"match":True,"secret":"must not leak"}
        reg=lambda:{"servers":[{"key_configured":True}],"_health_probe":summary,"_synthetic_ocr_probe":summary}
        def read(name):
            result=m.diagnostics(name,self.config,self.stats,registry=reg)
            self.assertNotIn("secret",json.dumps(result))
            return result
        status=read("vision_nexo_status")
        self.assertTrue(status["connection_tested"])
        self.assertIs(status["remote_dispatch_enabled"],False)
        self.assertFalse(status["delivery_verified"])
        self.assertFalse(status["face_remote_available"])
        self.assertFalse(read("vision_faces_status")["remote_face_engine_ready"])
        self.assertFalse(read("vision_faces_status")["engine_tested"])
        self.assertTrue(read("vision_ocr_status")["synthetic_ocr_probe"]["match"])
        self.assertFalse(read("vision_ocr_status")["delivery_verified"])
        summary["tested"]=0
        self.assertIsNone(read("vision_nexo_status")["remote_health_probe"])

    def test_vehicle_health_distinguishes_pipeline_states(self):
        def health():
            result=self.call("vision_detection_settings")
            self.assertFalse(result["physical_detection_validated"])
            return result["cameras"][0]["health"]
        row=self.stats["cameras"]["Norte"]
        row.update(camera_fps=5,process_fps=5,detection_fps=0)
        self.assertEqual(health()["state"],"video_ok_no_inference_sample")
        row["detection_fps"]=1
        self.assertEqual(health()["state"],"video_ok_inference_observed")
        row["process_fps"]=1
        self.assertEqual(health()["state"],"processing_below_input")
        row["process_fps"]=0
        self.assertEqual(health()["state"],"no_processing")
        row["camera_fps"]=0
        self.assertEqual(health()["state"],"no_input")
        row.update(camera_fps=2,process_fps=2)
        self.assertEqual(health()["state"],"input_below_target")
        row["detection_enabled"]=False
        self.assertEqual(health()["state"],"runtime_detection_disabled")
        self.stats["service"]["last_updated"]-=900
        self.assertEqual(health()["state"],"stats_unavailable")
        self.assertIsNone(health()["camera_fps"])
        self.camera.detect.enabled=False
        self.assertEqual(health()["state"],"detection_disabled")
        self.camera.detect.enabled=True
        self.camera.objects.track=["person"]
        self.assertEqual(health()["state"],"no_vehicle_classes")
        self.camera.enabled=False
        self.assertEqual(health()["state"],"camera_disabled")

    def test_stream_health_independent_of_vehicle_classes_and_detection(self):
        self.camera.objects.track=["person"]
        self.camera.detect.enabled=False
        row=self.stats["cameras"]["Norte"]
        row.update(camera_fps=5,process_fps=5,skipped_fps=0,stalls_last_hour=126,reconnects_last_hour=0)
        def health():
            result=self.call("vision_camera_health")
            self.assertFalse(result["recording_continuity_verified"])
            self.assertFalse(result["physical_root_cause_verified"])
            return result["cameras"][0]
        self.assertEqual(health()["state"],"recent_interruptions_reported")
        self.assertEqual(health()["stalls_last_hour"],126)
        row.update(camera_fps=6.8,process_fps=5.7,skipped_fps=1.1)
        self.assertEqual(health()["state"],"frames_discarded")
        row.update(camera_fps=0,process_fps=0)
        self.assertEqual(health()["state"],"no_input")
        row.update(camera_fps=5,process_fps=5,skipped_fps=0)
        row.pop("stalls_last_hour")
        row.pop("reconnects_last_hour")
        self.assertIsNone(health()["stalls_last_hour"])
        self.assertFalse(health()["historical_counters_available"])
        self.stats["service"]["last_updated"]-=900
        self.assertEqual(health()["state"],"stats_unavailable")
        self.assertIsNone(health()["camera_fps"])

    def test_watchdog_recovery_evidence_bounded_and_not_a_root_cause(self):
        now=time.time()
        counts=dict.fromkeys(m.RECOVERY_REASONS,0)
        counts["detect_frame_timeout"]=7
        counts["record_process_exit"]=2
        sample={"schema":"av.recovery.audit.v1","started_at":now-100,
                "sample_at":now-1,"camera_enabled":True,"attempts":counts,
                "last_reason":"detect_frame_timeout","last_attempt_at":now-3,
                "secret":"private RTSP credential"}
        self.stats["cameras"]["Norte"]["av_recovery_audit"]=sample
        result=self.call("vision_camera_health")["cameras"][0]["recovery_audit"]
        self.assertTrue(result["available"])
        self.assertEqual(result["total_attempts"],9)
        self.assertEqual(result["last_reason"],"detect_frame_timeout")
        self.assertFalse(result["physical_root_cause_verified"])
        self.assertFalse(result["recovery_success_verified"])
        self.assertNotIn("private",json.dumps(result))
        self.assertFalse(m.recovery_audit({"av_recovery_audit":sample},now+181)["available"])
        sample["last_reason"]="private command"
        self.assertFalse(m.recovery_audit({"av_recovery_audit":sample},now)["available"])
        sample["last_reason"]="detect_frame_timeout"
        counts["detect_frame_timeout"]=True
        self.assertFalse(m.recovery_audit({"av_recovery_audit":sample},now)["available"])

    def test_recovery_rates_grouped_by_pipeline_and_window(self):
        now=1800000000
        counts=dict.fromkeys(m.RECOVERY_REASONS,0)
        counts.update(detect_process_or_reader_exit=22,detect_frame_timeout=3,
                      record_process_exit=23,record_valid_stale=1)
        row={"schema":"av.recovery.audit.v1","started_at":now-1500,
             "sample_at":now,"camera_enabled":True,"attempts":counts,
             "last_reason":"record_process_exit","last_attempt_at":now-30}
        def audit():
            return m.recovery_audit({"av_recovery_audit":row},now)
        data=audit()
        self.assertEqual(data["observation_s"],1500)
        self.assertEqual(data["attempts_per_hour_estimate"],117.6)
        self.assertEqual(data["attempts_by_pipeline"],{"detection":25,"recording":24,"other":0})
        self.assertFalse(data["physical_root_cause_verified"])
        self.assertFalse(data["recovery_success_verified"])
        row.update(started_at=now-40)
        self.assertIsNone(audit()["attempts_per_hour_estimate"])
        row.update(started_at=now-1500,last_reason=None,last_attempt_at=None,
                   attempts=dict.fromkeys(m.RECOVERY_REASONS,0))
        self.assertEqual(audit()["attempts_per_hour_estimate"],0)

    def test_stream_health_partial_and_invalid_counters_are_not_zero(self):
        row=self.stats["cameras"]["Norte"]
        row.update(camera_fps=5,process_fps=5,skipped_fps=0,
                   stalls_last_hour="private RTSP endpoint",reconnects_last_hour=2)
        result=self.call("vision_camera_health")
        health=result["cameras"][0]
        self.assertEqual(health["state"],"recent_interruptions_reported")
        self.assertIsNone(health["stalls_last_hour"])
        self.assertEqual(health["reconnects_last_hour"],2)
        self.assertFalse(health["historical_counters_available"])
        self.assertNotIn("private RTSP endpoint",json.dumps(result))
        row.update(stalls_last_hour=0,reconnects_last_hour=0)
        health=self.call("vision_camera_health")["cameras"][0]
        self.assertTrue(health["historical_counters_available"])
        self.assertEqual(health["state"],"video_observed")
        row.update(camera_fps=5,process_fps=0)
        self.assertEqual(self.call("vision_camera_health")["cameras"][0]["state"],
                         "no_processing")

    def test_ocr_scan_is_bounded_and_no_evidence_is_not_zero(self):
        scan = dict(mode="B",time=90,eligible_by_camera={"private":4},
                    unavailable_cameras=["second"],ready_to_attempt=1)
        cfg = dict(_scan=scan,_worker_state="ready",cameras=["private","second"])
        data = m.ocr_scan(cfg,"B",True,100)
        self.assertEqual((data["eligible"],data["ready_to_attempt"]),(4,1))
        self.assertTrue(data["partial"])
        self.assertNotIn("private",json.dumps(data))
        self.assertIsNone(m.ocr_scan(cfg,"B",True,125)["eligible"])
        self.assertIsNone(m.ocr_scan(cfg,"A",True,100)["eligible"])
        self.assertIsNone(m.ocr_scan(cfg,"B",False,100)["eligible"])
        scan.update(eligible_by_camera={},unavailable_cameras=cfg["cameras"],ready_to_attempt=0)
        data = m.ocr_scan(cfg,"B",True,100)
        self.assertIsNone(data["eligible"])
        self.assertEqual(data["unavailable_cameras"],2)
        scan.update(eligible_by_camera={"private":0,"second":0},unavailable_cameras=[])
        self.assertEqual(m.ocr_scan(cfg,"B",True,100)["eligible"],0)

    def test_stream_state_visible_without_vehicle_classes(self):
        self.camera.objects.track = ["person"]
        self.stats["cameras"]["Norte"].update(camera_fps=6.0, process_fps=3.0,
            skipped_fps=3.0, stalls_last_hour=8, reconnects_last_hour=3)
        diagnostics = self.call("vision_detection_settings")["cameras"][0]
        self.assertEqual(diagnostics["health"]["state"], "no_vehicle_classes")
        self.assertEqual(diagnostics["stream"]["state"], "processing_below_input")
        self.assertEqual(diagnostics["stream"]["stalls_last_hour"], 8)
        self.assertEqual(diagnostics["stream"], self.call("vision_cameras")["cameras"][0]["stream"])
        self.stats["service"]["last_updated"] -= 900
        self.assertIsNone(self.call("vision_cameras")["cameras"][0]["stream"]["stalls_last_hour"])

    def test_vehicle_aliases_match_retained_scope(self):
        self.camera.objects.track = ["van", "bike", "vehicle"]
        self.camera.objects.filters["van"] = self.camera.objects.filters["car"]
        row = self.call("vision_detection_settings")["cameras"][0]
        self.assertEqual(set(row["tracked_vehicle_classes"]), {"van", "bike", "vehicle"})
        self.assertEqual(row["filters"]["van"]["min_area"], 5000)

    def test_detection_assessment_prioritizes_video_and_never_tunes(self):
        row={"detect_enabled":True,"tracked_vehicle_classes":["car","bus"],
             "health":{"stats_fresh":True},"stream":{"state":"video_observed"},
             "native_filter_audit":{"available":True,"detection_enabled":True,"regions":100,
               "classes":{"car":{"candidates":20,"accepted":4,"min_area":16},
                          "bus":{"candidates":0,"accepted":0}}}}
        summary=m.detection_assessment(row)
        self.assertEqual(summary["state"],"class_evidence_available")
        self.assertEqual(summary["classes"][0]["dominant_rejection"],"min_area")
        self.assertEqual(summary["classes"][1]["state"],"no_candidates")
        self.assertFalse(summary["automatic_changes"])
        self.assertFalse(summary["physical_recall_validated"])
        row["native_filter_audit"]["classes"]["car"]={"candidates":20,"accepted":10,"min_area":10}
        self.assertEqual(m.detection_assessment(row)["classes"][0]["state"],"inspect_tracking")
        self.assertIsNone(m.detection_assessment(row)["classes"][0]["dominant_rejection"])
        row["native_filter_audit"]["classes"]["car"]={"candidates":3,"accepted":0,"min_area":3}
        self.assertEqual(m.detection_assessment(row)["classes"][0]["state"],"small_sample")
        row["native_filter_audit"]["regions"]=0
        self.assertEqual(m.detection_assessment(row)["state"],"no_regions")
        row["stream"]["state"]="no_input"
        self.assertEqual(m.detection_assessment(row)["state"],"inspect_stream")
        row["detect_enabled"]=False
        self.assertEqual(m.detection_assessment(row)["state"],"detection_disabled")

    def test_native_filter_audit_privacy_freshness_and_scope(self):
        now=time.time()
        classes={name:{reason:0 for reason in m.AUDIT_REASONS} for name in m.HISTORY_CLASSES}
        classes["car"]["min_area"]=12
        classes["car"]["accepted"]=3
        row={"schema":"av.detection.audit.v1","started_at":now-60,"sample_at":now-1,
             "last_frame_at":now-2,"last_region_at":now-3,"frames":60,"frames_with_regions":20,
             "regions":25,"detection_enabled":True,"classes":classes,"secret":"no exposure"}
        self.stats["cameras"]["Norte"]["av_detection_audit"]=row
        a=self.call("vision_detection_settings")["cameras"][0]["native_filter_audit"]
        self.assertTrue(a["available"])
        self.assertEqual(a["classes"]["car"]["candidates"],15)
        self.assertFalse(a["unique_objects"])
        self.assertFalse(a["physical_recall_validated"])
        self.assertNotIn("secret",json.dumps(a))
        self.assertFalse(m.detection_audit({"av_detection_audit":row},now+181)["available"])
        classes["car"]["accepted"]=True
        self.assertFalse(m.detection_audit({"av_detection_audit":row},now)["available"])
        self.assertFalse(m.detection_audit({},now)["available"])

    def test_area_fractions_use_detection_resolution_only(self):
        self.assertAlmostEqual(m.area_fraction(5000,640,720),5000/(640*720),places=7)
        self.assertEqual(m.area_fraction(.25,None,None),.25)
        self.assertIsNone(m.area_fraction(5000,None,None))
        self.assertIsNone(m.area_fraction(-1,640,720))
        self.assertIsNone(m.area_fraction(float("nan"),640,720))

    def test_retained_vehicle_history_is_aggregate_and_bounded(self):
        def reader(cameras,start,end):
            self.assertEqual(cameras,["Norte"])
            self.assertEqual(end-start,86400)
            return [{"camera":"Norte","label":"car","has_snapshot":True,"has_clip":False,
                     "id":"not-exposed","sub_label":"private-plate"},
                    {"camera":"Norte","label":"van","has_snapshot":False,"has_clip":True}]
        result=m.diagnostics("vision_detection_settings",self.config,self.stats,vehicle_events=reader)
        history=result["vehicle_history"]
        self.assertTrue(history["available"])
        self.assertFalse(history["limited"])
        self.assertFalse(history["physical_passage_count"])
        self.assertFalse(history["sentinel_delivery_verified"])
        self.assertEqual(result["cameras"][0]["retained_vehicle_events"],
                         {"events":2,"with_snapshot":1,"with_clip":1,"by_class":{"car":1,"van":1},
                          "complete_within_retained_scope":True})
        self.assertNotIn("private-plate",json.dumps(result))
        self.assertNotIn("not-exposed",json.dumps(result))
        with patch.object(m,"MAX_VEHICLE_EVENTS",1):
            partial=m.diagnostics("vision_detection_settings",self.config,self.stats,vehicle_events=reader)
            self.assertTrue(partial["vehicle_history"]["limited"])
            self.assertFalse(partial["cameras"][0]["retained_vehicle_events"]["complete_within_retained_scope"])

    def test_vehicle_history_zero_is_not_unavailable(self):
        def run(reader):
            return m.diagnostics("vision_detection_settings",self.config,self.stats,vehicle_events=reader)
        empty=run(lambda *args:[])
        self.assertTrue(empty["vehicle_history"]["available"])
        self.assertEqual(empty["cameras"][0]["retained_vehicle_events"]["events"],0)
        def fail(*args):
            raise OSError("private path")
        for reader in (None,fail,lambda *args:[{"camera":"Norte","label":"person","has_snapshot":True,"has_clip":True}],
                       lambda *args:[{"camera":"Norte","label":"car","has_snapshot":None,"has_clip":True}]):
            result=run(reader)
            self.assertFalse(result["vehicle_history"]["available"])
            self.assertIsNone(result["cameras"][0]["retained_vehicle_events"])
            self.assertNotIn("private path",json.dumps(result))

    def test_malformed_stats_sections_do_not_hide_camera_diagnostics(self):
        for bad in ([], "private endpoint", 123, {"Norte":"private endpoint"}):
            self.stats["cameras"]=bad
            self.stats["detectors"]=bad
            cameras=self.call("vision_cameras")
            self.assertIsNone(cameras["cameras"][0]["camera_fps"])
            self.assertEqual(self.call("vision_camera_health")["cameras"][0]["state"],
                             "stats_unavailable")
            self.assertEqual(self.call("vision_detection_settings")["cameras"][0]["health"]["state"],
                             "stats_unavailable")
            engines=self.call("vision_engines")
            self.assertIsNone(engines["detectors"][0]["inference_ms"])
            self.assertNotIn("private endpoint",json.dumps(cameras))
        self.stats["detectors"]={"coral":"private endpoint"}
        self.assertIsNone(self.call("vision_engines")["detectors"][0]["inference_ms"])

    def test_stale_stats_are_not_current(self):
        self.stats["service"]["last_updated"]-=900
        row=self.call("vision_cameras")
        self.assertFalse(row["stats_fresh"])
        self.assertIsNone(row["cameras"][0]["camera_fps"])
        self.assertIsNone(self.call("vision_engines")["detectors"][0]["inference_ms"])

    def test_protocol_and_rejected_writes(self):
        def rpc(method,params=None):
            return m.rpc({"jsonrpc":"2.0","id":1,"method":method,"params":params or {}},self.call)
        self.assertEqual(rpc("initialize",{"protocolVersion":"2025-11-25"})["result"]["protocolVersion"],"2025-11-25")
        self.assertEqual(len(rpc("tools/list")["result"]["tools"]),13)
        self.assertTrue({"vision_camera_health","vision_system_health","vision_recognition_metrics","vision_tracking_status","vision_recording_health"} <= {tool["name"] for tool in rpc("tools/list")["result"]["tools"]})
        out=rpc("tools/call",{"name":"vision_cameras","arguments":{}})
        self.assertFalse(out["result"]["isError"])
        self.assertIn("error",rpc("tools/call",{"name":"vision_config_apply"}))
        self.assertIn("error",rpc("tools/call",{"name":"vision_cameras","arguments":{"url":"https://example.invalid"}}))
        self.assertIn("error",rpc("tools/call",{"name":["vision_cameras"]}))
        self.assertIsNone(m.rpc({"jsonrpc":"2.0","method":"notifications/initialized"},self.call))
        self.assertIn("error",m.rpc([],self.call))

    def test_errors_do_not_expose_exception_details(self):
        def fail(name):
            raise RuntimeError("secret token")
        data=m.rpc({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"vision_status"}},fail)
        self.assertTrue(data["result"]["isError"])
        self.assertNotIn("secret",json.dumps(data))

if __name__=="__main__":
    unittest.main()
