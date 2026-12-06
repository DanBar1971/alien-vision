"""Offline regression tests for local hardware cache and audio gates.
No live network, playback, credentials, or device restart."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from frigate.api import av_camera_manager as cm, av_native_talk as talk, av_dispatch as dispatch

class LocalParityTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"cache.json"
        self.camera=SimpleNamespace(onvif=SimpleNamespace(host="192.168.10.2",user="fake",password="not-for-cache"))
        self.cams={"test":self.camera}
        self.patcher=patch.object(cm,"HARDWARE_CACHE",self.path)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.result={"authenticated":True,"hardware":{"serial":"test-serial","model":"test"},
                     "capabilities":{"talk":True},"encoding":{"sub":{"fps":5}},
                     "reboot_ticket":"not-for-cache","password":"not-for-cache"}

    def test_persistent_metadata_excludes_credentials_and_ticket(self):
        cm.remember_hardware(self.cams,"test","192.168.10.2",self.result)
        raw=self.path.read_text()
        self.assertNotIn("not-for-cache",raw)
        self.assertNotIn("reboot_ticket",raw)
        stored=cm.cached_hardware(self.cams,"test")
        self.assertEqual(stored["hardware"]["serial"],"test-serial")
        self.assertEqual(stored["encoding"]["sub"]["fps"],5)
        self.assertEqual(cm.inventory(self.cams)["cameras"][0]["hardware_cache"],stored)
        self.camera.onvif.host="192.168.10.3"
        self.assertIsNone(cm.cached_hardware(self.cams,"test"))

    def test_unauthenticated_probe_does_not_save(self):
        cm.remember_hardware(self.cams,"test","192.168.10.2",{**self.result,"authenticated":False})
        self.assertFalse(self.path.exists())

    def test_legacy_dispatch_cannot_send_images_on_linux(self):
        with patch.dict(dispatch.os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.object(dispatch,"config",return_value={"enabled":True,"cameras":["test"],"server":"192.168.10.3","since":0}),patch.object(dispatch.registry,"read",return_value={"processing_mode":"B"}),patch.object(dispatch,"event_list") as events:
            dispatch.run_once()
            events.assert_not_called()
            self.assertFalse(dispatch.standalone_authorized({"enabled":True}))
            self.assertTrue(dispatch.standalone_authorized({"enabled":True,"standalone_confirmed":True}))

    def test_unknown_camera_audio_refused_before_any_connection(self):
        prepare=Mock()
        with patch.dict(talk.os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.object(cm,"discover") as probe:
            with self.assertRaises(ValueError):
                talk.run(self.cams,"/bin/false","test","native",prepare)
            probe.assert_not_called()
            prepare.assert_not_called()
        self.assertFalse(talk.active())

    def test_changed_serial_refuses_playback(self):
        cm.remember_hardware(self.cams,"test","192.168.10.2",self.result)
        prepare=Mock()
        with patch.dict(talk.os.environ,{"ALIEN_VISION_STANDALONE":"1"}),patch.object(cm,"discover",return_value={**self.result,"hardware":{"serial":"other"}}),patch.object(talk.audio,"entity_state") as ha:
            with self.assertRaises(ValueError):
                talk.run(self.cams,"/bin/false","test","native",prepare)
            ha.assert_not_called()
            prepare.assert_not_called()
        self.assertFalse(talk.active())

if __name__=="__main__":
    unittest.main()
