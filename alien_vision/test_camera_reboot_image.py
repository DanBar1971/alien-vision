"""Offline regression tests. No network or real camera commands."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from frigate.api import av_camera_manager as m

class RebootTests(unittest.TestCase):
    def setUp(self):
        self.cams={"test":SimpleNamespace(onvif=SimpleNamespace(host="192.168.10.2",user="test",password="test"))}
        m.REBOOT_TICKETS.clear()
        m.REBOOT_LAST.clear()
        self.addCleanup(m.REBOOT_TICKETS.clear)
        self.addCleanup(m.REBOOT_LAST.clear)
        self.ticket="test-ticket"
        m.REBOOT_TICKETS["test"]=(self.ticket,"192.168.10.2","serial-1",m.time.monotonic()+120)

    def test_invalid_or_expired_never_connects(self):
        with patch.object(m.socket,"create_connection") as connect:
            self.assertEqual(m.reboot(self.cams,"test","wrong")["status"],"probe_required")
            m.REBOOT_TICKETS["test"]=(self.ticket,"192.168.10.2","serial-1",m.time.monotonic()-1)
            self.assertEqual(m.reboot(self.cams,"test",self.ticket)["status"],"probe_required")
            connect.assert_not_called()

    def test_identity_change_never_sends_command(self):
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as factory:
            session=factory.return_value
            session.login.return_value=True
            session.query.side_effect=[{"SerialNo":"other"},["camera"]]
            self.assertEqual(m.reboot(self.cams,"test",self.ticket)["status"],"identity_changed")
            session.exchange.assert_not_called()

    def test_one_shot_ack_and_cooldown(self):
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as factory:
            session=factory.return_value
            session.login.return_value=True
            session.session=123
            session.query.side_effect=[{"SerialNo":"serial-1"},["camera"]]
            session.exchange.return_value={"Ret":100}
            self.assertEqual(m.reboot(self.cams,"test",self.ticket)["status"],"acknowledged")
            self.assertEqual(m.reboot(self.cams,"test",self.ticket)["status"],"probe_required")
            m.REBOOT_TICKETS["test"]=(self.ticket,"192.168.10.2","serial-1",m.time.monotonic()+120)
            self.assertEqual(m.reboot(self.cams,"test",self.ticket)["status"],"cooldown")
            session.exchange.assert_called_once_with(1450,{"Name":"OPMachine","SessionID":"0x0000007B","OPMachine":{"Action":"Reboot"}})

    def test_ambiguous_disconnect_is_not_retried(self):
        with patch.object(m.socket,"create_connection"),patch.object(m,"Session") as factory:
            session=factory.return_value
            session.login.return_value=True
            session.session=123
            session.query.side_effect=[{"SerialNo":"serial-1"},["camera"]]
            session.exchange.side_effect=ConnectionError()
            self.assertEqual(m.reboot(self.cams,"test",self.ticket)["status"],"unverified")
            self.assertEqual(m.reboot(self.cams,"test",self.ticket)["status"],"probe_required")
            session.exchange.assert_called_once()

if __name__=="__main__":
    unittest.main()
