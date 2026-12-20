"""Tests del modulo de mapas ADS-B (sin hardware). Ejecutar: python3 -m unittest discover -s tests -v"""
import csv
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np

from adsb_map import (
    EARTH_RADIUS_KM,
    generate_demo_aircraft,
    plot_matplotlib,
)


class TestGenerateDemoAircraft(unittest.TestCase):
    """Pruebas de generacion de aviones sinteticos."""

    def setUp(self):
        self.rng = np.random.default_rng(0)

    def test_shape(self):
        aircraft = generate_demo_aircraft(self.rng, 40.0, -3.0, n=20)
        self.assertEqual(len(aircraft), 20)

    def test_keys(self):
        aircraft = generate_demo_aircraft(self.rng, 40.0, -3.0, n=1)
        ac = aircraft[0]
        for key in ["lat", "lon", "alt_baro_ft", "flight", "hex", "range_km", "bearing_deg"]:
            self.assertIn(key, ac)

    def test_range_within_limit(self):
        aircraft = generate_demo_aircraft(self.rng, 40.0, -3.0, n=50, max_range_km=200)
        for ac in aircraft:
            self.assertLessEqual(ac["range_km"], 200)
            self.assertGreaterEqual(ac["range_km"], 5)

    def test_altitudes_plausible(self):
        aircraft = generate_demo_aircraft(self.rng, 40.0, -3.0, n=50)
        for ac in aircraft:
            self.assertGreaterEqual(ac["alt_baro_ft"], 3000)
            self.assertLessEqual(ac["alt_baro_ft"], 40000)

    def test_deterministic(self):
        rng1 = np.random.default_rng(42)
        rng2 = np.random.default_rng(42)
        a1 = generate_demo_aircraft(rng1, 40.0, -3.0, n=10)
        a2 = generate_demo_aircraft(rng2, 40.0, -3.0, n=10)
        for x, y in zip(a1, a2):
            self.assertAlmostEqual(x["lat"], y["lat"], places=5)
            self.assertAlmostEqual(x["lon"], y["lon"], places=5)

    def test_different_seeds_different_results(self):
        a1 = generate_demo_aircraft(np.random.default_rng(1), 40.0, -3.0, n=10)
        a2 = generate_demo_aircraft(np.random.default_rng(2), 40.0, -3.0, n=10)
        # Debe haber al menos un avion con lat diferente
        self.assertTrue(
            any(abs(a1[i]["lat"] - a2[i]["lat"]) > 0.01 for i in range(len(a1)))
        )

    def test_bearing_distribution(self):
        """Los bearings deben cubrir [0, 360]."""
        aircraft = generate_demo_aircraft(self.rng, 40.0, -3.0, n=50)
        bearings = [ac["bearing_deg"] for ac in aircraft]
        self.assertGreaterEqual(max(bearings), 300)
        self.assertLessEqual(min(bearings), 60)

    def test_lat_lon_reasonable(self):
        """Las coordenadas deben estar razonablemente cerca de la estacion."""
        aircraft = generate_demo_aircraft(self.rng, 40.0, -3.0, n=50, max_range_km=300)
        for ac in aircraft:
            # Distancia max ~300 km → ~2.7 grados
            self.assertLess(abs(ac["lat"] - 40.0), 3.0)
            self.assertLess(abs(ac["lon"] + 3.0), 3.1)


class TestPlotMatplotlib(unittest.TestCase):
    """Pruebas del ploteo con matplotlib."""

    def setUp(self):
        self.rng = np.random.default_rng(0)
        self.aircraft = generate_demo_aircraft(self.rng, 40.0, -3.0, n=20)

    def test_png_output(self):
        """Debe generar un archivo PNG valido."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            out_path = f.name
        plot_matplotlib(self.aircraft, 40.0, -3.0, 300, 5, out_path, "default")
        self.assertTrue(os.path.exists(out_path))
        self.assertGreater(os.path.getsize(out_path), 1000)  # no es un archivo vacio
        os.unlink(out_path)

    def test_png_satellite_style(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            out_path = f.name
        plot_matplotlib(self.aircraft, 40.0, -3.0, 300, 5, out_path, "satellite")
        self.assertTrue(os.path.exists(out_path))
        self.assertGreater(os.path.getsize(out_path), 1000)
        os.unlink(out_path)

    def test_png_terrain_style(self):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            out_path = f.name
        plot_matplotlib(self.aircraft, 40.0, -3.0, 300, 5, out_path, "terrain")
        self.assertTrue(os.path.exists(out_path))
        self.assertGreater(os.path.getsize(out_path), 1000)
        os.unlink(out_path)

    def test_empty_aircraft(self):
        """Debe funcionar con 0 aviones."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            out_path = f.name
        plot_matplotlib([], 40.0, -3.0, 300, 5, out_path, "default")
        self.assertTrue(os.path.exists(out_path))
        os.unlink(out_path)

    def test_single_aircraft(self):
        """Debe funcionar con 1 avion."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            out_path = f.name
        plot_matplotlib([self.aircraft[0]], 40.0, -3.0, 300, 5, out_path, "default")
        self.assertTrue(os.path.exists(out_path))
        os.unlink(out_path)

    def test_range_circles(self):
        """Las circunferencias deben estar en el plot."""
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            out_path = f.name
        plot_matplotlib(self.aircraft, 40.0, -3.0, 300, 3, out_path, "default")
        self.assertTrue(os.path.exists(out_path))
        os.unlink(out_path)


if __name__ == "__main__":
    unittest.main()
