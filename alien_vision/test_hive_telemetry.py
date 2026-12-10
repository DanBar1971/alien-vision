import json
import os
import time
import unittest
from unittest.mock import patch, Mock
import av_hive_telemetry as h
import patch_hive_telemetry as p

class TestHive(unittest.TestCase):
    def test_sample(self):
        with patch.object(h,"memory",return_value={"ram_percent":32}),patch.object(h,"filesystem",return_value=(55,9,20)),patch.object(h,"cpu_temperature",return_value=43):
            packet=h.sample({"service":{"last_updated":1000},"cpu_usages":{"frigate.full_system":{"cpu":"1.5"}}},1000)
            self.assertEqual(packet["node"],"vision")
            self.assertEqual(packet["cpu_percent"],1.5)
            self.assertEqual(packet["disk_percent"],55)
            self.assertEqual(packet["cpu_temp_c"],43)
            self.assertIsNone(h.sample({"service":{"last_updated":1000}},1031))
    def test_publish_only_two_topics(self):
        client=Mock();client.publish.return_value.rc=0
        data={"schema":"nexo.hive.telemetry.v1","node":"vision","ts":time.time(),"cpu_percent":0,"secret":"no"}
        with patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}):
            self.assertTrue(h.forward(client,json.dumps(data)))
        self.assertEqual([x.args[0] for x in client.publish.call_args_list],[h.BASE+"/telemetry",h.BASE+"/availability"])
        self.assertNotIn("secret",json.loads(client.publish.call_args_list[0].args[1]))
        self.assertEqual(json.loads(client.publish.call_args_list[0].args[1])["cpu_percent"],0)
    def test_disabled_and_throttle(self):
        emitter=Mock();emitter._av_hive_last=-15
        with patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"0"}):
            h.publish_hive(emitter,{})
        emitter.requestor.send_data.assert_not_called()
        with patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.object(h,"sample",return_value={"node":"vision"}),patch.object(h.time,"monotonic",side_effect=[100,110,115]):
            emitter.config.mqtt.enabled=True
            for _ in range(3): h.publish_hive(emitter,{})
        self.assertEqual(emitter.requestor.send_data.call_count,2)
    def test_patch_anchors(self):
        with self.assertRaises(ValueError):p.patch_stats("unrelated")
        with self.assertRaises(ValueError):p.patch_mqtt("unrelated")
        self.assertIn("publish_hive",p.patch_stats(p.STATS))
        self.assertIn("NEXO/HIVE/vision/availability",p.patch_mqtt(p.MQTT+"\n"+p.STOP))
if __name__=="__main__":unittest.main()
