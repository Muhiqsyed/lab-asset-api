import json
import pathlib
import unittest
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import make_server


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server = make_server(pathlib.Path(self.temp.name) / "test.sqlite3", 0)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.root = f"http://127.0.0.1:{self.server.server_port}"
        self.asset = dict(tag="LAB-01", name="Desktop", location="Network Lab", status="available")

    def request(self, method, path, data=None):
        request = Request(self.root + path, method=method,
                          data=None if data is None else json.dumps(data).encode(),
                          headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request, timeout=3)
        except HTTPError as error:
            response = error
        with response:
            payload = response.read()
            return response.code, json.loads(payload) if payload else None

    def test_crud_and_filter(self):
        self.assertEqual(self.request("POST", "/assets", self.asset), (201, self.asset))
        path = "/assets/LAB-01"
        self.assertEqual(self.request("GET", path), (200, self.asset))
        self.asset["status"] = "repair"
        self.assertEqual(self.request("PUT", path, self.asset), (200, self.asset))
        self.assertEqual(self.request("GET", "/assets?status=available"), (200, []))
        self.assertEqual(self.request("GET", "/assets?status=repair"), (200, [self.asset]))
        self.assertEqual(self.request("DELETE", path), (204, None))
        self.assertEqual(self.request("GET", path)[0], 404)

    def test_rejects_duplicate_and_bad_data(self):
        self.assertEqual(self.request("POST", "/assets", self.asset)[0], 201)
        self.assertEqual(self.request("POST", "/assets", self.asset)[0], 409)
        self.assertEqual(self.request("POST", "/assets", dict(self.asset, status="unknown"))[0], 400)
        self.assertEqual(self.request("GET", "/assets?status=repair&extra=bad")[0], 400)
        self.assertEqual(self.request("PUT", "/assets/LAB-01", dict(self.asset, tag="LAB-02"))[0], 400)
        self.assertEqual(self.request("DELETE", "/assets")[0], 405)


if __name__ == "__main__":
    unittest.main()
