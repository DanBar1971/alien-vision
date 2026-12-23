import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_dispatch as d

class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=patch.object(d,"ROOT",Path(self.tmp.name))
        self.root.start()
        self.addCleanup(self.root.stop)
        self.reg=patch.object(d.registry,"read",return_value={"processing_mode":"B","servers":[{"name":"Acer","ip":"192.168.1.175","port":8098,"key_configured":True,"capabilities":["plate"]}]})
        self.reg.start()
        self.addCleanup(self.reg.stop)

    def test_default_off_and_camera_validation(self):
        self.assertFalse(d.config()["enabled"])
        with self.assertRaises(ValueError):
            d.save({"enabled":True,"cameras":["unknown"],"server":"192.168.1.175"},["Camera-Sul"])
        with patch.object(d,"event_list") as events:
            d.run_once()
            events.assert_not_called()

    def test_dispatch_deduplicates_and_only_keeps_metadata(self):
        d.save({"enabled":True,"cameras":["Camera-Sul"],"server":"192.168.1.175"},["Camera-Sul","Camera-Norte"])
        ev={"id":"evt1","camera":"Camera-Sul","label":"car","end_time":time.time()}
        with patch.object(d,"event_list",return_value=[ev]),patch.object(d,"vehicle_crop",return_value=b"synthetic-image"),patch.object(d.registry,"probe",return_value={"ok":True,"found":True,"formatted":"AB-12-CD","crop_b64":"private","ms":123}) as p:
            d.run_once()
            d.run_once()
            self.assertEqual(p.call_count,1)
            self.assertEqual(p.call_args.args[0]["mode"],"vehicle")
            self.assertEqual(d.state()["evt1"]["candidate"],"AB-12-CD")
            self.assertNotIn("private",(d.ROOT/"av_dispatch_results.json").read_text())

    def test_scan_and_crop_error_visible_without_transfer(self):
        d.save({"enabled":True,"cameras":["Camera-Sul"],"server":"192.168.1.175"},["Camera-Sul"])
        ev={"id":"evt1","camera":"Camera-Sul","label":"car","end_time":time.time()}
        with patch.object(d,"event_list",return_value=[ev]),patch.object(d,"vehicle_crop",side_effect=ValueError("Snapshot limpo indisponível.")),patch.object(d.registry,"probe") as probe:
            d.run_once()
            probe.assert_not_called()
            self.assertEqual(d.STATUS["state"],"error")
            self.assertEqual(d.STATUS["scan"]["eligible_by_camera"],{"Camera-Sul":1})
            info = d.diagnostic_config()
            self.assertEqual(info["_scan"]["mode"],"B")
            self.assertEqual(info["_worker_state"],"error")
            self.assertNotIn("evt1",str(info))
            self.assertEqual(d.state()["evt1"]["status"],"error")
            self.assertEqual(d.STATUS["message"],"Snapshot limpo indisponível.")

    def test_local_mode_never_sends(self):
        d.save({"enabled":True,"cameras":["Camera-Sul"],"server":"192.168.1.175"},["Camera-Sul"])
        d.registry.read.return_value["processing_mode"]="local"
        with patch.object(d,"event_list") as p:
            d.run_once()
            p.assert_not_called()

    def test_invalid_box_never_fetches_frame(self):
        with patch.object(d,"local_get") as p:
            try:
                import cv2
            except ImportError:
                self.skipTest("OpenCV not installed")
            with self.assertRaises(ValueError):
                d.vehicle_crop({"id":"evt1","data":{"box":[0,0,2,2]}})
            p.assert_not_called()

    def test_fairness_serves_other_camera_even_with_older_backlog(self):
        cams=["Camera-Norte","Camera-Sul"]
        d.save({"enabled":True,"cameras":cams,"server":"192.168.1.175"},cams)
        now=time.time()
        rows={cams[0]:[{"id":"n"+str(i),"camera":cams[0],"end_time":now-100+i} for i in range(3)],
              cams[1]:[{"id":"s1","camera":cams[1],"end_time":now-1}]}
        with patch.object(d,"event_list",side_effect=lambda camera,*args:rows[camera]),patch.object(d,"vehicle_crop",return_value=b"synthetic-image") as crop,patch.object(d.registry,"probe",return_value={"ok":True,"found":False}) as probe:
            for _ in range(4):d.run_once()
            self.assertEqual([x.args[0]["id"] for x in crop.call_args_list],["n0","s1","n1","n2"])
            self.assertEqual(probe.call_count,4)
            d.run_once()
            self.assertEqual(probe.call_count,4)

    def test_camera_scan_failure_does_not_block_healthy_camera(self):
        cams=["Camera-Norte","Camera-Sul"]
        d.save({"enabled":True,"cameras":cams,"server":"192.168.1.175"},cams)
        ev={"id":"s1","camera":cams[1],"end_time":time.time()}
        def scan(camera,*args):
            if camera==cams[0]:raise OSError("Synthetic camera query failure")
            return [ev]
        with patch.object(d,"event_list",side_effect=scan),patch.object(d,"vehicle_crop",return_value=b"synthetic-image"),patch.object(d.registry,"probe",return_value={"ok":True,"found":False}) as probe:
            d.run_once()
            self.assertEqual(probe.call_count,1)
            self.assertEqual(d.STATUS["scan"]["unavailable_cameras"],[cams[0]])
            self.assertEqual(d.STATUS["scan"]["eligible_by_camera"],{cams[1]:1})
            d.run_once()
            self.assertEqual(probe.call_count,1)
            self.assertEqual(d.STATUS["state"],"error")

    def test_all_camera_scans_fail_without_transfer(self):
        cams=["Camera-Norte","Camera-Sul"]
        d.save({"enabled":True,"cameras":cams,"server":"192.168.1.175"},cams)
        with patch.object(d,"event_list",side_effect=ValueError("Synthetic failure")),patch.object(d.registry,"probe") as probe:
            d.run_once()
            probe.assert_not_called()
            self.assertEqual(d.STATUS["scan"]["unavailable_cameras"],cams)
            self.assertEqual(d.STATUS["scan"]["eligible_by_camera"],{})
            self.assertEqual(d.STATUS["state"],"error")

    def test_fair_queue_preserves_retry_limits(self):
        now=1000
        events=[{"id":name,"camera":"Camera-Norte","end_time":900+i} for i,name in enumerate(["done","recent","exhausted","retry","fresh"])]
        rows={"done":{"camera":"Camera-Norte","status":"candidate","attempt":1,"time":990},
              "recent":{"camera":"Camera-Norte","status":"error","attempt":1,"time":990},
              "exhausted":{"camera":"Camera-Norte","status":"error","attempt":2,"time":900},
              "retry":{"camera":"Camera-Norte","status":"error","attempt":1,"time":900}}
        self.assertEqual([e["id"] for e in d.pending_events(events,rows,["Camera-Norte"],now)],["retry","fresh"])

    def test_partial_camera_selection_preserves_global_state(self):
        cams=["Camera-Norte","Camera-Sul"]
        d.save({"enabled":True,"cameras":["Camera-Norte"],"server":"192.168.1.175"},cams)
        d.save_camera({"camera":"Camera-Sul","selected":True,"confirmed":True},cams)
        c=d.config()
        self.assertEqual(set(c["cameras"]),set(cams))
        self.assertTrue(c["enabled"])
        self.assertEqual(c["server"],"192.168.1.175")
        d.save_camera({"camera":"Camera-Norte","selected":False,"confirmed":True},cams)
        with self.assertRaises(ValueError):d.save_camera({"camera":"Camera-Sul","selected":False,"confirmed":True},cams)
        self.assertEqual(d.config()["cameras"],["Camera-Sul"])

if __name__=="__main__":
    unittest.main()
