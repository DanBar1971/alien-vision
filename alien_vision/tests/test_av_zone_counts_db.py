"""Run in the disposable candidate image, using native model classes and a temporary DB."""
import tempfile
import time
import unittest
from pathlib import Path
from peewee import SqliteDatabase
from frigate.models import Event, Timeline
from frigate.api import av_zone_counts as z

class NativeZoneCountsTests(unittest.TestCase):
    def test_native_orm_join_and_distinct_zone_counts(self):
        with tempfile.TemporaryDirectory(prefix="av-zone-count-fixture-") as work:
            db=SqliteDatabase(str(Path(work)/"fixture.sqlite3"))
            now=time.time()
            with db.bind_ctx([Event,Timeline]):
                with db.connection_context():
                    db.create_tables([Event,Timeline])
                    for eid,camera,label,fp in [
                        ("one","Norte","car",False),("two","Norte","car",False),
                        ("three","Norte","person",False),("four","Norte","car",True),
                        ("five","Sul","car",False)]:
                        Event.create(id=eid,camera=camera,label=label,start_time=now-120,
                                     end_time=now-30,top_score=.9,score=.9,false_positive=fp,
                                     zones=[],thumbnail="",has_clip=True,has_snapshot=True,
                                     region=[],box=[],area=100,plus_id="",model_hash="",
                                     detector_type="",model_type="",data={"type":"object"})
                    def add(eid,camera,label,zones,age=60,kind="entered_zone"):
                        Timeline.create(timestamp=now-age,camera=camera,source="tracked_object",
                                        source_id=eid,class_type=kind,data={"label":label,"zones":zones})
                    add("one","Norte","car",["A","B"])
                    add("one","Norte","car",["A"],50)
                    add("two","Norte","car",["B"])
                    add("two","Norte","car",["Old"],4000)
                    add("three","Norte","person",["A"])
                    add("four","Norte","car",["False"])
                    add("five","Sul","car",["Other"])
                    add("five","Norte","car",["Mismatch"])
                    add("missing","Norte","car",["Orphan"])
                    add("two","Norte","car",["NotZone"],kind="visible")
                result=z.query("Norte",1,"vehicles","all",{"Norte":{}})
                self.assertEqual(result["tracks"],2)
                self.assertEqual(result["zones"],[{"zone":"A","label":"car","tracks":1},
                                                  {"zone":"B","label":"car","tracks":2}])
                self.assertEqual(result["rows_scanned"],3)
                self.assertFalse(result["limited"])
                people=z.query("Norte",1,"objects","person",{"Norte":{}})
                self.assertEqual(people["tracks"],1)
                self.assertEqual(people["zones"],[{"zone":"A","label":"person","tracks":1}])
if __name__=="__main__":unittest.main()
