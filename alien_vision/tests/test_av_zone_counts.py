"""Bounded zone count contract: same ID across multiple timeline rows is not a new vehicle."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_zone_counts as z

def row(eid,label="car",zones=None,stamp=20.,camera="Norte",kind="entered_zone"):
    return {"timestamp":stamp,"source_id":eid,"source":"tracked_object","camera":camera,
            "class_type":kind,"event_label":label,"data":{"label":label,"zones":zones if zones is not None else ["A"]}}

class ZoneCountsTests(unittest.TestCase):
    def test_deduplicate_reentry_and_overlapping_zones(self):
        rows=[row("one",zones=["A","A","B"]),row("one",zones=["B"],stamp=21.),
              row("two",zones=["A"]),row("three","truck",["A"]),row("person","person")]
        out=z.summarize(rows,"Norte",10.,30.,"vehicles")
        self.assertEqual(out["tracks"],3)
        self.assertEqual(out["zones"],[{"zone":"A","label":"car","tracks":2},{"zone":"A","label":"truck","tracks":1},{"zone":"B","label":"car","tracks":1}])
        self.assertFalse(out["limited"])
        self.assertEqual(z.summarize(rows,"Norte",10.,30.,"objects")["tracks"],1)
        self.assertEqual(z.summarize(rows,"Norte",10.,30.,"vehicles","truck")["tracks"],1)

    def test_exclude_wrong_camera_times_non_zone_and_bad_data(self):
        rows=[row("a",stamp=10.),row("b",stamp=30.),row("c",camera="Sul"),
              row("d",kind="visible"),row("e",zones=["A",None]),
              {**row("f"),"data":{"label":"dog","zones":["A"]}},
              row("g",stamp=float("nan")),row("h",zones=[])]
        out=z.summarize(rows,"Norte",10.,30.,"vehicles")
        self.assertEqual(out["tracks"],1)
        self.assertEqual(out["ignored_rows"],7)
        self.assertEqual(out["rows_scanned"],8)

    def test_limits_mark_partial(self):
        with patch.object(z,"MAX_ROWS",2):
            out=z.summarize([row("a"),row("b"),row("c")],"Norte",10.,30.,"vehicles")
            self.assertTrue(out["limited"])
            self.assertEqual(out["tracks"],2)
            self.assertEqual(out["rows_scanned"],2)
        with patch.object(z,"MAX_GROUPS",1):
            out=z.summarize([row("a",zones=["A","B"])],"Norte",10.,30.,"vehicles")
            self.assertTrue(out["limited"])
            self.assertEqual(len(out["zones"]),1)

    def test_scope_and_window(self):
        z.validate("Norte",24,"vehicles","all",{"Norte":{}})
        for values in [("Sul",24,"vehicles","all"),("Norte",0,"vehicles","all"),
                       ("Norte",True,"objects","all"),("Norte",24,"vehicles","person"),
                       ("Norte",24,"objects","car"),("Norte",24,"invalid","all")]:
            with self.assertRaises(ValueError):
                z.validate(*values,{"Norte":{}})

if __name__=="__main__":unittest.main()
