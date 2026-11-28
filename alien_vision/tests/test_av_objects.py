import sys
import unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import av_objects as o
class ObjectProxyTests(unittest.TestCase):
    def test_registered_only(self):
        with patch.object(o.registry,"_read",return_value={"servers":[]}):
            with self.assertRaises(ValueError):o.request("192.168.1.175")
    def test_proxy_fixed_endpoint(self):
        server={"ip":"192.168.1.175","port":8098,"token":"a"*32}
        with patch.object(o.registry,"_read",return_value={"servers":[server]}),patch.object(o.http.client,"HTTPConnection") as conn:
            c=conn.return_value
            r=c.getresponse.return_value;r.status=200;r.read.return_value=b'{"models":[],"ready":true}'
            self.assertTrue(o.request(server["ip"])["ready"])
            c.request.assert_called_once_with("GET","/api/v1/objects",body=None,headers={"Authorization":"Bearer "+"a"*32,"Accept":"application/json"})
            with self.assertRaises(ValueError):o.request(server["ip"],{"action":"remove","name":"test"})
            with self.assertRaises(ValueError):o.request(server["ip"],{"action":"seed_all","url":"https://example.com"})
            o.request(server["ip"],{"action":"seed_all"})
            self.assertEqual(c.request.call_args.args[1],"/api/v1/objects")
