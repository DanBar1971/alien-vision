import unittest
import tempfile
from pathlib import Path
import av_ptz
from types import SimpleNamespace as NS
from unittest.mock import Mock,patch
import av_tapo_native as n
import av_tapo_worker as w

def config(source="tapo://admin:HASH@192.168.1.25:8800?subtype=1"):
    return NS(cameras={"lab":NS(live=NS(streams={"Tapo":"lab"}),enabled_in_config=True)},
        go2rtc=NS(model_dump=lambda:{"streams":{"lab":[source]}}))

class Native(unittest.TestCase):
    def body(self,action="probe",value=None):
        return {"camera":"lab","user":"admin","password":"secret","action":action,"value":value,"confirmed":True}
    def test_scope(self):
        self.assertEqual(n.validate(config(),self.body())[0],"192.168.1.25")
        for source in ("rtsp://192.168.1.25","tapo://127.0.0.1:8800","tapo://8.8.8.8:8800","tapo://192.168.1.25:443"):
            with self.assertRaises(ValueError):n.validate(config(source),self.body())
        with self.assertRaises(ValueError):n.validate(config(),dict(self.body(),ip="192.168.1.1"))
        with self.assertRaises(ValueError):n.validate(config(),self.body("move","continuous"))
    def test_readonly(self):
        rpc=lambda method:{"method":"multipleRequest","params":{"requests":[{"method":method}]}}
        self.assertTrue(w.permitted(rpc("getDeviceInfo"),False))
        self.assertFalse(w.permitted(rpc("setPatrolStatus"),False))
        self.assertFalse(w.permitted(rpc("manualCalibrate"),True))
        self.assertTrue(w.permitted(rpc("motorMove"),True))
        self.assertFalse(w.permitted({"method":"get","system":{"name":["foo"]}},False))
    def test_upstream_cruise_retry_disabled(self):
        class Upstream:
            def executeFunction(self,method,params,retry=False):
                return retry
        c=w.adapter(Upstream)()
        self.assertIs(c.executeFunction("getDeviceInfo",{}),True)
        self.assertIs(c.executeFunction("motorMove",{}),True)
    def camera(self):
        c=Mock()
        c.getPrivacyMode.return_value={"enabled":"off"}
        c.getAutoTrackTarget.return_value={"enabled":"off"}
        c.getCruise.return_value={"patrol":{"patrol":{"action":"idle"}}}
        c.getMotorCapability.return_value={"motor":{"capability":{"x":"1"}},"error_code":0}
        c.getForceWhitelampState.return_value=True
        c.getPresets.return_value={"1":"A","2":"B"}
        c.getAudioConfig.return_value={"audio_config":{"speaker":{"volume":"40"},"microphone":{"volume":"20"}}}
        c.basicInfo={"device_info":{"basic_info":{"device_model":"C200","sw_version":"1.0"}}}
        c.transport.method="tpap"
        return c
    def test_probe_never_writes(self):
        c=self.camera()
        result=w.operation(c,"probe",None)
        self.assertEqual(result["status"],"authenticated")
        self.assertTrue(result["motor"])
        self.assertTrue(result["light"])
        c.moveMotor.assert_not_called();c.setPatrolStatus.assert_not_called();c.setForceWhitelampState.assert_not_called()
    def test_commands(self):
        c=self.camera()
        self.assertEqual(w.operation(c,"move","left"),{"status":"accepted"})
        c.moveMotor.assert_called_once_with(-5,0)
        c.getCruise.return_value={"patrol":{"patrol":{"action":"moving"}}}
        self.assertEqual(w.operation(c,"move","left"),{"status":"blocked"})
        c.moveMotor.assert_called_once()
        c.setPatrolStatus.assert_not_called()
        self.assertEqual(w.operation(c,"light",False),{"status":"accepted","state":True})
        c.setForceWhitelampState.assert_called_once_with(False)
        self.assertFalse(c.allow_write)
    def test_c610_explicit_motor_trial(self):
        c=self.camera()
        c.basicInfo={"device_info":{"basic_info":{"device_model":"C610"}}}
        c.getMotorCapability.return_value={}
        self.assertEqual(w.motor_mode(c),"experimental")
        self.assertEqual(w.operation(c,"move","left"),{"status":"accepted"})
        c.moveMotor.assert_called_once_with(-5,0)
    def test_preset_add_uses_current_position(self):
        c=self.camera()
        result=w.operation(c,"preset_add","Porta")
        self.assertEqual(result["status"],"accepted")
        c.executeFunction.assert_called_once_with("addMotorPostion",{"preset":{"set_preset":{"name":"Porta","save_ptz":"1"}}})
        c.moveMotor.assert_not_called()
    def test_spotlight_toggle_once(self):
        c=self.camera()
        c.getWhitelampStatus.return_value={"status":"0"}
        self.assertEqual(w.operation(c,"light",False),{"status":"accepted","state":False})
        c.reverseWhitelampStatus.assert_not_called()
        c.getWhitelampStatus.side_effect=[{"status":"0"},{"status":"1"}]
        self.assertEqual(w.operation(c,"light",True),{"status":"accepted","state":True})
        c.reverseWhitelampStatus.assert_called_once()
    def test_session_scoped_to_admin_cookie_and_camera(self):
        n.SESSIONS.clear();n.LAST.clear()
        scope="a"*64;other="b"*64
        status={"camera":"lab","action":"status","confirmed":True}
        with patch.object(n,"run_worker",return_value={"status":"authenticated","model":"C610"}) as worker:
            self.assertEqual(n.session_operation(config(),status,scope)["status"],"login_required")
            self.assertEqual(n.session_operation(config(),self.body(),scope)["status"],"authenticated")
            self.assertEqual(n.session_operation(config(),status,scope)["model"],"C610")
            self.assertEqual(n.session_operation(config(),status,other)["status"],"login_required")
            n.LAST.clear()
            worker.return_value={"status":"accepted","state":True}
            result=n.session_operation(config(),{"camera":"lab","action":"light","value":True,"confirmed":True},scope)
            self.assertTrue(result["info"]["light"])
            self.assertEqual(worker.call_args.args[1]["password"],"secret")
            self.assertEqual(n.session_operation(config(),dict(status,action="disconnect"),scope)["status"],"disconnected")
            self.assertEqual(n.session_operation(config(),status,scope)["status"],"login_required")
        n.SESSIONS.clear();n.LAST.clear()
    def test_tapo_axes(self):
        with tempfile.TemporaryDirectory() as d,patch.object(av_ptz,"PATH",Path(d)/"ptz.json"):
            av_ptz.save({"cameras":[{"name":"lab","pan":True,"tilt":False}]},{"lab":NS(onvif=NS(host=None))})
            self.assertEqual(n.validate(config(),self.body("move","left"))[1]["value"],"right")
            self.assertEqual(n.validate(config(),self.body("move","right"))[1]["value"],"left")
            self.assertEqual(n.validate(config(),self.body("move","up"))[1]["value"],"up")
            self.assertEqual(n.validate(config(),self.body("preset","1"))[1]["value"],"1")
    def test_persistent_vault(self):
        n.SESSIONS.clear();n.LAST.clear()
        status={"camera":"lab","action":"status","confirmed":True}
        with tempfile.TemporaryDirectory() as d,patch.object(n,"VAULT",Path(d)/"vault"),patch.object(n,"run_worker",return_value={"status":"authenticated","model":"C610"}) as worker:
            result=n.session_operation(config(),dict(self.body(),remember=True),"a"*64,"daniel")
            self.assertTrue(result["saved"])
            path=n.vault_path("daniel","lab","192.168.1.25")
            self.assertNotIn(b"secret",path.read_bytes())
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            self.assertEqual((n.VAULT/"key").stat().st_mode & 0o777,0o600)
            n.SESSIONS.clear();n.LAST.clear()
            self.assertTrue(n.session_operation(config(),status,"b"*64,"daniel")["cached"])
            self.assertEqual(n.session_operation(config(),status,"c"*64,"other")["status"],"login_required")
            self.assertEqual(n.session_operation(config("tapo://admin:HASH@192.168.1.26:8800"),status,"b"*64,"daniel")["status"],"login_required")
            worker.return_value={"status":"accepted"}
            n.session_operation(config(),{"camera":"lab","action":"move","value":"left","confirmed":True},"b"*64,"daniel")
            self.assertEqual(worker.call_args.args[1]["password"],"secret")
            n.session_operation(config(),dict(status,action="disconnect"),"b"*64,"daniel")
            self.assertFalse(path.exists())
            self.assertEqual(n.session_operation(config(),status,"d"*64,"daniel")["status"],"login_required")
        n.SESSIONS.clear();n.LAST.clear()
    def test_unsupported(self):
        c=self.camera();c.getMotorCapability.return_value={}
        self.assertEqual(w.operation(c,"move","left"),{"status":"unsupported"})
        c.moveMotor.assert_not_called()
        c.getForceWhitelampState.return_value=None
        self.assertEqual(w.operation(c,"light",True),{"status":"unsupported"})
        c.setForceWhitelampState.assert_not_called()

if __name__=="__main__":unittest.main()
