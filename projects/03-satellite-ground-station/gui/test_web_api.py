#!/usr/bin/env python3
"""
test_web_api.py — pruebas headless de la API REST (Flask test_client).

Ejecutar:
  python3 -m pytest gui/test_web_api.py -q
"""

import io
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import flask  # noqa: F401
except ImportError:  # pragma: no cover
    unittest.skipAll = True
    raise unittest.SkipTest("flask no disponible")

from controller import Controller
from web.server import create_app

ISS_LINE1 = "1 25544U 98067A   21288.54062427  .00001903  00000+0  92806-4 0  9993"
ISS_LINE2 = "2 25544  51.6442 115.3072 0006406  41.7848 299.4153 15.60533046316897"


class WebApiTestCase(unittest.TestCase):
    def setUp(self):
        self.controller = Controller(demo=True, track_interval=0.05)
        self.app = create_app(self.controller)
        self.client = self.app.test_client()

    def tearDown(self):
        self.controller.shutdown()


class TestPages(WebApiTestCase):
    def test_index_serves_html(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Satellite Ground Station", r.data)

    def test_static_assets(self):
        for path in ("/static/css/style.css", "/static/js/app.js"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)

    def test_unknown_api_path_404_json(self):
        r = self.client.get("/api/nope")
        self.assertEqual(r.status_code, 404)
        self.assertIn("error", r.get_json())


class TestSatellites(WebApiTestCase):
    def test_state_lists_satellites(self):
        r = self.client.get("/api/state")
        self.assertEqual(r.status_code, 200)
        snap = r.get_json()
        self.assertTrue(snap["demo"])
        # El modo demo arranca con la biblioteca demo ya cargada
        self.assertGreaterEqual(len(snap["satellites"]), 4)

        r = self.client.post("/api/demo")
        self.assertEqual(r.status_code, 200)

    def test_add_select_remove(self):
        r = self.client.post("/api/satellites", json={
            "name": "TEST-SAT", "line1": ISS_LINE1, "line2": ISS_LINE2})
        self.assertEqual(r.status_code, 201)

        r = self.client.post("/api/satellites/TEST-SAT/select")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/api/state").get_json()["selected"],
                         "TEST-SAT")

        r = self.client.delete("/api/satellites/TEST-SAT")
        self.assertEqual(r.status_code, 200)
        r = self.client.delete("/api/satellites/TEST-SAT")
        self.assertEqual(r.status_code, 404)

    def test_add_invalid_tle_400(self):
        r = self.client.post("/api/satellites", json={
            "name": "BAD", "line1": "xxx", "line2": "yyy"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("error", r.get_json())

    def test_select_unknown_404(self):
        r = self.client.post("/api/satellites/NOPE/select")
        self.assertEqual(r.status_code, 404)

    def test_tle_file_upload(self):
        content = f"TEST SAT\r\n{ISS_LINE1}\r\n{ISS_LINE2}\r\n".encode()
        r = self.client.post("/api/tle-file", data={"file": (io.BytesIO(content), "tle.txt")},
                             content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["added"], 1)

    def test_tle_file_missing_400(self):
        r = self.client.post("/api/tle-file", json={})
        self.assertEqual(r.status_code, 400)


class TestTrackingEndpoints(WebApiTestCase):
    def test_start_requires_satellite_409(self):
        r = self.client.post("/api/tracking/start")
        self.assertEqual(r.status_code, 409)

    def test_start_stop(self):
        self.client.post("/api/demo")
        self.client.post("/api/satellites/ISS (ZARYA)/select")
        r = self.client.post("/api/tracking/start")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(self.client.get("/api/state").get_json()["tracking"])
        r = self.client.post("/api/tracking/stop")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(self.client.get("/api/state").get_json()["tracking"])


class TestRotorEndpoints(WebApiTestCase):
    def test_demo_connect_and_state(self):
        r = self.client.post("/api/rotor/connect")
        self.assertEqual(r.status_code, 200)
        rotor = self.client.get("/api/state").get_json()["rotor"]
        self.assertTrue(rotor["connected"])

    def test_point_home_stop_in_demo(self):
        self.client.post("/api/rotor/connect")
        self.assertEqual(self.client.post("/api/rotor/point",
                                          json={"az": 180, "el": 45}).status_code, 200)
        self.assertEqual(self.client.post("/api/rotor/home").status_code, 200)
        self.assertEqual(self.client.post("/api/rotor/stop").status_code, 200)

    def test_point_rejected_when_disconnected(self):
        c = self.controller
        # modo rotctld, puerto muerto -> no conectado
        c._demo = False  # noqa: SLF001 (prueba de integración de estado)
        r = self.client.post("/api/rotor/point", json={"az": 10, "el": 10})
        self.assertIn(r.status_code, (409, 503))

    def test_point_invalid_payload_400(self):
        self.client.post("/api/rotor/connect")
        r = self.client.post("/api/rotor/point", json={"az": "no-es-num", "el": 0})
        self.assertEqual(r.status_code, 400)


class TestConfigEndpoints(WebApiTestCase):
    def test_observer(self):
        r = self.client.post("/api/observer", json={"lat": 10.0, "lon": 20.0, "elev": 100})
        self.assertEqual(r.status_code, 200)
        obs = self.client.get("/api/state").get_json()["observer"]
        self.assertAlmostEqual(obs["lat_deg"], 10.0)

    def test_observer_invalid_400(self):
        r = self.client.post("/api/observer", json={"lat": 95.0, "lon": 0.0, "elev": 0})
        self.assertEqual(r.status_code, 400)

    def test_frequency(self):
        r = self.client.post("/api/frequency", json={"hz": 437_100_000})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/api/state").get_json()["sdr_freq_hz"], 437_100_000)

    def test_frequency_invalid_400(self):
        r = self.client.post("/api/frequency", json={"hz": -1})
        self.assertEqual(r.status_code, 400)


if __name__ == "__main__":
    unittest.main()