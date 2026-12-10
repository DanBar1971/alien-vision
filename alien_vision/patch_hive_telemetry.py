"""Fail closed if the known Frigate stats/MQTT anchors change."""
from pathlib import Path

STATS='            if counter == 0:'
HOOK="""            try:
                from frigate.api.av_hive_telemetry import publish_hive
                publish_hive(self, stats)
            except Exception:
                logger.warning("ALIEN VISION HIVE sample unavailable; normal stats unchanged")

"""
MQTT='        self.client.publish(\n            f"{self.mqtt_config.topic_prefix}/{topic}",'
ROUTE="""        if topic == "av_hive_internal_telemetry":
            try:
                from frigate.api.av_hive_telemetry import forward
                if forward(self.client, payload):
                    self._av_hive_sent = True
            except Exception:
                logger.warning("ALIEN VISION HIVE MQTT sample unavailable")
            return

"""
STOP='        self.publish("available", "stopped", retain=True)'
OFFLINE="""        if getattr(self, "_av_hive_sent", False) and self.connected:
            try:
                self.client.publish("NEXO/HIVE/vision/availability", "offline", qos=1, retain=True).wait_for_publish(timeout=1)
            except Exception:
                pass
"""
def replace_once(text,anchor,value):
    if text.count(anchor)!=1:
        raise ValueError("Unexpected Frigate HIVE patch anchor")
    return text.replace(anchor,value,1)

def patch_stats(text):
    return replace_once(text,STATS,HOOK+STATS)

def patch_mqtt(text):
    return replace_once(replace_once(text,MQTT,ROUTE+MQTT),STOP,OFFLINE+STOP)

if __name__=="__main__":
    root=Path("/opt/frigate/frigate")
    for p,fn in [(root/"stats/emitter.py",patch_stats),(root/"comms/mqtt.py",patch_mqtt)]:
        p.write_text(fn(p.read_text(encoding="utf-8")),encoding="utf-8")
