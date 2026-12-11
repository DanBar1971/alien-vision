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
        self.assertEqual(n.gpu_metrics({"gpu_usages":{"intel-gpu":{"gpu":"37.2%","mem":"","url":"secret"}}}),{"intel-gpu":{"gpu_percent":37.2,"memory_percent":None,"temperature_c":None}})
        with tempfile.TemporaryDirectory() as tmp,patch.object(n,"NEURAL",Path(tmp)/"live.json"):
            row={"camera":"cam","model":"intel","device":"GPU","state":"complete","updated_at":time.time(),"metrics":{"actual_fps":5,"rss_mib":100,"objects":[{"private":"secret"}]},"target_fps":5}
            n.NEURAL.write_text(json.dumps(row))
            self.assertEqual(n.neural_metrics()["metrics"]["actual_fps"],5)
            self.assertNotIn("secret",json.dumps(n.neural_metrics()))
            row["updated_at"]-=200;n.NEURAL.write_text(json.dumps(row))
            self.assertIsNone(n.neural_metrics())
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
