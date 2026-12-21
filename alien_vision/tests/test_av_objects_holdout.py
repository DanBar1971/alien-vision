"""Contract for the authenticated LAN object proxy; no external connections."""
import base64
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_objects as o

class HoldoutProxyTests(unittest.TestCase):
    def setUp(self):
        self.body={"action":"validate","name":"Vehicles","category":"car",
                   "unknown":False,"label":"A","image_b64":base64.b64encode(bytes.fromhex("ffd8ff")+b"synthetic").decode()}
        self.reg=patch.object(o.registry,"_read",return_value={"servers":[{"ip":"192.168.1.175","port":8098,"token":"synthetic-test-token"}]})
        self.reg.start()
        self.addCleanup(self.reg.stop)
        self.conn=Mock()
        self.conn.getresponse.return_value.status=200
        self.conn.getresponse.return_value.read.return_value=json.dumps({"models":[],"result":{"correct":True}}).encode()
        self.http=patch.object(o.http.client,"HTTPConnection",return_value=self.conn)
        self.connection=self.http.start()
        self.addCleanup(self.http.stop)

    def test_known_and_unknown_exact_fields(self):
        for body in (self.body,{**{k:v for k,v in self.body.items() if k!="label"},"unknown":True}):
            self.assertTrue(o.request("192.168.1.175",body)["result"]["correct"])
            args,kwargs=self.conn.request.call_args
            self.assertEqual(args,("POST","/api/v1/objects"))
            self.assertEqual(json.loads(kwargs["body"]),body)
            self.assertEqual(kwargs["headers"]["Authorization"],"Bearer synthetic-test-token")
        self.assertEqual(self.connection.call_count,2)

    def test_invalid_requests_never_connect(self):
        for changes in ({"unknown":"false"},{"unknown":True},{"category":"person"},
                        {"label":""},{"image_b64":"invalid"},{"path":"file"}):
            with self.assertRaises(ValueError):o.request("192.168.1.175",{**self.body,**changes})
        with self.assertRaises(ValueError):o.request("192.168.1.999",self.body)
        self.connection.assert_not_called()

    def test_denial_is_not_a_success(self):
        self.conn.getresponse.return_value.status=403
        with self.assertRaisesRegex(ValueError,"Acesso recusado"):o.request("192.168.1.175",self.body)
        self.conn.close.assert_called_once()

if __name__=="__main__":unittest.main()
