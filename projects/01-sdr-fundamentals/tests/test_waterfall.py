"""Tests del waterfall (sin hardware). Ejecutar: python3 -m unittest discover -s tests -v"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np

# Import functions directly (not the module) to avoid import issues
from waterfall import (
    compute_psd_frame,
    generate_demo_iq,
    DEFAULT_DYNAMIC_RANGE_DB,
    DEFAULT_NPERSEG,
    DEFAULT_COLORMAP,
    DEFAULT_FPS,
)


class TestGenerateDemoIQ(unittest.TestCase):
    """Pruebas de generación de IQ sintético."""

    def test_shape(self):
        iq = generate_demo_iq(1024, 2.4e6, np.random.default_rng(0))
        self.assertEqual(len(iq), 1024)

    def test_complex64(self):
        iq = generate_demo_iq(512, 2.4e6, np.random.default_rng(0))
        self.assertEqual(iq.dtype, np.complex64)

    def test_finite(self):
        iq = generate_demo_iq(2048, 2.4e6, np.random.default_rng(0))
        self.assertTrue(np.all(np.isfinite(iq)))

    def test_deterministic(self):
        """Mismo seed → mismo resultado."""
        iq1 = generate_demo_iq(1024, 2.4e6, np.random.default_rng(42))
        iq2 = generate_demo_iq(1024, 2.4e6, np.random.default_rng(42))
        np.testing.assert_array_equal(iq1, iq2)


class TestComputePSDFRAME(unittest.TestCase):
    """Pruebas del cálculo de PSD por frame."""

    def setUp(self):
        self.rng = np.random.default_rng(0)
        self.iq = generate_demo_iq(4096, 2.4e6, self.rng)

    def test_output_shape(self):
        freqs, psd_db = compute_psd_frame(self.iq, 2.4e6, 1024)
        # welch con nperseg=1024 devuelve 1024 bins (no len(iq))
        self.assertEqual(len(freqs), 1024)
        self.assertEqual(len(psd_db), 1024)

    def test_frequencies_centered(self):
        """Las frecuencias deben estar centradas en 0 (baseband)."""
        freqs, _ = compute_psd_frame(self.iq, 2.4e6, 1024)
        self.assertAlmostEqual(freqs[len(freqs) // 2], 0.0, places=3)

    def test_psd_finite(self):
        freqs, psd_db = compute_psd_frame(self.iq, 2.4e6, 1024)
        self.assertTrue(np.all(np.isfinite(psd_db)))

    def test_psd_units_db(self):
        """El PSD debe estar en dB (log10)."""
        _, psd_db = compute_psd_frame(self.iq, 2.4e6, 1024)
        # Los valores deben ser negativos (potencia relativa)
        self.assertTrue(np.all(psd_db < 0))

    def test_nfft_limit(self):
        """Con nfft > len(iq), debe usar len(iq) como límite."""
        freqs, psd_db = compute_psd_frame(self.iq, 2.4e6, 8192)
        self.assertEqual(len(freqs), len(self.iq))

    def test_consistent_with_welch(self):
        """Verificar que la PSD tiene la forma esperada para IQ con tonos."""
        freqs, psd_db = compute_psd_frame(self.iq, 2.4e6, 2048)
        # El tono a +50 kHz debe aparecer como un pico
        idx_50k = np.argmin(np.abs(freqs - 50e3))
        idx_center = len(freqs) // 2
        # El pico debe ser mayor que el fondo (al menos en 3 dB)
        self.assertGreater(psd_db[idx_50k], psd_db[idx_center] + 3)


class TestConstants(unittest.TestCase):
    """Pruebas de las constantes del módulo."""

    def test_defaults(self):
        self.assertEqual(DEFAULT_NPERSEG, 1024)
        self.assertEqual(DEFAULT_DYNAMIC_RANGE_DB, 60)
        self.assertEqual(DEFAULT_COLORMAP, "viridis")
        self.assertEqual(DEFAULT_FPS, 5)


class TestWaterfallMatrixShape(unittest.TestCase):
    """Pruebas de la forma de la matriz waterfall."""

    def test_frequency_axis_matches_fft(self):
        """El eje de frecuencias debe coincidir con el FFT."""
        rng = np.random.default_rng(0)
        iq = generate_demo_iq(4096, 2.4e6, rng)
        freqs, _ = compute_psd_frame(iq, 2.4e6, 1024)
        # La frecuencia de Nyquist debe estar en el borde
        nyquist = 2.4e6 / 2
        self.assertAlmostEqual(abs(freqs[0]), nyquist, delta=1e4)
        self.assertAlmostEqual(abs(freqs[-1]), nyquist, delta=1e4)

    def test_symmetric_frequency_axis(self):
        """El eje de frecuencias debe ser simétrico."""
        rng = np.random.default_rng(0)
        iq = generate_demo_iq(4096, 2.4e6, rng)
        freqs, _ = compute_psd_frame(iq, 2.4e6, 1024)
        center = len(freqs) // 2
        for i in range(min(center, 10)):
            self.assertAlmostEqual(abs(freqs[center - i]), abs(freqs[center + i]), delta=10)


if __name__ == "__main__":
    unittest.main()
