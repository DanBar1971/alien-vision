"""Synthetic tracker, privacy, geometry, and API authorization tests."""
import ast
import asyncio
import json
import os
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import av_live_tracks as live
import av_ptz


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.camera = N(enabled=True, detect=N(enabled=True,width=640,height=720),
                        zones={}, onvif=N(autotracking=N(enabled=False)))
        self.config = N(cameras={"front":self.camera,"rear":self.camera},ui=N(unit_system="metric"))
        self.obj = N(false_positive=False, obj_data={
            "frame_time":99.75, "label":"car", "score":.913, "box":(64,72,320,360),
            "sub_label":"private", "recognized_license_plate":"private", "id":"native-id"},
            current_zones=["road"], speed_history=[10]*4, active=True,
            current_estimated_speed=42.56)
        self.state = N(current_frame_lock=threading.Lock(), current_frame_time=99.75,
                       tracked_objects={"native-id":self.obj})

    def snap(self, name="front"):
        return live.snapshot(self.config,name,self.state,100)

    def test_confirmed_box_no_identifiers(self):
        result = self.snap()
        row, = result["tracks"]
        self.assertEqual(row["box"],[.1,.1,.5,.5])
        self.assertEqual(row["score"],.913)
        self.assertEqual(result["age_ms"],250)
        self.assertNotIn("estimated_kmh",row)
        self.assertNotIn("native-id",json.dumps(result))
        self.assertNotIn("private",json.dumps(result))
        self.assertEqual(row["id"],self.snap()["tracks"][0]["id"])
        self.assertNotEqual(row["id"],self.snap("rear")["tracks"][0]["id"])

    def test_no_stale_ended_rejected_or_future_boxes(self):
        for key,value in (("frame_time",99.55),("end_time",99.75),("score",float("nan")),
                          ("score",True),("label","face"),("label","license_plate"),
                          ("box",[0,0,1,float("inf")]),("box",[12,40,12,100])):
            with self.subTest(key=key), patch.dict(self.obj.obj_data,{key:value}):
                self.assertEqual(self.snap()["tracks"],[])
        self.obj.false_positive = True
        self.assertEqual(self.snap()["tracks"],[])
        for stamp in (0,98,101,float("nan")):
            self.state.current_frame_time = stamp
            self.assertEqual(self.snap()["status"],"stale")

    def test_bound_and_clip(self):
        self.obj.obj_data.update(label="private",box=[-20,-10,650,760])
        self.state.tracked_objects = {str(i):self.obj for i in range(100)}
        result = self.snap()
        self.assertTrue(result["limited"])
        self.assertEqual(len(result["tracks"]),64)
        self.assertEqual(result["tracks"][0]["label"],"object")
        self.assertEqual(result["tracks"][0]["box"],[0,0,1,1])

    def test_disabled_missing_and_busy(self):
        with self.state.current_frame_lock:
            self.assertEqual(self.snap()["status"],"busy")
        self.camera.detect.enabled = False
        self.assertEqual(self.snap()["status"],"disabled")
        self.camera.detect.enabled = True
        self.assertEqual(live.collect(self.config,None,["front"])["cameras"]["front"]["status"],"unavailable")

    def test_metric_speed_only_in_current_fixed_zone(self):
        zone = N(enabled=True, contour=[0]*4, distances=["5.0","10.0"]*2)
        self.camera.zones = {"road":zone}
        with patch.dict(os.environ, ALIEN_VISION_STANDALONE="1"), patch.dict(sys.modules,{
            "frigate.api":N(av_camera_profiles=N(read=lambda: {"front":{"type":"fixed"}}),
                            av_local_patrol=N(control_public=lambda *a:{})),
            "frigate.ptz":N(av_ptz=av_ptz)}), patch.object(av_ptz,"mode",return_value="auto"):
            self.assertEqual(self.snap()["tracks"][0]["estimated_kmh"],42.6)
            for item,key,value in [(self.camera.onvif.autotracking,"enabled",True),
                                    (self.obj,"current_zones",[]),(self.obj,"active",False),
                                    (self.obj,"speed_history",[1]),(self.config.ui,"unit_system","imperial"),
                                    (zone,"distances",["nan"]*4),(zone,"enabled",False)]:
                with patch.object(item,key,value):
                    self.assertNotIn("estimated_kmh",self.snap()["tracks"][0])
            self.camera.zones["other"] = zone
            self.assertNotIn("estimated_kmh",self.snap()["tracks"][0])

    def test_camera_selection(self):
        self.assertEqual(live.select("front,rear",self.config.cameras),["front","rear"])
        for bad in ("", "front,front", "front,other","front,", None):
            with self.assertRaises(ValueError):
                live.select(bad,self.config.cameras)
        names = {str(x):None for x in range(17)}
        with self.assertRaises(ValueError):
            live.select(",".join(names),names)

    def test_route_checks_every_camera_before_read(self):
        nodes = ast.parse((ROOT/"import_endpoint.py").read_text()).body
        fn = next(n for n in nodes if getattr(n,"name","") == "alien_vision_live_tracks")
        self.assertIn("require_role(['admin'])",ast.unparse(fn.decorator_list[0]))
        fn.decorator_list = []
        env = {"AVRequest":object,"JSONResponse":N,"av_standalone_settings_denied":lambda r:r.block}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),"<route>","exec"),env)
        request = N(app=N(frigate_config=self.config),block=True)
        check = AsyncMock(side_effect=[None,PermissionError()])
        with patch.dict(sys.modules,{"frigate.api.auth":N(require_camera_access=check),
                                    "frigate.api.av_live_tracks":live}), patch.object(live,"collect") as collect:
            run = env["alien_vision_live_tracks"]
            self.assertEqual(asyncio.run(run(request,"front")).status_code,403)
            request.block = False
            self.assertEqual(asyncio.run(run(request,"front,bad")).status_code,400)
            with self.assertRaises(PermissionError):
                asyncio.run(run(request,"front,rear"))
            self.assertEqual([x.args[0] for x in check.await_args_list],["front","rear"])
            collect.assert_not_called()
            check.side_effect = None
            self.assertIn("no-store",asyncio.run(run(request,"front")).headers["Cache-Control"])
            collect.assert_called_once()


if __name__ == "__main__":
    unittest.main()
