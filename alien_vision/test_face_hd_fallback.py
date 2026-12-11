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
    def test_fallback_executes_existing_classifier(self):
        import datetime
        from types import SimpleNamespace as N
        from unittest.mock import Mock
        source=(Path(__file__).parent.parent/"frigate/data_processing/real_time/face.py").read_text()
        node=next(n for n in ast.walk(ast.parse(patch(source))) if isinstance(n,ast.FunctionDef) and n.name=="process_frame")
        node.returns=None
        for arg in node.args.args:arg.annotation=None
        class Frame:
            size=1
            shape=(100,100,3)
            def __getitem__(self,key):return self
        frame=Frame()
        classify=Mock(return_value=None);diag=Mock()
        obj={"camera":"cam","id":"obj","label":"person","current_attributes":[{"label":"face","score":.9,"box":[0,0,50,50]}]}
        proc=N(metrics=N(face_rec_fps=N(value=0)),faces_per_second=N(eps=lambda:0),config=N(cameras={"cam":N(face_recognition=N(enabled=True,min_area=1))}),person_face_history={},requires_face_detection=False,av_hd_capture=None,face_detector=None,recognizer=N(classify=classify))
        setattr(proc,"__update_metrics",lambda v:None)
        env={"datetime":datetime,"logger":Mock(),"MAX_FACES_ATTEMPTS_AFTER_REC":10,"MAX_FACE_ATTEMPTS":12,"prefs":lambda c:{"source":"hd"},"select_hd":lambda *a:None,"diagnostic":diag,"area":lambda b:100,"cv2":N(cvtColor=lambda *a:frame,COLOR_YUV2BGR_I420=0),"Any":object}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"face_patch_test","exec"),env)
        env["process_frame"](proc,obj,frame)
        classify.assert_called_once_with(frame)
        diag.assert_any_call("cam","fallback_detect")
        diag.assert_any_call("cam","fallback_classifier_no_result")
if __name__=="__main__":unittest.main()
