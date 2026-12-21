"""Tests del modulo de mapa de satelite (sin hardware). Ejecutar: python3 -m unittest discover -s tests -v"""
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np

from satellite_map import (
    EARTH_RADIUS_KM,
    SPEED_OF_LIGHT,
    compute_coverage_radius,
    compute_visibility,
    find_passes,
    generate_demo_orbit,
)


class TestGenerateDemoOrbit(unittest.TestCase):
    """Pruebas de orbita demo LEO."""

    def test_shape(self):
        lats, lons, alts, times = generate_demo_orbit(100, 7200)
        self.assertEqual(len(lats), 100)
        self.assertEqual(len(lons), 100)
        self.assertEqual(len(alts), 100)
        self.assertEqual(len(times), 100)

    def test_altitude_iss_like(self):
        """La altitud demo debe ser similar a ISS (~400 km)."""
        lats, lons, alts, times = generate_demo_orbit(100, 7200)
        # La altitud calculada es (a - R_earth) donde a se calcula del periodo
        # Para period_s=5800, a ~ 6778 km, alt ~ 407 km
        self.assertGreater(alts[0], 300)
        self.assertLess(alts[0], 500)

    def test_latitude_range(self):
        """La latitud debe estar dentro de +/- inclinacion."""
        lats, lons, alts, times = generate_demo_orbit(1000, 7200, inc=51.6)
        self.assertGreaterEqual(max(lats), 50)
        self.assertLessEqual(min(lats), -50)

    def test_longitude_range(self):
        """La longitud debe cubrir [-180, 180]."""
        lats, lons, alts, times = generate_demo_orbit(1000, 7200)
        self.assertGreaterEqual(max(lons), 100)
        self.assertLessEqual(min(lons), -100)

    def test_deterministic(self):
        """Mismos parametros → mismo resultado."""
        lats1, lons1, alts1, t1 = generate_demo_orbit(100, 7200)
        lats2, lons2, alts2, t2 = generate_demo_orbit(100, 7200)
        np.testing.assert_array_equal(lats1, lats2)
        np.testing.assert_array_equal(lons1, lons2)


class TestComputeCoverageRadius(unittest.TestCase):
    """Pruebas del radio de cobertura."""

    def test_station_sea_level(self):
        """A nivel del mar, el horizonte es ~0 km."""
        r = compute_coverage_radius(40.0, -3.0, 0)
        self.assertAlmostEqual(r, 0, delta=1)

    def test_station_650m(self):
        """A 650m, el horizonte geometrico es ~91 km."""
        r = compute_coverage_radius(40.0, -3.0, 650)
        expected = math.sqrt(2 * EARTH_RADIUS_KM * 0.65)
        self.assertAlmostEqual(r, expected, delta=1)

    def test_station_1000m(self):
        """A 1000m, el horizonte geometrico es ~113 km."""
        r = compute_coverage_radius(40.0, -3.0, 1000)
        expected = math.sqrt(2 * EARTH_RADIUS_KM * 1.0)
        self.assertAlmostEqual(r, expected, delta=1)

    def test_with_elevation(self):
        """Con elevacion minima, el radio se reduce."""
        r_no_el = compute_coverage_radius(40.0, -3.0, 650, min_elevation_deg=0)
        r_with_el = compute_coverage_radius(40.0, -3.0, 650, min_elevation_deg=5)
        self.assertLess(r_with_el, r_no_el)

    def test_coverage_monotonic_with_altitude(self):
        """Mayor altitud → mayor cobertura."""
        r1 = compute_coverage_radius(40.0, -3.0, 500)
        r2 = compute_coverage_radius(40.0, -3.0, 1000)
        self.assertGreater(r2, r1)


class TestComputeVisibility(unittest.TestCase):
    """Pruebas de deteccion de visibilidad."""

    def setUp(self):
        self.station_lat = 40.0
        self.station_lon = -3.0
        self.station_alt = 650

    def test_satellite_in_range(self):
        """Satelite dentro del rango de cobertura es visible."""
        sat_lats = np.array([40.5])  # cercano a estacion
        sat_lons = np.array([-3.5])
        sat_alts = np.array([400.0])  # altitud LEO
        visible = compute_visibility(sat_lats, sat_lons, sat_alts,
                                     self.station_lat, self.station_lon, self.station_alt)
        self.assertTrue(visible[0])

    def test_satellite_out_of_range(self):
        """Satelite fuera del rango no es visible."""
        sat_lats = np.array([60.0])  # lejos de estacion
        sat_lons = np.array([10.0])
        sat_alts = np.array([400.0])
        visible = compute_visibility(sat_lats, sat_lons, sat_alts,
                                     self.station_lat, self.station_lon, self.station_alt)
        self.assertFalse(visible[0])

    def test_satellite_too_low(self):
        """Satelite a altitud minima no es visible."""
        sat_lats = np.array([40.5])
        sat_lons = np.array([-3.5])
        sat_alts = np.array([50.0])  # demasiado bajo
        visible = compute_visibility(sat_lats, sat_lons, sat_alts,
                                     self.station_lat, self.station_lon, self.station_alt)
        self.assertFalse(visible[0])

    def test_multiple_satellites(self):
        """Varios satelites: algunos visibles, otros no."""
        sat_lats = np.array([40.5, 60.0, 40.2])
        sat_lons = np.array([-3.5, 10.0, -3.2])
        sat_alts = np.array([400.0, 400.0, 400.0])
        visible = compute_visibility(sat_lats, sat_lons, sat_alts,
                                     self.station_lat, self.station_lon, self.station_alt)
        self.assertTrue(visible[0])  # cercano
        self.assertFalse(visible[1])  # lejano
        self.assertTrue(visible[2])  # cercano


class TestFindPasses(unittest.TestCase):
    """Pruebas de deteccion de pases."""

    def test_no_passes(self):
        """Sin visibilidad → sin pases."""
        visible = np.array([False, False, False, False, False])
        times = np.array([0, 1, 2, 3, 4])
        passes = find_passes(visible, times, min_duration_s=2)
        self.assertEqual(len(passes), 0)

    def test_one_pass(self):
        """Un pase continuo de 3 segundos."""
        visible = np.array([False, True, True, True, False])
        times = np.array([0, 1, 2, 3, 4])
        passes = find_passes(visible, times, min_duration_s=2)
        self.assertEqual(len(passes), 1)
        self.assertEqual(passes[0][0], 1)
        self.assertEqual(passes[0][1], 4)

    def test_multiple_passes(self):
        """Dos pases separados."""
        visible = np.array([True, True, False, False, True, True])
        times = np.array([0, 1, 2, 3, 4, 5])
        passes = find_passes(visible, times, min_duration_s=1)
        self.assertEqual(len(passes), 2)

    def test_short_pass_filtered(self):
        """Pase demasiado corto se filtra."""
        visible = np.array([False, True, False])
        times = np.array([0, 1, 2])
        passes = find_passes(visible, times, min_duration_s=2)
        self.assertEqual(len(passes), 0)

    def test_pass_max_alt(self):
        """El max_alt debe ser >= 0 para pases validos."""
        visible = np.array([False, True, True, True, False])
        times = np.array([0, 1, 2, 3, 4])
        passes = find_passes(visible, times, min_duration_s=2)
        self.assertGreaterEqual(passes[0][2], 0)


class TestConstants(unittest.TestCase):
    """Pruebas de constantes del modulo."""

    def test_earth_radius(self):
        self.assertEqual(EARTH_RADIUS_KM, 6371.0)

    def test_speed_of_light(self):
        self.assertAlmostEqual(SPEED_OF_LIGHT, 299792.458, places=3)


class TestCoverageRadiusEdgeCases(unittest.TestCase):
    """Pruebas de casos borde para coverage."""

    def test_zero_elevation(self):
        """Elevacion 0 → sin correccion."""
        r0 = compute_coverage_radius(40.0, -3.0, 650, min_elevation_deg=0)
        expected = math.sqrt(2 * EARTH_RADIUS_KM * 0.65)
        self.assertAlmostEqual(r0, expected, delta=0.5)

    def test_high_elevation(self):
        """Elevacion 30 → cobertura significativamente reducida."""
        r0 = compute_coverage_radius(40.0, -3.0, 650, min_elevation_deg=0)
        r30 = compute_coverage_radius(40.0, -3.0, 650, min_elevation_deg=30)
        self.assertLess(r30, r0 * 0.9)  # al menos 10% de reduccion


if __name__ == "__main__":
    unittest.main()
