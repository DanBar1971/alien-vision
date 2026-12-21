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
            p.d.atomic(p.d.ROOT/"av_dispatch_results.json",{"e":{"event_id":"e","candidate":"AB-12-CD","status":"candidate","time":now,"event_time":now,"camera":"Sul","mode":"B"},"old":{"status":"candidate","candidate":"AB-12-CD","time":now-90000},"err":{"event_id":"err","camera":"Sul","status":"error","time":now,"event_time":now,"message":"Sem recorte","attempt":1}})
            r=p.public()
            self.assertEqual(len(r["history"]),1)
            self.assertEqual({a["status"] for a in r["attempts"]},{"candidate","error"})
            self.assertEqual(next(a for a in r["attempts"] if a["status"]=="error")["message"],"Sem recorte")
            self.assertTrue(r["history"][0]["known"])
            self.assertFalse(r["history"][0]["confirmed"])
            request={"action":"confirm","event_id":"e","candidate":"AB12CD","camera":"Sul","confirmed":True}
            for wrong in ({"event_id":"missing"},{"camera":"Outra"},{"candidate":"CD34AB"},{"confirmed":1},{"extra":1}):
                with self.assertRaises(ValueError):
                    p.change({**request,**wrong})
            self.assertTrue(p.change(request)["history"][0]["confirmed"])
            self.assertEqual(p.d.state()["e"]["time"],now)
            self.assertFalse(p.change({**request,"confirmed":False})["history"][0]["confirmed"])
            with patch.object(p.time, "time", return_value=now+p.d.RETENTION+1):
                with self.assertRaises(ValueError):
                    p.change(request)
                self.assertEqual(p.public()["history"],[])
            self.assertEqual(r["history"][0]["label"],"Teste")
            p.change({"action":"remove","plate":"AB12CD"})
            self.assertFalse(p.public()["history"][0]["known"])
            with self.assertRaises(ValueError):p.change({"action":"save","plate":"../","label":"bad","previous":""})
