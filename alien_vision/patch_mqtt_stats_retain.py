"""Retain only Frigate system stats on the existing MQTT route."""
from pathlib import Path
import ast

OLD = "            self.publish(topic, payload, retain=False)"
NEW = "            self.publish(topic, payload, retain=(topic == 'stats'))"

def patch(text):
    if text.count(OLD) != 1:
        raise ValueError("Unexpected Frigate dispatcher anchor; refuse to patch")
    patched = text.replace(OLD, NEW, 1)
    ast.parse(patched)
    return patched

if __name__ == "__main__":
    p = Path("/opt/frigate/frigate/comms/dispatcher.py")
    p.write_text(patch(p.read_text(encoding="utf-8")), encoding="utf-8")
