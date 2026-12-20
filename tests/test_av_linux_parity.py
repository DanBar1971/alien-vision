"""Regression tests for bounded PTZ lookup and read-only Linux release discovery."""
import asyncio
import importlib.util
import pathlib
import unittest
import tempfile
import json
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1]
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

ptz = load("av_ptz_info_test", "alien_vision/av_ptz_info.py")
updates = load("av_release_check_test", "scripts/check-alien-vision-linux-update.py")
ptz_modes = load("av_ptz_mode_test", "alien_vision/av_ptz.py")

class PTZTests(unittest.IsolatedAsyncioTestCase):
    async def test_late_result_is_returned_on_next_request(self):
        class Controller:
            calls = 0
            loop = asyncio.get_running_loop()
            async def get_camera_info(self, camera):
                self.calls += 1
                await asyncio.sleep(.06)
                return {"name": camera, "features": ["pt"]}
        controller = Controller()
        guard = ptz.PTZInfoGuard(response_timeout=.01, query_timeout=.5,
                                 cooldown=.05, cache_ttl=.5)
        self.assertEqual(await guard.get(controller, "test"), {})
        await asyncio.sleep(.1)
        self.assertEqual((await guard.get(controller, "test"))["features"], ["pt"])
        self.assertEqual(controller.calls, 1)
    async def test_empty_result_does_not_invent_capabilities(self):
        class Controller:
            loop = asyncio.get_running_loop()
            async def get_camera_info(self, camera):
                return {}
        guard = ptz.PTZInfoGuard()
        controller = Controller()
        self.assertEqual(await guard.get(controller, "test"), {})
        self.assertEqual(await guard.get(controller, "test"), {})

class CameraModeTests(unittest.TestCase):
    def test_only_fixed_cameras_without_motion_conflicts(self):
        guard = ptz_modes.speed_eligible
        self.assertTrue(guard("fixed", {}, {}, False))
        self.assertTrue(guard("auto", {"type":"fixed"}, {}, False))
        self.assertFalse(guard("ptz", {"type":"fixed"}, {}, False))
        for cap in ("move", "patrol", "tracking", "presets", "zoom"):
            self.assertFalse(guard("auto", {"type":"fixed","capabilities":{cap:True}}, {}, False))
        for mode in ("auto","ptz"):
            self.assertFalse(guard(mode, {}, {}, False))
        self.assertFalse(guard("fixed", {"type":"ptz"}, {}, False))
        self.assertFalse(guard("fixed", {}, {}, True))
        for key in ("master_enabled", "enabled", "home_pending"):
            self.assertFalse(guard("fixed", {}, {key:True}, False))

    def test_existing_preferences_preserved(self):
        old_path=ptz_modes.PATH
        with tempfile.TemporaryDirectory() as d:
            try:
                ptz_modes.PATH=pathlib.Path(d)/"ptz.json"
                ptz_modes.PATH.write_text(json.dumps({"cam":{"pan":True,"tilt":False}}))
                cameras={"cam":SimpleNamespace(onvif=SimpleNamespace(host="local"))}
                self.assertEqual(ptz_modes.mode("cam"),"auto")
                ptz_modes.save({"cameras":[{"name":"cam","pan":True,"tilt":False,"mode":"fixed"}]},cameras)
                self.assertEqual(ptz_modes.mode("cam"),"fixed")
                ptz_modes.save({"cameras":[{"name":"cam","pan":False,"tilt":True}]},cameras)
                self.assertEqual(ptz_modes.mode("cam"),"fixed")
                self.assertEqual(ptz_modes.invert_direction("cam","move_up"),"move_down")
                with self.assertRaises(ValueError):
                    ptz_modes.save({"cameras":[{"name":"cam","pan":False,"tilt":True,"mode":"invalid"}]},cameras)
            finally:
                ptz_modes.PATH=old_path

class ReleaseTests(unittest.TestCase):
    def release(self, version, **overrides):
        return {
            "tag_name": f"av-linux-v{version}",
            "draft": False,
            "prerelease": False,
            "assets": [{"name": name} for name in updates.ASSETS],
            **overrides,
        }

    def test_numeric_version_order_and_no_implicit_install(self):
        result = updates.select_release([self.release("0.1.99"), self.release("0.1.100")], "0.1.65")
        self.assertEqual(result["version"], "0.1.99")
        self.assertFalse(result["install_allowed"])
    def test_version_specific_chain(self):
        releases = [self.release("0.1.71"), self.release("0.1.70"), self.release("0.1.69")]
        self.assertEqual(updates.select_release(releases, "0.1.69")["version"], "0.1.70")
        self.assertEqual(updates.select_release(releases, "0.1.70")["version"], "0.1.71")
        self.assertEqual(updates.select_release(releases, "0.1.71")["status"], "no_candidate_in_checked_releases")

    def test_recovery_skips_withdrawn_090(self):
        releases=[self.release("0.1.90",prerelease=True),self.release("0.1.91")]
        self.assertEqual(updates.select_release(releases,"0.1.89")["version"],"0.1.91")

    def test_reject_draft_prerelease_missing_assets_and_other_channel(self):
        good=self.release("0.1.66")
        for patch in ({"draft":True}, {"prerelease":True}, {"assets":[]}, {"tag_name":"v9.0.0"}):
            self.assertEqual(updates.select_release([{**good, **patch}], "0.1.65")["status"],
                             "no_candidate_in_checked_releases")
    def test_no_downgrade(self):
        self.assertFalse(updates.select_release([self.release("0.1.64")], "0.1.65")["install_allowed"])
        self.assertEqual(updates.select_release([self.release("0.1.64")], "0.1.65")["status"], "no_candidate_in_checked_releases")

if __name__ == "__main__":
    unittest.main()
