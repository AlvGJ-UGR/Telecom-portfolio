#!/usr/bin/env python3
"""
test_tle_manager.py
Tests para tle_manager.py — parseo TLE, operaciones de biblioteca,
TLEs de ejemplo y propiedades derivadas.

Proyecto 03 — Estacion terrena de satelites
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))
from tle_manager import (
    TLE,
    TLELibrary,
    get_demo_satellites,
    load_tle_file,
)


class TestTLE(unittest.TestCase):
    """Tests para la clase TLE."""

    def test_from_lines_basic(self):
        """Parseo basico de TLE."""
        tle = TLE.from_lines(
            "ISS (ZARYA)",
            "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
            "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
        )
        self.assertEqual(tle.name, "ISS (ZARYA)")
        self.assertEqual(tle.epoch_year, 2025)
        self.assertAlmostEqual(tle.epoch_day, 1.5, places=6)

    def test_from_lines_inclination(self):
        """Inclinacion extraida correctamente."""
        tle = TLE.from_lines(
            "TEST",
            "1 00000U            25001.5              .00000000  00000-0  00000-0 0  9999",
            "2 00000  51.6400  80.9000 0005000  93.7000 266.4000 15.72000000000000",
        )
        self.assertAlmostEqual(tle.inclination, 51.64, places=2)

    def test_from_lines_raan(self):
        """RAAN extraido correctamente."""
        tle = TLE.from_lines(
            "TEST",
            "1 00000U            25001.5              .00000000  00000-0  00000-0 0  9999",
            "2 00000  51.6400 120.5000 0005000  93.7000 266.4000 15.72000000000000",
        )
        self.assertAlmostEqual(tle.raan, 120.5, places=2)

    def test_from_lines_eccentricity(self):
        """Excentricidad extraida correctamente (formato sin punto decimal)."""
        tle = TLE.from_lines(
            "TEST",
            "1 00000U            25001.5              .00000000  00000-0  00000-0 0  9999",
            "2 00000  51.6400  80.9000 0015000  93.7000 266.4000 15.72000000000000",
        )
        self.assertAlmostEqual(tle.eccentricity, 0.0015, places=4)

    def test_from_lines_mean_motion(self):
        """Frecuencia media extraida correctamente."""
        tle = TLE.from_lines(
            "TEST",
            "1 00000U            25001.5              .00000000  00000-0  00000-0 0  9999",
            "2 00000  51.6400  80.9000 0005000  93.7000 266.4000 14.12500000123456",
        )
        self.assertAlmostEqual(tle.mean_motion, 14.125, places=3)

    def test_semi_major_axis(self):
        """Semi-eje mayor calculado correctamente."""
        tle = TLE.from_lines(
            "ISS",
            "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
            "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
        )
        a = tle.semi_major_axis_km
        self.assertIsNotNone(a)
        # ISS orbita a ~400km, semi-eje mayor ~6771 km
        self.assertAlmostEqual(a, 6771, delta=50)

    def test_altitude(self):
        """Altitud calculada correctamente."""
        tle = TLE.from_lines(
            "ISS",
            "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
            "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
        )
        alt = tle.altitude_km
        self.assertIsNotNone(alt)
        # ISS ~400-420 km
        self.assertGreater(alt, 350)
        self.assertLess(alt, 500)

    def test_orbit_period(self):
        """Periodo orbital calculado correctamente."""
        tle = TLE.from_lines(
            "ISS",
            "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
            "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
        )
        period = tle.orbit_period_min
        self.assertIsNotNone(period)
        # ISS ~92-93 min
        self.assertGreater(period, 85)
        self.assertLess(period, 100)

    def test_orbit_type_leo(self):
        """Clasificacion LEO correcta."""
        tle = TLE.from_lines(
            "ISS",
            "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
            "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
        )
        self.assertEqual(tle.orbit_type, "LEO")

    def test_to_dict_roundtrip(self):
        """Serializacion y deserializacion."""
        tle = TLE.from_lines(
            "TEST",
            "1 00000U            25001.5              .00000000  00000-0  00000-0 0  9999",
            "2 00000  51.6400  80.9000 0005000  93.7000 266.4000 15.72000000000000",
        )
        d = tle.to_dict()
        tle2 = TLE.from_dict(d)
        self.assertEqual(tle2.name, tle.name)
        self.assertEqual(tle2.line1, tle.line1)
        self.assertEqual(tle2.line2, tle.line2)
        self.assertAlmostEqual(tle2.inclination, tle.inclination, places=4)

    def test_empty_name(self):
        """TLE con nombre vacio."""
        tle = TLE.from_lines("", "1 00000U", "2 00000  51.6400")
        self.assertEqual(tle.name, "")


class TestTLELibrary(unittest.TestCase):
    """Tests para TLELibrary."""

    def test_add_and_get(self):
        """Añadir y obtener satelites."""
        lib = TLELibrary()
        tle = TLE.from_lines("ISS", "1 25544U", "2 25544  51.6400")
        lib.add(tle)
        self.assertIsNotNone(lib.get("ISS"))
        self.assertIsNone(lib.get("NOAA"))

    def test_remove(self):
        """Eliminar satelite."""
        lib = TLELibrary()
        tle = TLE.from_lines("ISS", "1 25544U", "2 25544  51.6400")
        lib.add(tle)
        self.assertTrue(lib.remove("ISS"))
        self.assertFalse(lib.remove("ISS"))  # ya eliminado
        self.assertEqual(len(lib.names()), 0)

    def test_names(self):
        """Lista de nombres."""
        lib = TLELibrary()
        lib.add(TLE.from_lines("SAT1", "1 00001U", "2 00001  51.6400"))
        lib.add(TLE.from_lines("SAT2", "1 00002U", "2 00002  51.6400"))
        names = lib.names()
        self.assertIn("SAT1", names)
        self.assertIn("SAT2", names)
        self.assertEqual(len(names), 2)

    def test_to_json_from_json(self):
        """Serializacion JSON."""
        lib = TLELibrary()
        lib.add(TLE.from_lines("ISS", "1 25544U", "2 25544  51.6400"))
        json_str = lib.to_json()
        lib2 = TLELibrary.from_json(json_str)
        self.assertIn("ISS", lib2.names())
        self.assertAlmostEqual(lib2.get("ISS").inclination, 51.64, places=2)

    def test_save_and_load_file(self):
        """Guardar y cargar desde fichero JSON."""
        lib = TLELibrary()
        lib.add(TLE.from_lines("ISS", "1 25544U", "2 25544  51.6400"))

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            path = f.name

        try:
            lib.save_to_file(path)
            lib2 = TLELibrary.from_json(open(path).read())
            self.assertIn("ISS", lib2.names())
        finally:
            os.unlink(path)


class TestDemoSatellites(unittest.TestCase):
    """Tests para TLEs de ejemplo."""

    def test_demo_satellites_exist(self):
        """Los TLEs demo existen y son validos."""
        lib = get_demo_satellites()
        names = lib.names()
        self.assertIn("ISS (ZARYA)", names)
        self.assertIn("NOAA 19", names)
        self.assertIn("METEOR-M2 2", names)
        self.assertIn("HUBBLE", names)

    def test_demo_satellites_have_valid_data(self):
        """Los TLEs demo tienen datos numericos validos."""
        lib = get_demo_satellites()
        for name in lib.names():
            tle = lib.get(name)
            self.assertIsNotNone(tle)
            self.assertGreater(tle.inclination, 0)
            self.assertGreater(tle.mean_motion, 0)
            self.assertIsNotNone(tle.altitude_km)
            self.assertGreater(tle.altitude_km, 0)


class TestLoadTLEFile(unittest.TestCase):
    """Tests para carga de ficheros TLE."""

    def test_load_celestrak_format(self):
        """Carga de fichero en formato CelesTrak."""
        tle_content = """ISS (ZARYA)
1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008
2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145
NOAA 19
1 33591U 09005A   25001.50000000  .00000032  00000-0  00000-0 0  9991
2 33591  99.1878 200.5000 0015680 120.3000 239.8000 14.12450000123456
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".tle", delete=False) as f:
            f.write(tle_content)
            path = f.name

        try:
            lib = load_tle_file(path)
            names = lib.names()
            self.assertIn("ISS (ZARYA)", names)
            self.assertIn("NOAA 19", names)
            self.assertAlmostEqual(lib.get("ISS (ZARYA)").inclination, 51.6416, places=4)
            self.assertAlmostEqual(lib.get("NOAA 19").inclination, 99.1878, places=4)
        finally:
            os.unlink(path)

    def test_load_direct_tle_format(self):
        """Carga de TLE sin cabecera (2LE directo)."""
        tle_content = """1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008
2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".tle", delete=False) as f:
            f.write(tle_content)
            path = f.name

        try:
            lib = load_tle_file(path)
            self.assertEqual(len(lib.names()), 1)
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
