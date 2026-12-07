import os
import tempfile
import unittest
import subprocess
import shutil
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import av_osd_stream as o

class OSDStreamTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patch.stopall)
        patch.object(o.ha,"ROOT",Path(self.temp.name)).start()
        patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}).start()
        o.ha.write({"connection":{"id":"a"*32},"cameras":{"Sul":{"position":"bottom-right","items":[{"entity":"sensor.t","label":"Temperatura"}]},"Norte":{"position":"top-left","items":[{"entity":"sensor.t","label":"T"}]} }})
        self.cams={"Sul":{},"Norte":{}}
        self.streams={"Sul":"rtsp://example.invalid/sul","Norte":"rtsp://example.invalid/norte"}
        self.config=SimpleNamespace(cameras={n:SimpleNamespace(model_dump=lambda **kw:{}) for n in self.cams},go2rtc=SimpleNamespace(model_dump=lambda:{"streams":self.streams}))
    def test_opt_in_and_isolation(self):
        self.assertEqual(o.permitted_rows(self.cams,self.streams),{})
        with self.assertRaises(ValueError):o.save(self.config,{"camera":"Sul","source":"Norte","confirmed":True})
        with self.assertRaises(ValueError):o.save(self.config,{"camera":"Sul","source":"Sul;whoami","confirmed":True})
        o.save(self.config,{"camera":"Sul","source":"Sul","confirmed":True})
        g={"streams":dict(self.streams)}
        o.startup({"cameras":self.cams},g,"/usr/bin/ffmpeg")
        self.assertEqual(g["streams"]["Sul"],self.streams["Sul"])
        self.assertIn("exec:python3 /opt/frigate/frigate/api/av_osd_stream.py Sul Sul /usr/bin/ffmpeg",g["streams"]["av_osd_Sul"])
        self.assertNotIn("av_osd_Norte",g["streams"])
        self.assertTrue(o.authorized("Sul","Sul"))
        o.save(self.config,{"camera":"Sul","source":"","confirmed":True})
        self.assertFalse(o.authorized("Sul","Sul"))
    def test_changed_connection(self):
        o.save(self.config,{"camera":"Sul","source":"Sul","confirmed":True})
        cfg=o.ha.read();cfg["connection"]["id"]="b"*32;o.ha.write(cfg)
        self.assertFalse(o.authorized("Sul","Sul"))
        self.assertEqual(o.permitted_rows(self.cams,self.streams),{})
    def test_probe_registration_and_video(self):
        from unittest.mock import MagicMock
        o.save(self.config,{"camera":"Sul","source":"Sul","confirmed":True})
        con=MagicMock()
        response=con.getresponse.return_value
        response.status=200
        response.read.return_value=b'{"producers":[],"consumers":[]}'
        result=SimpleNamespace(returncode=0,stdout=b'{"streams":[{"codec_name":"h264","width":640,"height":480,"nb_read_frames":"12"}]}')
        with patch.object(o.http.client,"HTTPConnection",return_value=con),patch.object(o.shutil,"which",return_value="/usr/bin/ffprobe"),patch.object(o.subprocess,"run",return_value=result) as run:
            answer=o.diagnose(self.config,"Sul")
            self.assertTrue(answer["video"])
            self.assertEqual(answer["frames"],12)
            self.assertIn("-count_frames",run.call_args.args[0])
            self.assertIn("rtsp://127.0.0.1:8554/av_osd_Sul",run.call_args.args[0])
            result.stdout=b'{"streams":[{"codec_name":"h264","width":640,"height":480,"nb_read_frames":"N/A"}]}'
            self.assertEqual(o.diagnose(self.config,"Sul")["status"],"no_frames")
            result.stdout=b'{"streams":[{"codec_name":"h264","width":640,"height":480,"nb_read_frames":"0"}]}'
            self.assertFalse(o.diagnose(self.config,"Sul")["video"])
            response.status=404
            self.assertEqual(o.diagnose(self.config,"Sul")["status"],"not_registered")
            self.assertEqual(run.call_count,3)
    def test_bridge_health_does_not_expose_sources(self):
        from unittest.mock import MagicMock
        con=MagicMock()
        response=con.getresponse.return_value
        response.status=200
        response.read.return_value=b'{"Sul":{"producers":[{"url":"rtsp://private:secret@camera"}]}}'
        with patch.object(o.http.client,"HTTPConnection",return_value=con),patch.object(o.ha,"request",side_effect=[ValueError("offline"),[]]):
            first=o.bridge_health(self.config)
            self.assertEqual(first["ha"]["status"],"indisponível")
            second=o.bridge_health(self.config)
            self.assertEqual(second["ha"]["status"],"OK")
            self.assertIn("last_recovery",second["observed"]["HA API"])
            self.assertNotIn("secret",str(second))
    def test_real_rendered_pixels(self):
        ffmpeg=os.environ.get("AV_TEST_FFMPEG") or shutil.which("ffmpeg")
        self.assertTrue(ffmpeg,"FFmpeg is required")
        p=Path(self.temp.name)/"sensors.txt"
        o.put_text(p,"Temperatura: 13.5 °C\nHumidade: 73%")
        result=subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","color=c=black:s=640x480:r=10","-vf",o.filter_spec(p,"bottom-right"),"-frames:v","1","-threads","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],capture_output=True,timeout=15,check=True)
        self.assertEqual(len(result.stdout),640*480*3)
        self.assertGreater(sum(result.stdout),100000)
        # Upper-left quarter remains original black; text is inside the lower-right pixels.
        self.assertEqual(sum(result.stdout[:640*100*3]),0)
        moved=subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","color=c=black:s=640x480:r=10","-vf",o.filter_spec(p,"bottom-right",-20,-40),"-frames:v","1","-threads","1","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],capture_output=True,timeout=15,check=True)
        self.assertNotEqual(result.stdout,moved.stdout)
        self.assertGreater(sum(moved.stdout[:640*350*3]),100000)
if __name__=="__main__":unittest.main()
