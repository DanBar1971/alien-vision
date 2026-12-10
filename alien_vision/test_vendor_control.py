"""Offline regression for explicit Tuya / Xiaomi control; no live camera or cloud."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import Mock,patch,AsyncMock

import av_vendor_control as v
import av_tuya_ipc as dp
import av_vendor_worker as worker

sys.path.insert(0,str(Path(__file__).parent/"vendor"))
from xiaomi_camera_native.protocol import cloud,miss

def cfg():
    return N(cameras={"Tuya":N(onvif=N(host="192.168.1.25"),live=N(streams={})),
                      "Mi":N(onvif=N(host=None),live=N(streams={})),
                      "Other":N(onvif=N(host="192.168.1.30"),live=N(streams={}))},
             go2rtc=N(model_dump=lambda:{"streams":{"Mi":["xiaomi://12345:de@192.168.1.26?did=54321&model=chuangmi.camera.046c04"]}}))

def body(vendor,name,action,**kw):
    return {"vendor":vendor,"camera":name,"action":action,"confirmed":True,**kw}

class Native(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        path=Path(self.temp.name)
        self.patches=[patch.object(v.profiles,"PATH",path/"profile.json"),patch.object(v.vault,"VAULT",path/"vault"),patch.object(v,"GO_CONFIG",(path/"go2rtc.yml",)),patch.object(v,"allowed_move",return_value=True)]
        for p in self.patches:p.start()
        v.LAST.clear()
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup();v.LAST.clear()

    def test_tuya_probe_writes_only_known_mapping(self):
        dev=Mock()
        dev.status.return_value={"dps":{"101":True,"160":70,"105":False,"111":False,"115":"PRIVATE_EVENT"}}
        result=dp.operate(dev,"probe")
        self.assertEqual(result["status"],"authenticated")
        self.assertNotIn("PRIVATE_EVENT",str(result))
        self.assertEqual([x["id"] for x in result["fields"]],["101","160"])
        dev.set_value.assert_not_called()
        for bad in ("105","111","160"):
            self.assertEqual(dp.operate(dev,"write",bad,True,False)["status"],"unsupported")
        self.assertEqual(dp.operate(dev,"write","101",False,False)["status"],"conflict")
        dev.set_value.assert_not_called()
        dev.status.side_effect=[{"dps":{"101":True}},{"dps":{"101":False}}]
        self.assertEqual(dp.operate(dev,"write","101",False,True)["status"],"confirmed")
        dev.set_value.assert_called_once_with(101,False)

    def test_tuya_vault_and_binding(self):
        c=cfg()
        with patch.object(v,"run_worker",return_value={"status":"authenticated",**dp.report({"101":True,"160":70})}) as run:
            self.assertEqual(v.execute(c,body("tuya","Tuya","status"),"dan")["status"],"setup_required")
            secret="1234567890abcdef"
            r=v.execute(c,body("tuya","Tuya","probe",device="device123",key=secret,version="3.3"),"dan")
            self.assertEqual(r["status"],"authenticated");self.assertNotIn(secret,str(r))
            path=v.vault.vault_path("dan","tuya:Tuya","192.168.1.25")
            self.assertNotIn(secret.encode(),path.read_bytes())
            self.assertEqual(path.stat().st_mode&0o777,0o600)
            self.assertEqual(v.execute(c,body("tuya","Tuya","status"),"dan")["status"],"ready")
            self.assertEqual(v.execute(c,body("tuya","Tuya","status"),"other")["status"],"setup_required")
            with self.assertRaises(ValueError):v.execute(c,body("tuya","Other","status"),"dan")
            v.LAST.clear()
            with self.assertRaises(ValueError):v.execute(c,body("tuya","Tuya","write",dp="111",value=True,expected=False,mapping_confirmed=True),"dan")
            with self.assertRaises(ValueError):v.execute(c,body("tuya","Tuya","write",dp="101",value=False,expected=True,mapping_confirmed=False),"dan")
            run.return_value={"status":"confirmed",**dp.report({"101":False})}
            v.execute(c,body("tuya","Tuya","write",dp="101",value=False,expected=True,mapping_confirmed=True),"dan")
            self.assertEqual(run.call_args.args[0]["key"],secret)
            v.execute(c,body("tuya","Tuya","disconnect"),"dan")
            self.assertFalse(path.exists())

    def test_xiaomi_opt_in_and_model_allowlist(self):
        c=cfg()
        self.assertEqual(v.MODELS,set(miss.PAN_TILT_MODELS))
        v.GO_CONFIG[0].write_text('xiaomi:\n  "12345": "token-for-test"\n')
        with patch.object(v,"run_worker",return_value={"status":"authenticated","model":"chuangmi.camera.046c04"}) as run,patch.object(v,"invert_direction",return_value="move_right"):
            r=v.execute(c,body("xiaomi","Mi","status"),"dan")
            self.assertEqual(r["status"],"setup_required");self.assertTrue(r["token_available"]);run.assert_not_called()
            with self.assertRaises(ValueError):v.execute(c,body("xiaomi","Mi","move",direction="left"),"dan")
            with self.assertRaises(ValueError):v.execute(c,body("xiaomi","Mi","probe",manual_only=False),"dan")
            self.assertEqual(v.execute(c,body("xiaomi","Mi","probe",manual_only=True),"dan")["status"],"authenticated")
            self.assertEqual(v.execute(c,body("xiaomi","Mi","status"),"dan")["status"],"ready")
            self.assertEqual(v.execute(c,body("xiaomi","Mi","status"),"other")["status"],"setup_required")
            v.LAST.clear();run.return_value={"status":"accepted"}
            self.assertEqual(v.execute(c,body("xiaomi","Mi","move",direction="left"),"dan")["status"],"accepted")
            self.assertEqual(run.call_args.args[0]["direction"],"right")
            self.assertEqual(run.call_args.args[0]["token"],"token-for-test")
            v.allowed_move.return_value=False;v.LAST.clear()
            self.assertEqual(v.execute(c,body("xiaomi","Mi","move",direction="left"),"dan")["status"],"blocked")
            v.execute(c,body("xiaomi","Mi","disconnect"),"dan")
            self.assertEqual(v.execute(c,body("xiaomi","Mi","status"),"dan")["status"],"setup_required")

class XiaomiWorker(unittest.IsolatedAsyncioTestCase):
    async def test_control_only_probe_and_step(self):
        c=AsyncMock()
        c.devices.return_value=[cloud.CameraDevice("54321","Mi","chuangmi.camera.046c04","192.168.1.26")]
        client=AsyncMock()
        payload=dict(vendor="xiaomi",host="192.168.1.26",account="12345",region="de",did="54321",model="chuangmi.camera.046c04",token="dummy",action="probe")
        with patch.object(cloud,"XiaomiCloud",return_value=c),patch.object(miss.MissClient,"connect",new=AsyncMock(return_value=client)) as connect:
            self.assertEqual((await worker.xiaomi(payload))["status"],"authenticated")
            self.assertFalse(connect.call_args.kwargs["start_video"]);client.pan_tilt.assert_not_awaited()
            self.assertEqual((await worker.xiaomi(dict(payload,action="move",direction="left")))["status"],"accepted")
            client.pan_tilt.assert_awaited_once_with("left")
            self.assertEqual(client.close.await_count,2)

if __name__=="__main__":unittest.main()
