import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_audio as m

class AudioTests(unittest.TestCase):
    def setUp(self):
        self.cameras={"Camera-Sul":SimpleNamespace(audio=SimpleNamespace(enabled=True))}
        self.mapping={"speaker":"media_player.test_speaker","speaker_volume":"number.test_speaker_volume","microphone_volume":"number.test_microphone_volume","siren":""}
    def test_inventory_no_commands(self):
        with patch.object(m,"read",return_value={}),patch.object(m,"ha") as ha:
            self.assertEqual(m.inventory(self.cameras)["cameras"][0]["mapping"],{})
            ha.assert_not_called()
    def test_mapping_requires_confirmation(self):
        with patch.object(m,"ha") as ha:
            with self.assertRaises(ValueError):m.save(self.cameras,{"camera":"Camera-Sul","mapping":self.mapping,"confirmed":False})
            ha.assert_not_called()
    def test_save_only_reads_entities(self):
        with patch.object(m,"read",return_value={}),patch.object(m,"entity_state") as state,patch.object(m.store,"atomic") as atomic,patch.object(m,"ha") as ha:
            self.assertTrue(m.save(self.cameras,{"camera":"Camera-Sul","mapping":self.mapping,"confirmed":True})["saved"])
            self.assertEqual(state.call_count,3)
            atomic.assert_called_once()
            ha.assert_not_called()
    def test_volume_bounds_and_explicit_call(self):
        with patch.object(m,"read",return_value={"Camera-Sul":self.mapping}),patch.object(m,"entity_state",return_value={"available":True,"min":1,"max":100,"step":1,"state":"50"}),patch.object(m,"ha") as ha:
            for v in (0,101,True,10.5):
                with self.assertRaises(ValueError):m.command(self.cameras,{"camera":"Camera-Sul","action":"microphone_volume","value":v,"confirmed":True})
            ha.assert_not_called()
            m.command(self.cameras,{"camera":"Camera-Sul","action":"microphone_volume","value":50,"confirmed":True})
            ha.assert_called_once_with("POST","/services/number/set_value",{"entity_id":"number.test_microphone_volume","value":50})
    def test_local_tts_and_no_siren(self):
        with patch.object(m,"read",return_value={"Camera-Sul":self.mapping}),patch.object(m,"entity_state",return_value={"available":True,"play_media":True}),patch.object(m,"ha") as ha:
            with self.assertRaises(ValueError):m.command(self.cameras,{"camera":"Camera-Sul","action":"siren","value":True,"confirmed":True})
            ha.assert_not_called()
            self.assertEqual(m.command(self.cameras,{"camera":"Camera-Sul","action":"speak","value":"Olá","confirmed":True})["physical_confirmation"],False)
            ha.assert_called_once_with("POST","/services/tts/speak",{"entity_id":"tts.piper","media_player_entity_id":"media_player.test_speaker","message":"Olá","cache":False})


    def test_detected_entities_read_only(self):
        def state(entity):
            return {"entity":entity,"available":True,"state":"50","min":1,"max":100,"step":1}
        with patch.object(m,"read",return_value={}),patch.object(m,"entity_state",side_effect=state),patch.object(m.store,"atomic") as atomic,patch.object(m,"ha") as ha:
            result=m.status(self.cameras,"Camera-Sul")
            self.assertEqual(result["detected"]["microphone_volume"],"number.vigilancia_camera_sul_microphone_volume")
            self.assertFalse(result["entities"]["microphone_volume"]["associated"])
            atomic.assert_not_called()
            ha.assert_not_called()
    def test_saved_mapping_takes_priority(self):
        with patch.object(m,"read",return_value={"Camera-Sul":self.mapping}),patch.object(m,"entity_state",return_value={"available":True,"state":"50"}):
            result=m.status(self.cameras,"Camera-Sul")
            self.assertTrue(result["entities"]["microphone_volume"]["associated"])
            self.assertEqual(result["detected"],{})
