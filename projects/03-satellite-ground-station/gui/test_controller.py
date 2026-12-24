#!/usr/bin/env python3
"""
test_controller.py — pruebas headless del controlador (Proyecto 03).

El Controller es el unico consumidor de tle_manager / rotctld_client /
skyfield_tracker; estas pruebas verifican su contrato publico sin UI.

Ejecutar:
  python3 -m pytest gui/test_controller.py -q
"""

import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from controller import (
    Controller,
    validate_angle,
    validate_freq,
    APP_TITLE,
    APP_VERSION,
    DEFAULT_OBSERVER_LAT,
    DEFAULT_OBSERVER_LON,
    DEFAULT_OBSERVER_ELEV,
    DEFAULT_SDR_FREQ_HZ,
    DEFAULT_TRACK_INTERVAL,
)

ISS_LINE1 = "1 25544U 98067A   21288.54062427  .00001903  00000+0  92806-4 0  9993"
ISS_LINE2 = "2 25544  51.6442 115.3072 0006406  41.7848 299.4153 15.60533046316897"


class TestValidators(unittest.TestCase):
    def test_validate_angle_ok(self):
        self.assertAlmostEqual(validate_angle(45.0, 0.0, 90.0, "x"), 45.0)

    def test_validate_angle_out_of_range(self):
        with self.assertRaises(ValueError):
            validate_angle(120.0, 0.0, 90.0, "elevacion")

    def test_validate_freq_ok(self):
        self.assertAlmostEqual(validate_freq(137_100_000.0), 137_100_000.0)

    def test_validate_freq_rejects_garbage(self):
        for bad in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                validate_freq(bad)


class TestControllerConstruction(unittest.TestCase):
    def test_defaults_exposed(self):
        self.assertIn("Satellite Ground Station", APP_TITLE)
        self.assertEqual(APP_VERSION, "0.1.0")
        self.assertAlmostEqual(DEFAULT_OBSERVER_LAT, 40.4168, places=4)
        self.assertAlmostEqual(DEFAULT_OBSERVER_LON, -3.7038, places=4)
        self.assertAlmostEqual(DEFAULT_OBSERVER_ELEV, 650.0, places=1)
        self.assertAlmostEqual(DEFAULT_SDR_FREQ_HZ, 137_100_000.0)
        self.assertEqual(DEFAULT_TRACK_INTERVAL, 2.0)

    def test_rejects_bad_observer(self):
        with self.assertRaises(ValueError):
            Controller(demo=True, observer_lat=95.0)
        with self.assertRaises(ValueError):
            Controller(demo=True, observer_lon=-200.0)

    def test_rejects_bad_interval(self):
        with self.assertRaises(ValueError):
            Controller(demo=True, track_interval=0)

    def test_context_manager(self):
        with Controller(demo=True) as c:
            c.load_demo_library()
            self.assertTrue(len(c.satellite_names()) > 0)


class TestTLELibrary(unittest.TestCase):
    def setUp(self):
        self.c = Controller(demo=True)

    def tearDown(self):
        self.c.shutdown()

    def test_load_demo_library(self):
        self.c.load_demo_library()
        names = self.c.satellite_names()
        self.assertIn("ISS (ZARYA)", names)
        self.assertGreaterEqual(len(names), 4)

    def test_add_remove_tle(self):
        tle = self.c.add_tle("TEST-SAT", ISS_LINE1, ISS_LINE2)
        self.assertEqual(tle.name, "TEST-SAT")
        self.assertIn("TEST-SAT", self.c.satellite_names())
        self.assertTrue(self.c.remove_tle("TEST-SAT"))
        self.assertNotIn("TEST-SAT", self.c.satellite_names())
        self.assertFalse(self.c.remove_tle("NOPE"))

    def test_add_tle_rejects_garbage(self):
        with self.assertRaises(ValueError):
            self.c.add_tle("BAD", "not a tle", "also bad")

    def test_satellites_info_shape(self):
        self.c.load_demo_library()
        info = self.c.satellites_info()
        expected = {"name", "epoch", "orbit_type", "altitude_km",
                    "period_min", "inclination_deg", "mean_motion", "selected"}
        self.assertTrue(all(expected <= set(d) for d in info))

    def test_select_unknown_raises(self):
        self.c.load_demo_library()
        with self.assertRaises(ValueError):
            self.c.select_satellite("MISSING")


class TestTracking(unittest.TestCase):
    def setUp(self):
        self.c = Controller(demo=True, track_interval=0.05)
        self.c.load_demo_library()

    def tearDown(self):
        self.c.shutdown()

    def test_start_requires_satellite(self):
        with self.assertRaises(ValueError):
            self.c.start_tracking()

    def test_tracking_produces_history(self):
        self.c.select_satellite("ISS (ZARYA)")
        self.c.start_tracking()
        self.assertTrue(self.c.tracking)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if len(self.c.snapshot()["history"]) >= 2:
                break
            time.sleep(0.05)
        self.c.stop_tracking()
        self.assertFalse(self.c.tracking)
        snap = self.c.snapshot()
        self.assertGreaterEqual(len(snap["history"]), 2)
        pos = snap["position"]
        self.assertIsNotNone(pos)
        self.assertIn("az_deg", pos)
        self.assertTrue(0.0 <= pos["az_deg"] < 360.0)

    def test_stop_is_idempotent(self):
        self.c.select_satellite("ISS (ZARYA)")
        self.c.start_tracking()
        self.c.stop_tracking()
        self.c.stop_tracking()  # no debe lanzar


class TestRotor(unittest.TestCase):
    def test_demo_mode_connects(self):
        with Controller(demo=True) as c:
            self.assertTrue(c.rotor_connect())
            st = c.rotor_state()
            self.assertTrue(st["connected"])
            self.assertEqual(st["mode"], "demo")

    def test_point_requires_connection(self):
        c = Controller(demo=False, port=1)  # puerto muerto
        try:
            with self.assertRaises(ConnectionError):
                c.rotor_point(10.0, 45.0)
        finally:
            c.shutdown()

    def test_rotctld_failure_reported(self):
        c = Controller(demo=False, host="127.0.0.1", port=1, timeout=0.2)
        try:
            ok = c.rotor_connect()
            self.assertFalse(ok)
            st = c.rotor_state()
            self.assertFalse(st["connected"])
            self.assertIsNotNone(st["error"])
        finally:
            c.shutdown()


class TestConfig(unittest.TestCase):
    def test_set_observer_updates_state(self):
        with Controller(demo=True) as c:
            c.set_observer(10.0, 20.0, 100.0)
            info = c.observer_info()
            self.assertAlmostEqual(info["lat_deg"], 10.0)
            self.assertAlmostEqual(info["lon_deg"], 20.0)

    def test_set_observer_validates(self):
        with Controller(demo=True) as c:
            with self.assertRaises(ValueError):
                c.set_observer(95.0, 0.0)

    def test_set_sdr_freq(self):
        with Controller(demo=True) as c:
            c.set_sdr_freq(437_100_000.0)
            self.assertAlmostEqual(c.sdr_freq(), 437_100_000.0)
            with self.assertRaises(ValueError):
                c.set_sdr_freq(-5.0)


class TestSnapshot(unittest.TestCase):
    def test_snapshot_json_safe(self):
        import json
        with Controller(demo=True) as c:
            c.load_demo_library()
            c.select_satellite("NOAA 19")
            snap = c.snapshot()
            # No debe lanzar: serializacion completa
            text = json.dumps(snap)
            self.assertGreater(len(text), 50)
            for key in ("app", "utc", "demo", "tracking", "observer",
                        "satellites", "selected", "sdr_freq_hz", "rotor",
                        "history", "passes", "logs"):
                self.assertIn(key, snap)
            self.assertTrue(snap["demo"])

    def test_shutdown_idempotent(self):
        c = Controller(demo=True)
        c.shutdown()
        c.shutdown()  # no debe lanzar


if __name__ == "__main__":
    unittest.main()