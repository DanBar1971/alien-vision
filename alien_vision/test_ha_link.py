"""No real network or HA credentials. Verify scoped data and safe re-pairing."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import av_ha_link as h

class LinkTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patch.stopall)
        patch.object(h,"ROOT",Path(self.temp.name)).start()
        patch.dict(os.environ,{"ALIEN_VISION_STANDALONE":"1"}).start()
        h.CACHE.update(until=0,data=None)
        self.cams={"Sul":object(),"Norte":object()}
        self.raw=[{"entity_id":"sensor.patio","state":"23.5","attributes":{"unit_of_measurement":"°C","friendly_name":"Pátio"}},{"entity_id":"binary_sensor.porta","state":"off","attributes":{"device_class":"door"}},{"entity_id":"person.private","state":"home","attributes":{}}]
        self.conn={"host":"192.168.1.10","port":8123,"tls":False,"token":"fake-token-not-a-real-secret","allow_http":True}

    def pair(self):
        with patch.object(h,"request",return_value=self.raw):
            return h.connect(self.conn,self.cams)

    def test_pairing_and_privacy(self):
        result=self.pair()
        self.assertTrue(result["connection"]["configured"])
        self.assertNotIn("token",result["connection"])
        self.assertNotIn(self.conn["token"],str(result))
        self.assertEqual(h.path().stat().st_mode & 0o777,0o600)
        with patch.object(h,"request",return_value=self.raw) as req:
            self.assertEqual(len(h.entities()["entities"]),2)
            h.save_camera({"camera":"Sul","position":"top-right","items":[{"entity":"sensor.patio","label":"Temperatura"}]},self.cams)
            out=h.overlay(self.cams,["Sul","Norte"])
            self.assertEqual(out,{"cameras":{"Sul":{"position":"top-right","online":True,"offset_x":0,"offset_y":0,"items":[{"label":"Temperatura","value":"23.5","unit":"°C"}]}}})
            self.assertEqual(req.call_count,1)
            h.CACHE.update(until=0,data=None)
        with patch.object(h,"request",side_effect=ValueError("offline")):
            out=h.overlay(self.cams,["Sul"])["cameras"]["Sul"]
            self.assertFalse(out["online"]);self.assertEqual(out["items"][0]["value"],"—")

    def test_per_camera_sensor_order_persists(self):
        self.pair()
        with patch.object(h,"request",return_value=self.raw):
            a={"entity":"sensor.patio","label":"Temperatura"}
            b={"entity":"binary_sensor.porta","label":"Porta"}
            for camera in ("Sul","Norte"):
                h.save_camera({"camera":camera,"position":"bottom-right","items":[b,a],"offset_x":-10,"offset_y":5},self.cams)
            h.save_camera({"camera":"Sul","position":"bottom-right","items":[a,b]},self.cams)
            self.assertEqual(h.read()["cameras"]["Sul"]["items"],[a,b])
            self.assertEqual(h.public(self.cams)["cameras"]["Sul"]["items"],[a,b])
            out=h.overlay(self.cams,["Sul","Norte"])["cameras"]
            self.assertEqual([x["label"] for x in out["Sul"]["items"]],["Temperatura","Porta"])
            self.assertEqual([x["label"] for x in out["Norte"]["items"]],["Porta","Temperatura"])
            self.assertEqual((out["Sul"]["offset_x"],out["Sul"]["offset_y"]),(-10,5))

    def test_switch_osd_read_only(self):
        switch="switch.maquina_lavar_roupa_tomada_1"
        self.raw.append({"entity_id":switch,"state":"on","attributes":{"friendly_name":"Máquina lavar roupa","device_class":"outlet"}})
        self.pair()
        item={"entity":switch,"label":"Máquina lavar roupa"}
        with patch.object(h,"_transport",return_value=self.raw) as transport:
            self.assertIn(switch,[x["entity"] for x in h.entities()["entities"]])
            h.save_camera({"camera":"Sul","position":"top-left","items":[item]},self.cams)
            self.assertEqual(h.read()["cameras"]["Sul"]["items"],[item])
            for state,expected in (("on","Ligado"),("off","Desligado"),("unknown","—"),("unavailable","—")):
                self.raw[-1]["state"]=state
                h.CACHE.update(until=0,data=None)
                result=h.overlay(self.cams,["Sul","Norte"])["cameras"]
                self.assertEqual(result["Sul"]["items"],[{"label":item["label"],"value":expected,"unit":""}])
                self.assertNotIn("Norte",result)
            for service in ("turn_on","turn_off","toggle"):
                for domain in ("switch","homeassistant"):
                    with self.assertRaises(ValueError):
                        h.request("POST","/services/"+domain+"/"+service,{"entity_id":switch})
            with self.assertRaises(ValueError):
                h.request("POST","/states/"+switch,{"state":"on"})
            self.assertTrue(all(c.args[:2]==("GET","/states") for c in transport.call_args_list))

    def test_other_osd_domains_are_read_only(self):
        examples={"light.lamp":("on","Ligado"),"fan.exhaust":("off","Desligado"),"cover.blind":("closed","Fechado"),"lock.door":("locked","Trancado"),"climate.room":("heat","heat"),"select.mode":("eco","eco"),"number.level":("42","42"),"sensor.custom":("7","7"),"binary_sensor.custom":("on","Ativo"),"automation.test":("off","Desativada"),"weather.home":("rainy","rainy")}
        for entity,(state,_) in examples.items():
            self.raw.append({"entity_id":entity,"state":state,"attributes":{}})
        for entity in ("person.hidden","device_tracker.hidden","input_text.secret","camera.private","text.secret"):
            self.raw.append({"entity_id":entity,"state":"private","attributes":{}})
        self.pair()
        with patch.object(h,"_transport",return_value=self.raw) as transport:
            discovered={x["entity"] for x in h.entities()["entities"]}
            self.assertTrue(set(examples)<=discovered)
            self.assertFalse({"person.hidden","device_tracker.hidden","input_text.secret","camera.private","text.secret"} & discovered)
            for entity,(_,expected) in examples.items():
                h.save_camera({"camera":"Sul","position":"top-left","items":[{"entity":entity,"label":"Estado"}]},self.cams)
                self.assertEqual(h.overlay(self.cams,["Sul"])["cameras"]["Sul"]["items"][0]["value"],expected)
                for service in ("turn_on","turn_off","toggle"):
                    with self.assertRaises(ValueError):
                        h.request("POST","/services/"+entity.split(".")[0]+"/"+service,{"entity_id":entity})
            self.assertTrue(all(c.args[:2]==("GET","/states") for c in transport.call_args_list))

    def test_offsets(self):
        self.pair()
        with patch.object(h,"request",return_value=self.raw):
            value={"camera":"Sul","position":"bottom-right","items":[{"entity":"sensor.patio","label":"T"}],"offset_x":-10,"offset_y":-20}
            h.save_camera(value,self.cams)
            out=h.overlay(self.cams,["Sul"])["cameras"]["Sul"]
            self.assertEqual((out["offset_x"],out["offset_y"]),(-10,-20))
            for invalid in (101,True,1.5):
                with self.assertRaises(ValueError):h.save_camera({**value,"offset_x":invalid},self.cams)
    def test_connection_change_requires_new_token_and_clears_mapping(self):
        self.pair();old=h.connection_id()
        with patch.object(h,"request",return_value=self.raw):
            h.save_camera({"camera":"Sul","position":"top-left","items":[{"entity":"sensor.patio","label":"T"}]},self.cams)
            with self.assertRaises(ValueError):h.connect({**self.conn,"host":"192.168.1.11","token":""},self.cams)
            h.connect({**self.conn,"host":"192.168.1.11"},self.cams)
            self.assertNotEqual(old,h.connection_id())
            self.assertEqual(h.overlay(self.cams,["Sul"]),{"cameras":{}})

    def test_reject_unsafe_target_and_operations(self):
        for host in ["127.0.0.1","169.254.169.254","8.8.8.8","example.com"]:
            with self.assertRaises(ValueError):h.target(host,8123,False)
        with self.assertRaises(ValueError):h.connect({**self.conn,"allow_http":False},self.cams)
        with self.assertRaises(ValueError):h.request("POST","/services/lock/unlock",{})
        with self.assertRaises(ValueError):h.save_camera({"camera":"invalid","position":"top-right","items":[]},self.cams)
        with self.assertRaises(ValueError):h.save_camera({"camera":"Sul","position":"top-right","items":[{"entity":"person.private","label":"X"}]},self.cams)

if __name__=="__main__":unittest.main()
