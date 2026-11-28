import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_plates as p
class PlateTests(unittest.TestCase):
    def test_library_history(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p.d,"ROOT",Path(tmp)),patch.object(p.d.registry,"read",return_value={"processing_mode":"B"}):
            self.assertEqual(p.public()["known"],[])
            p.change({"action":"save","plate":"AB-12-CD","label":"Teste","previous":""})
            now=time.time()
            p.d.atomic(p.d.ROOT/"av_dispatch_results.json",{"e":{"event_id":"e","candidate":"AB-12-CD","status":"candidate","time":now,"event_time":now,"camera":"Sul","mode":"B"},"old":{"status":"candidate","candidate":"AB-12-CD","time":now-90000},"err":{"status":"error","time":now}})
            r=p.public()
            self.assertEqual(len(r["history"]),1)
            self.assertTrue(r["history"][0]["known"])
            self.assertEqual(r["history"][0]["label"],"Teste")
            p.change({"action":"remove","plate":"AB12CD"})
            self.assertFalse(p.public()["history"][0]["known"])
            with self.assertRaises(ValueError):p.change({"action":"save","plate":"../","label":"bad","previous":""})
