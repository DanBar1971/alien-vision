import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import base64
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_audio as m

class SoundManagerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"media"
        self.root.mkdir()
        for name in ("cao1.mp3","vaios caes.mp3","Campainha.wav"):(self.root/name).write_bytes(b"existing")
        for key,value in (("SOUND_ROOT",self.root),("SOUND_PREFS",Path(self.tmp.name)/"prefs.json")):
            p=patch.object(m,key,value);p.start();self.addCleanup(p.stop)
        self.original_check=m.sound_check_bytes
        p=patch.object(m,"sound_check_bytes");p.start();self.addCleanup(p.stop)
    def row(self,name):
        return next(x for x in m.sound_inventory() if x["name"]==name)
    def change(self,action,name,**kw):
        body=dict(action=action,name=name,confirmed=True,**kw)
        if action!="upload":body.setdefault("revision",self.row(name)["revision"])
        return m.sound_manage(body,"/bin/ffmpeg")
    def test_existing_sounds_preserved_and_disable(self):
        self.assertEqual(len(m.sound_library()),3)
        self.change("enabled","cao1.mp3",enabled=False)
        self.assertFalse(self.row("cao1.mp3")["enabled"])
        self.assertNotIn("cao1.mp3",[x["name"] for x in m.sound_library()])
        self.assertEqual(m.preview_sound({"name":"cao1.mp3"})[0],b"existing")
        self.change("rename","cao1.mp3",new_name="Guard dog.mp3")
        self.assertFalse(self.row("Guard dog.mp3")["enabled"])
        self.change("delete","Guard dog.mp3")
        self.assertFalse((self.root/"Guard dog.mp3").exists())
        self.assertEqual((self.root/"vaios caes.mp3").read_bytes(),b"existing")
    def test_upload_and_replace(self):
        data=base64.b64encode(b"new").decode()
        self.change("upload","new.mp3",data=data)
        self.assertEqual((self.root/"new.mp3").read_bytes(),b"new")
        with self.assertRaises(ValueError):self.change("upload","cao1.mp3",data=data)
        self.change("replace","cao1.mp3",data=data)
        self.assertEqual((self.root/"cao1.mp3").read_bytes(),b"new")
    def test_refuse_traversal_symlink_and_stale(self):
        outside=Path(self.tmp.name)/"secret.mp3";outside.write_bytes(b"private")
        (self.root/"link.mp3").symlink_to(outside)
        self.assertNotIn("link.mp3",[x["name"] for x in m.sound_inventory()])
        with self.assertRaises(ValueError):self.change("upload","../secret.mp3",data="YQ==")
        with self.assertRaises(ValueError):m.sound_manage({"action":"delete","name":"cao1.mp3","revision":"stale","confirmed":True},"/bin/ffmpeg")
        with self.assertRaises(ValueError):self.change("rename","cao1.mp3",new_name="Campainha.wav")
        self.assertEqual(outside.read_bytes(),b"private")


    def test_real_wave_probe(self):
        import io
        import wave
        import shutil
        import struct
        probe=shutil.which("ffprobe")
        if not probe:self.skipTest("ffprobe not installed")
        stream=io.BytesIO()
        with wave.open(stream,"wb") as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000)
            w.writeframes(struct.pack("<800h",*([0]*800)))
        # Restore the actual validation method while bypassing setUp mock.
        with patch.object(m,"sound_check_bytes",self.original_check):
            m.sound_check_bytes(stream.getvalue(),".wav",str(Path(probe).with_name("ffmpeg")))
            with self.assertRaises(ValueError):m.sound_check_bytes(b"not audio",".wav",str(Path(probe).with_name("ffmpeg")))


    def test_real_mono_conversion_preserves_original(self):
        import io,wave,shutil
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg or not shutil.which("ffprobe"):self.skipTest("ffmpeg unavailable")
        stream=io.BytesIO()
        with wave.open(stream,"wb") as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100)
            w.writeframes(b"\x00"*44100*4)
        original=stream.getvalue()
        file=self.root/"Campainha.wav"
        file.write_bytes(original)
        row=self.row(file.name)
        d=m.sound_manage({"action":"analyze","name":file.name,"revision":row["revision"],"confirmed":True},ffmpeg)
        self.assertEqual(d["analysis"]["channels"],2)
        d=m.sound_manage({"action":"optimize","name":file.name,"revision":row["revision"],"confirmed":True},ffmpeg)
        self.assertEqual(d["optimization"]["converted"]["channels"],1)
        self.assertEqual(d["optimization"]["converted"]["sample_rate"],8000)
        self.assertLess(d["optimization"]["mono_bytes"],len(original))
        self.assertEqual(file.read_bytes(),original)
        self.assertTrue(m.sound_play_path(file.name).startswith("CameraMono/"))
        self.assertTrue(m.sound_play_path(file.name).endswith(".wav"))
        self.assertAlmostEqual(d["optimization"]["duration"],1,places=2)
        cached=m.mono_optimize(file.name,row["revision"],ffmpeg)
        self.assertTrue(cached["cached"])
        self.assertAlmostEqual(cached["duration"],1,places=2)
        from types import SimpleNamespace
        from unittest.mock import patch
        mapping={"speaker":"media_player.test_speaker"}
        with patch.object(m,"read",return_value={"Cam":mapping}),patch.object(m,"entity_state",return_value={"available":True,"state":"idle","play_media":True,"stop":True}),patch.object(m,"ha") as ha:
            out=m.command({"Cam":SimpleNamespace()},{"camera":"Cam","action":"play_sound","value":file.name,"confirmed":True},ffmpeg)
            self.assertTrue(out["prepared"]["cached"])
            self.assertAlmostEqual(out["prepared"]["duration"],1,places=2)
            self.assertTrue(ha.call_args.args[2]["media_content_id"].endswith(".wav"))
            self.assertEqual(m.playback_status({"Cam":SimpleNamespace()},{"camera":"Cam"})["state"],"idle")
        self.change("original",file.name)
        self.assertEqual(m.sound_play_path(file.name),file.name)
        self.assertEqual(file.read_bytes(),original)
