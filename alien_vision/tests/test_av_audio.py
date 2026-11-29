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
    def test_cloud_tts_and_no_siren(self):
        with patch.object(m,"selected_voice",return_value="DuarteNeural"),patch.object(m,"read",return_value={"Camera-Sul":self.mapping}),patch.object(m,"entity_state",return_value={"available":True,"play_media":True}),patch.object(m,"ha") as ha:
            with self.assertRaises(ValueError):m.command(self.cameras,{"camera":"Camera-Sul","action":"siren","value":True,"confirmed":True})
            ha.assert_not_called()
            self.assertEqual(m.command(self.cameras,{"camera":"Camera-Sul","action":"speak","value":"Olá","confirmed":True})["physical_confirmation"],False)
            ha.assert_called_once_with("POST","/services/tts/speak",{"entity_id":"tts.home_assistant_cloud","media_player_entity_id":"media_player.test_speaker","message":"Olá","cache":False,"language":"pt-PT","options":{"voice":"DuarteNeural"}})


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


    def test_timed_siren_requires_features_and_confirmation(self):
        mapping={**self.mapping,"siren":"siren.test"}
        body={"camera":"Camera-Sul","action":"siren_test","value":3,"confirmed":True}
        with patch.object(m,"read",return_value={"Camera-Sul":mapping}),patch.object(m,"entity_state",return_value={"available":True,"timed":False,"state":"off"}) as state,patch.object(m,"ha") as ha:
            with self.assertRaises(ValueError):m.command(self.cameras,body)
            ha.assert_not_called()
            state.return_value={"available":True,"timed":True,"stop":True,"state":"off"}
            with self.assertRaises(ValueError):m.command(self.cameras,dict(body,value=6))
            m.command(self.cameras,body)
            ha.assert_called_once_with("POST","/services/siren/turn_on",{"entity_id":"siren.test","duration":3})
    def test_sound_library_only(self):
        with patch.object(m,"read",return_value={"Camera-Sul":self.mapping}),patch.object(m,"entity_state",return_value={"play_media":True,"stop":True,"state":"idle"}),patch.object(m,"sound_library",return_value=[{"name":"Test.mp3","bytes":123}]),patch.object(m,"ha") as ha:
            body={"camera":"Camera-Sul","action":"play_sound","value":"https://external.test/a.mp3","confirmed":True}
            with self.assertRaises(ValueError):m.command(self.cameras,body)
            ha.assert_not_called()
            m.command(self.cameras,dict(body,value="Test.mp3"))
            ha.assert_called_once_with("POST","/services/media_player/play_media",{"entity_id":"media_player.test_speaker","media_content_id":"media-source://media_source/local/ALIEN_AUDIO/Test.mp3","media_content_type":"music"})


    def test_voice_preferences_per_camera(self):
        import tempfile
        cams={"Norte":object(),"Sul":object()}
        voices=[{"id":"DuarteNeural","name":"Duarte"},{"id":"RaquelNeural","name":"Raquel"}]
        with tempfile.TemporaryDirectory() as tmp,patch.object(m,"VOICE_PATH",Path(tmp)/"voices.json"),patch.object(m,"voice_catalog",return_value=voices):
            self.assertEqual(m.selected_voice("Norte"),"DuarteNeural")
            m.save_voice(cams,{"camera":"Sul","voice":"RaquelNeural","confirmed":True})
            self.assertEqual(m.selected_voice("Sul"),"RaquelNeural")
            self.assertEqual(m.selected_voice("Norte"),"DuarteNeural")
            self.assertEqual(m.voice_options(cams,{"camera":"Sul"})["voice"],"RaquelNeural")
            for body in [{"camera":"Sul","voice":"Fake","confirmed":True},{"camera":"Sul","voice":"DuarteNeural","confirmed":False}]:
                with self.assertRaises(ValueError):m.save_voice(cams,body)
            self.assertEqual(m.stored_voice("Sul"),"RaquelNeural")
            with patch.object(m,"voice_catalog",return_value=voices[:1]):
                with self.assertRaises(ValueError):m.selected_voice("Sul")

    def test_voice_catalog_uses_ha_data(self):
        async def fake():
            return [{"voice_id":"DuarteNeural","name":"Duarte"},{"voice_id":"RaquelNeural||sad","name":"Raquel (sad)"},{"voice_id":"https://bad","name":"bad"}]
        with patch.object(m,"_ha_voice_catalog",side_effect=fake):
            self.assertEqual([x["id"] for x in m.voice_catalog()],["DuarteNeural","RaquelNeural||sad"])
