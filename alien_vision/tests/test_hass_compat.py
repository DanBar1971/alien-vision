import ast
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"alien_vision"))
from patch_hass_compat import TARGETS

class HassCompatibilityTests(unittest.TestCase):
    def test_patch_exact_pinned_source(self):
        for name,fn in TARGETS.items():
            src=(ROOT/"frigate"/name).read_text()
            patched=fn(src)
            ast.parse(patched)
            self.assertNotEqual(src,patched)
            with self.assertRaises(ValueError):
                fn(patched)

    def test_review_order_contract(self):
        src=TARGETS["api/review.py"]((ROOT/"frigate/api/review.py").read_text())
        node=next(n for n in ast.parse(src).body if isinstance(n,ast.AsyncFunctionDef) and n.name=="review")
        order=next(n for n in node.body if isinstance(n,ast.If) and ast.unparse(n.test)=='params.sort == \\'date_asc\\'')
        class Column:
            def asc(self):return "ASC"
            def desc(self):return "DESC"
        for value,expected in [(None,"DESC"),("date_asc","ASC"),("date_desc","DESC"),("other","DESC")]:
            env={"params":SimpleNamespace(sort=value),"ReviewSegment":SimpleNamespace(start_time=Column())}
            exec(compile(ast.Module(body=[order],type_ignores=[]),"<review-order>","exec"),env)
            self.assertEqual(env["order_by"],expected)
        self.assertIn("allowed_cameras",ast.unparse(node))
        self.assertIn("UserReviewStatus",ast.unparse(node))
        self.assertIn(".limit(limit)",ast.unparse(node))

    def test_event_sort_already_present(self):
        src=(ROOT/"frigate/api/event.py").read_text()
        self.assertIn('sort == "date_asc"',src)
        self.assertIn('sort == "date_desc"',src)
        self.assertIn('sort == "score_asc"',src)
        self.assertIn('sort == "speed_desc"',src)
