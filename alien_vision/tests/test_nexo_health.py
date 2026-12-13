import sys
import json
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_nexo_health as n
import patch_nexo_health as p

class NexoHealthTests(unittest.TestCase):
    def test_whitelist(self):
        d=n.envelope({"sample_timestamp":123,"cameras":{"cam":{"camera_fps":5,"url":"secret"},"bad/path":{"camera_fps":5}},"detectors":{"coral":{"inference_speed":8}},"system":{"cpu_percent":float("nan")},"storage":{"free":22,"path":"secret"},"schedule":{"mount":"private","armed":True,"enabled":True,"last_result":{"state":"partial","reason":"secret"}},"nas_mounts":[{"name":"private","source":"secret"}]},60)
        self.assertEqual(d["cameras"]["cam"]["camera_fps"],5)
        self.assertTrue(d["nas"]["mounted"])
        self.assertEqual(d["nas"]["last_result"],"partial")
        self.assertEqual(d["detectors"]["coral"]["inference_speed"],8)
        self.assertIsNone(d["system"]["cpu_percent"])
        data=json.dumps(d,allow_nan=False)
        for word in ("secret","private","bad/path"):
            self.assertNotIn(word,data)
    def test_gpu_and_neural(self):
        import tempfile,time
        self.assertEqual(n.gpu_metrics({"gpu_usages":{"intel-gpu":{"gpu":"37.2%","mem":"","url":"secret"}}}),{"intel-gpu":{"gpu_percent":37.2,"memory_percent":None,"temperature_c":None,"decode_percent":None,"encode_percent":None}})
        with tempfile.TemporaryDirectory() as tmp,patch.object(n,"NEURAL",Path(tmp)/"live.json"):
            row={"camera":"cam","model":"intel","device":"GPU","state":"complete","updated_at":time.time(),"metrics":{"actual_fps":5,"rss_mib":100,"objects":[{"private":"secret"}]},"target_fps":5}
            n.NEURAL.write_text(json.dumps(row))
            self.assertEqual(n.neural_metrics()["metrics"]["actual_fps"],5)
            self.assertNotIn("secret",json.dumps(n.neural_metrics()))
            row["updated_at"]-=200;n.NEURAL.write_text(json.dumps(row))
            self.assertIsNone(n.neural_metrics())
    def test_intel_gpu_without_camera_hwaccel(self):
        import os,sys
        from types import SimpleNamespace as NS,ModuleType
        from unittest.mock import Mock
        services=ModuleType("frigate.util.services")
        collector=Mock(return_value={"0000:00:02.0":{"name":"Intel(R) UHD Graphics 620","vendor":"intel","gpu":"37.5%","mem":"-%","dec":"8.0%"}})
        services.get_intel_gpu_stats=collector
        cfg=NS(telemetry=NS(stats=NS(intel_gpu_stats=True,intel_gpu_device=None)))
        with patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.dict(sys.modules,{"frigate.util.services":services}),patch.object(n,"intel_present",return_value=True),patch.object(n,"LAST_INTEL_FAILURE",None):
            data={}
            n.augment_intel_gpu(cfg,data)
            self.assertEqual(n.gpu_metrics(data)["Intel(R) UHD Graphics 620"]["gpu_percent"],37.5)
            self.assertEqual(n.gpu_metrics(data)["Intel(R) UHD Graphics 620"]["decode_percent"],8)
            n.augment_intel_gpu(cfg,data)
            collector.assert_called_once_with(None)
            cfg.telemetry.stats.intel_gpu_stats=False
            n.augment_intel_gpu(cfg,{})
            collector.assert_called_once_with(None)
    def test_render_only_and_unreadable_first_gpu(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);drm=root/"sys";dev=root/"dev"
            (drm/"card0"/"device").mkdir(parents=True)
            (drm/"renderD128"/"device").mkdir(parents=True)
            (drm/"renderD128"/"device"/"driver").symlink_to("/inaccessible/drivers/i915")
            dev.mkdir();(dev/"renderD128").touch()
            with patch.object(n,"DRM",drm),patch.object(n,"DEV_DRI",dev):
                self.assertTrue(n.intel_present())
                self.assertEqual(n.gpu_visibility(),{"card_nodes":0,"render_nodes":1,"intel_sysfs_nodes":1})
                (drm/"renderD128"/"device"/"driver").unlink()
                (drm/"renderD128"/"device"/"uevent").write_text("DRIVER=i915\n")
                self.assertTrue(n.intel_present())
                (drm/"renderD128"/"device"/"uevent").unlink()
                self.assertFalse(n.intel_present())
    def test_gpu_top_and_unavailable(self):
        sample={"engines":{"Render/3D/0":{"busy":37.5},"Video/0":{"busy":10},"Blitter/0":{"busy":0}}}
        parsed=n.gpu_top_parse("["+json.dumps(sample)+","+json.dumps(sample)+",{\"partial\":")
        self.assertEqual(parsed["gpu"],37.5)
        self.assertEqual(parsed["dec"],10)
        self.assertIsNone(n.gpu_top_parse("["+json.dumps(sample)))
        self.assertIsNone(n.gpu_payload({},123)["gpu_percent"])
        self.assertEqual(n.gpu_payload({"gpu_usages":{"Intel":{"gpu":"0%"}}},123)["gpu_percent"],0)
        self.assertIsNone(n.gpu_payload({"gpu_usages":{"Intel":{"gpu":"101%"}}},123)["gpu_percent"])
    def test_dell_gpu_real_mqtt_name_and_payload(self):
        import os,sys
        from types import ModuleType,SimpleNamespace as NS
        name="Core i3-8145U CPU @ 2.10GHz iGPU"
        stats={"service":{"last_updated":1797147465},"gpu_usages":{
            name:{"vendor":"intel","gpu":"2.84%","mem":"-%","compute":"0.0%","dec":"2.84%","clients":{"142":"0.0%"}},
            "bad\nname":{"gpu":"99%"},
            "<bad>":{"gpu":"99%"}
        }}
        mod=ModuleType("frigate.api.av_performance")
        mod.health=MagicMock(return_value={})
        e=MagicMock();e.config.mqtt.enabled=True;e.config.mqtt.stats_interval=60
        cfg=NS(telemetry=NS(stats=NS(intel_gpu_stats=True,intel_gpu_device=None)))
        with patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.dict(sys.modules,{"frigate.api.av_performance":mod}),patch.object(n,"enabled",return_value=True),patch.object(n,"GPU_STATUS",{"state":"not_sampled","source":None,"sample_timestamp":None}),patch.object(n,"LAST_INTEL_FAILURE",None):
            n.augment_intel_gpu(cfg,stats)
            n.publish_health(e,stats)
            packets={c.args[0]:json.loads(c.args[1]) for c in e.requestor.send_data.call_args_list}
            for topic in ("alien/gpu","alien/telemetry","nexo/health"):
                row=packets[topic]
                self.assertEqual(row["gpu_percent"],2.84)
                self.assertEqual(row["gpu_status"]["state"],"available")
                self.assertEqual(row["gpu_status"]["source"],"drm_fdinfo")
                self.assertEqual(list(row["gpu"]),[name])
                self.assertEqual(row["gpu"][name]["decode_percent"],2.84)
                self.assertIsNone(row["gpu"][name]["memory_percent"])
                self.assertNotIn("clients",json.dumps(row))
            # An earlier successful sample must not mark missing current data available.
            empty=n.gpu_payload({},1797147525)
            self.assertIsNone(empty["gpu_percent"])
            self.assertNotEqual(empty["gpu_status"]["state"],"available")

    def test_pmu_fallback_when_native_fails(self):
        import os,sys
        from types import SimpleNamespace as NS,ModuleType
        services=ModuleType("frigate.util.services")
        services.get_intel_gpu_stats=MagicMock(return_value=None)
        cfg=NS(telemetry=NS(stats=NS(intel_gpu_stats=True,intel_gpu_device=None)))
        with patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.dict(sys.modules,{"frigate.util.services":services}),patch.object(n,"intel_present",return_value=True),patch.object(n,"LAST_INTEL_FAILURE",None),patch.object(n,"gpu_top_sample",return_value=({"vendor":"intel","gpu":43.2},"available")):
            data={}
            n.augment_intel_gpu(cfg,data)
            self.assertEqual(n.gpu_payload(data,123)["gpu_percent"],43.2)
            self.assertEqual(n.gpu_payload(data,123)["gpu_status"]["source"],"intel_gpu_top")
    def test_publication_independent_of_health_failure(self):
        import os,sys
        from types import ModuleType
        mod=ModuleType("frigate.api.av_performance")
        mod.health=MagicMock(side_effect=RuntimeError("unavailable"))
        e=MagicMock();e.config.mqtt.enabled=True;e.config.mqtt.stats_interval=60
        with patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.dict(sys.modules,{"frigate.api.av_performance":mod}),patch.object(n,"enabled",return_value=False):
            n.publish_health(e,{"service":{"last_updated":123},"gpu_usages":{"Intel":{"gpu":"37.5%"}}})
        packets={c.args[0]:json.loads(c.args[1]) for c in e.requestor.send_data.call_args_list}
        self.assertEqual(packets["alien/gpu"]["gpu_percent"],37.5)
        self.assertEqual(packets["alien/telemetry"]["gpu_percent"],37.5)
        self.assertEqual(packets["alien/telemetry"]["sample_timestamp"],123)
    def test_benchmark_whitelist(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp,patch.object(n,"BENCHMARK",Path(tmp)/"benchmark.json"):
            n.BENCHMARK.write_text(json.dumps([{"camera":"cam","model":"intel","device":"GPU","state":"error","timestamp":123,"error_code":"model_init","metrics":{"steady_p50_ms":None,"private":"secret"}}]))
            self.assertEqual(n.benchmark_metrics()[0]["error_code"],"model_init")
            self.assertNotIn("secret",json.dumps(n.benchmark_metrics()))
    def test_disabled_no_publish(self):
        e=MagicMock()
        e.config.mqtt.enabled=True
        with patch.object(n,"enabled",return_value=False):
            n.publish_health(e,{})
        e.requestor.send_data.assert_not_called()
    def test_patch(self):
        source="def f(self, stats):\n    if True:\n        if True:\n            if True:\n"+p.ANCHOR+"\n"
        compile(p.patch(source),"emitter.py","exec")
        self.assertIn('publish_health(self, stats)',p.patch(source))
        with self.assertRaises(ValueError):p.patch("other")
