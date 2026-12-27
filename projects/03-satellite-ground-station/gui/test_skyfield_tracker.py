#!/usr/bin/env python3
"""
test_skyfield_tracker.py
Tests para skyfield_tracker.py — calculo orbital, prediccion de pases,
correccion Doppler. Requiere skyfield instalado.

Proyecto 03 — Estacion terrena de satelites
"""

import math
import os
import sys
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))

try:
    from skyfield.api import load, wgs84, EarthSatellite

    SKYFIELD_AVAILABLE = True
except ImportError:
    SKYFIELD_AVAILABLE = False


def _make_tle():
    """Devuelve lineas TLE de la ISS (formato valido)."""
    return (
        "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
        "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
    )


def _make_satellite():
    """Crea un EarthSatellite con TLE de la ISS."""
    l1, l2 = _make_tle()
    ts = load.timescale()
    return EarthSatellite(l1, l2, "ISS (ZARYA)", ts)


def _make_observer():
    """Observador en Madrid."""
    from skyfield_tracker import Observer
    return Observer(lat_deg=40.4168, lon_deg=-3.7038, elevation_m=650.0)


@unittest.skipUnless(SKYFIELD_AVAILABLE, "skyfield no instalado")
class TestSkyfieldTracker(unittest.TestCase):
    """Tests para SkyfieldTracker."""

    def setUp(self):
        self.sat = _make_satellite()
        self.observer = _make_observer()
        from skyfield_tracker import SkyfieldTracker
        l1, l2 = _make_tle()
        self.tracker = SkyfieldTracker(self.sat, self.observer, l1, l2)

    def test_tracker_name(self):
        """Nombre del satelite."""
        self.assertEqual(self.tracker.name, "ISS (ZARYA)")

    def test_tracker_epoch(self):
        """Epoch del TLE."""
        self.assertIn("2025", self.tracker.epoch)

    def test_current_position_visible(self):
        """Posicion actual calculada sin errores."""
        pos = self.tracker.current_position()
        self.assertEqual(pos.name, "ISS (ZARYA)")
        self.assertIsNotNone(pos.timestamp)
        self.assertGreaterEqual(pos.az_deg, 0)
        self.assertLess(pos.az_deg, 360)
        self.assertIsNotNone(pos.el_deg)
        self.assertGreater(pos.distance_km, 0)

    def test_current_position_at_specific_time(self):
        """Posicion en tiempo especifico."""
        t = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        pos = self.tracker.current_position(t)
        self.assertIsNotNone(pos)
        self.assertEqual(pos.timestamp, t)

    def test_current_position_elevation_km_regression(self):
        """Regresion 2026-12-26: current_position(t) no debe fallar con
        el satelite sobre el horizonte (Bug: alt.km sobre un Angle).

        Recorre 24 h muestreando cada 5 min; si hay instantes visibles,
        elevation_km debe ser un float > 0.
        """
        from datetime import timedelta

        base = datetime(2026, 12, 26, 0, 0, 0, tzinfo=timezone.utc)
        saw_visible = False
        for i in range(0, 24 * 60, 5):
            pos = self.tracker.current_position(base + timedelta(minutes=i))
            if pos.visible:
                saw_visible = True
                self.assertIsNotNone(pos.elevation_km)
                self.assertGreater(pos.elevation_km, 0.0)
                # LEO: altitud entre ~300 y ~2500 km para esta orbita
                self.assertLess(pos.elevation_km, 5000.0)
        # No se exige saw_visible (depende del epoch del TLE), pero en
        # cualquier caso la llamada no debe lanzar excepcion.

    def test_doppler_shift(self):
        """Correccion Doppler calculada."""
        freq = 137_100_000.0  # 137.1 MHz
        shift = self.tracker.doppler_shift_hz(freq)
        self.assertIsNotNone(shift)
        # El shift debe ser razonable (del orden de ±10 kHz para LEO)
        self.assertGreater(abs(shift), 0)
        self.assertLess(abs(shift), 100_000)  # menos de 100 kHz

    def test_doppler_correction(self):
        """Frecuencia corregida calculada."""
        freq = 137_100_000.0
        corrected = self.tracker.doppler_correction_hz(freq)
        self.assertIsNotNone(corrected)
        self.assertGreater(corrected, 0)
        # La frecuencia corregida debe ser cercana a la original
        diff = abs(corrected - freq) / freq
        self.assertLess(diff, 0.001)  # menos de 0.1% de diferencia

    def test_predict_passes(self):
        """Prediccion de pases (puede devolver 0 si no hay pases en 48h)."""
        passes = self.tracker.predict_passes(min_elevation_deg=10.0)
        self.assertIsInstance(passes, list)
        # Con un TLE de 2025 y fecha actual, puede que no haya pases
        # visibles si el TLE esta desactualizado. Verificar que no falla.

    def test_next_pass(self):
        """Proximo pase (puede ser None)."""
        nxt = self.tracker.next_pass(min_elevation_deg=10.0)
        # Puede ser None si no hay pases visibles
        if nxt is not None:
            self.assertGreater(nxt.max_elevation_deg, 0)
            self.assertGreater(nxt.duration_min, 0)
            self.assertGreater(nxt.aos_time, datetime.now(timezone.utc))

    def test_tle_lines(self):
        """Linas TLE accesibles."""
        self.assertIn("25544", self.tracker.tle_line1)
        self.assertIn("25544", self.tracker.tle_line2)


@unittest.skipUnless(SKYFIELD_AVAILABLE, "skyfield no instalado")
class TestObserver(unittest.TestCase):
    """Tests para Observer."""

    def test_skyfield_pos(self):
        """Conversion a posicion Skyfield."""
        from skyfield_tracker import Observer
        obs = Observer(lat_deg=40.4168, lon_deg=-3.7038, elevation_m=650.0)
        pos = obs.skyfield_pos
        self.assertIsNotNone(pos)

    def test_zero_observer(self):
        """Observador en el origen (0, 0, 0)."""
        from skyfield_tracker import Observer
        obs = Observer(lat_deg=0.0, lon_deg=0.0, elevation_m=0.0)
        pos = obs.skyfield_pos
        self.assertIsNotNone(pos)


@unittest.skipUnless(SKYFIELD_AVAILABLE, "skyfield no instalado")
class TestPassEvent(unittest.TestCase):
    """Tests para el dataclass PassEvent (sin skyfield)."""

    def test_pass_event_creation(self):
        """Creacion de un evento de pase."""
        from skyfield_tracker import PassEvent
        aos = datetime(2025, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        los = datetime(2025, 1, 1, 10, 10, 0, tzinfo=timezone.utc)
        max_el = datetime(2025, 1, 1, 10, 5, 0, tzinfo=timezone.utc)

        event = PassEvent(
            aos_time=aos,
            max_el_time=max_el,
            los_time=los,
            max_elevation_deg=45.0,
            duration_min=10.0,
            aos_az_deg=180.0,
            aos_el_deg=5.0,
            los_az_deg=270.0,
            los_el_deg=3.0,
        )

        self.assertEqual(event.max_elevation_deg, 45.0)
        self.assertEqual(event.duration_min, 10.0)
        self.assertAlmostEqual(event.aos_az_deg, 180.0)


@unittest.skipUnless(SKYFIELD_AVAILABLE, "skyfield no instalado")
class TestSatellitePosition(unittest.TestCase):
    """Tests para SatellitePosition (sin skyfield)."""

    def test_position_creation(self):
        """Creacion de posicion."""
        from skyfield_tracker import SatellitePosition
        pos = SatellitePosition(
            name="ISS",
            timestamp=datetime.now(timezone.utc),
            az_deg=180.0,
            el_deg=45.0,
            distance_km=420.0,
            visible=True,
            elevation_km=400.0,
            doppler_fraction=1e-6,
        )
        self.assertEqual(pos.name, "ISS")
        self.assertEqual(pos.visible, True)
        self.assertAlmostEqual(pos.distance_km, 420.0)


if __name__ == "__main__":
    unittest.main()
