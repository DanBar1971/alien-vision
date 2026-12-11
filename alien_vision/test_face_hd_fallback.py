"""Exercise patched control flow against pinned upstream without importing Frigate."""
import ast
from pathlib import Path
import unittest
from patch_face_hd import patch
class FaceFallbackTests(unittest.TestCase):
    def test_missing_hd_crop_keeps_native_path(self):
        source=(Path(__file__).parent.parent/"frigate/data_processing/real_time/face.py").read_text()
        code=patch(source)
        tree=ast.parse(code)
        node=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=="process_frame")
        # Guard that HD failure does not return before the original recognition branches.
        self.assertIn('diagnostic(camera, "fallback_detect")',code)
        self.assertIn('elif self.requires_face_detection:',code)
        self.assertNotIn('if face_frame is None:\n                return',code)
        self.assertIn('self.recognizer.classify(face_frame)',ast.unparse(node))
if __name__=="__main__":unittest.main()
