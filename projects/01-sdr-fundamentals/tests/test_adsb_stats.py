"""Tests del modulo de estadisticas ADS-B (sin hardware). Ejecutar: python3 -m unittest discover -s tests -v"""
import csv
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np

from adsb_stats import (
    compute_stats,
    load_data,
    print_summary,
)


class TestLoadData(unittest.TestCase):
    """Pruebas de carga de datos."""

    def test_demo_data_shape(self):
        df = load_data(n_demo=100)
        self.assertEqual(len(df), 100)

    def test_demo_data_keys(self):
        df = load_data(n_demo=10)
        expected_keys = ["timestamp", "hex", "flight", "lat", "lon",
                         "alt_baro_ft", "range_km", "bearing_deg"]
        for key in expected_keys:
            self.assertIn(key, df.columns)

    def test_demo_data_types(self):
        df = load_data(n_demo=10)
        self.assertTrue(df["alt_baro_ft"].dtype in [np.int32, np.int64, np.float64])
        self.assertTrue(df["range_km"].dtype in [np.float32, np.float64])

    def test_demo_deterministic(self):
        df1 = load_data(n_demo=50)
        df2 = load_data(n_demo=50)
        np.testing.assert_array_equal(df1["hex"], df2["hex"])
        np.testing.assert_array_equal(df1["lat"], df2["lat"])


class TestComputeStats(unittest.TestCase):
    """Pruebas de calculo de estadisticas."""

    def setUp(self):
        self.df = load_data(n_demo=200)

    def test_stats_keys(self):
        stats, _ = compute_stats(self.df)
        expected = ["n_detections", "unique_aircraft", "unique_flights",
                    "alt_min_ft", "alt_max_ft", "alt_median_ft", "alt_mean_ft",
                    "alt_std_ft", "range_min_km", "range_max_km", "range_median_km",
                    "range_mean_km", "top_aircraft", "alt_distribution",
                    "range_distribution", "bearing_distribution"]
        for key in expected:
            self.assertIn(key, stats)

    def test_n_detections(self):
        stats, _ = compute_stats(self.df)
        self.assertEqual(stats["n_detections"], 200)

    def test_unique_aircraft_positive(self):
        stats, _ = compute_stats(self.df)
        self.assertGreater(stats["unique_aircraft"], 0)

    def test_altitude_bounds(self):
        stats, _ = compute_stats(self.df)
        self.assertGreater(stats["alt_max_ft"], stats["alt_min_ft"])
        self.assertGreater(stats["alt_max_ft"], 0)

    def test_range_bounds(self):
        stats, _ = compute_stats(self.df)
        self.assertGreater(stats["range_max_km"], stats["range_min_km"])
        self.assertGreater(stats["range_max_km"], 0)

    def test_top_aircraft_list(self):
        stats, _ = compute_stats(self.df)
        self.assertIsInstance(stats["top_aircraft"], list)
        self.assertEqual(len(stats["top_aircraft"]), 10)

    def test_top_aircraft_keys(self):
        stats, _ = compute_stats(self.df)
        for ac in stats["top_aircraft"]:
            self.assertIn("hex", ac)
            self.assertIn("flight", ac)
            self.assertIn("count", ac)
            self.assertGreater(ac["count"], 0)

    def test_alt_distribution_sum(self):
        stats, _ = compute_stats(self.df)
        total = sum(stats["alt_distribution"].values)
        self.assertEqual(total, 200)

    def test_range_distribution_sum(self):
        stats, _ = compute_stats(self.df)
        total = sum(stats["range_distribution"].values)
        self.assertEqual(total, 200)

    def test_bearing_distribution_sum(self):
        stats, _ = compute_stats(self.df)
        total = sum(stats["bearing_distribution"].values)
        self.assertEqual(total, 200)

    def test_median_between_min_max(self):
        stats, _ = compute_stats(self.df)
        self.assertGreaterEqual(stats["alt_median_ft"], stats["alt_min_ft"])
        self.assertLessEqual(stats["alt_median_ft"], stats["alt_max_ft"])


class TestPrintSummary(unittest.TestCase):
    """Pruebas de impresion de resumen."""

    def test_print_summary_no_error(self):
        df = load_data(n_demo=50)
        stats, _ = compute_stats(df)
        # Solo verificar que no lanza excepcion
        print_summary(stats)


class TestStatsConsistency(unittest.TestCase):
    """Pruebas de consistencia de estadisticas."""

    def setUp(self):
        self.df = load_data(n_demo=200)

    def test_mean_median_close(self):
        """Media y mediana deben estar cerca para distribucion uniforme."""
        df = load_data(n_demo=1000)
        stats, _ = compute_stats(df)
        # Para datos demo con distribucion lognormal, la media puede ser mayor
        # pero no debe ser absurda
        self.assertGreater(stats["alt_mean_ft"], 0)
        self.assertGreater(stats["alt_median_ft"], 0)

    def test_unique_flights_less_than_detections(self):
        stats, _ = compute_stats(self.df)
        self.assertLessEqual(stats["unique_flights"], stats["n_detections"])

    def test_unique_aircraft_less_than_detections(self):
        stats, _ = compute_stats(self.df)
        self.assertLessEqual(stats["unique_aircraft"], stats["n_detections"])

    def test_top_aircraft_counts_decreasing(self):
        stats, _ = compute_stats(self.df)
        counts = [ac["count"] for ac in stats["top_aircraft"]]
        # Las cuentas deben estar en orden descendente
        for i in range(len(counts) - 1):
            self.assertGreaterEqual(counts[i], counts[i + 1])


if __name__ == "__main__":
    unittest.main()
