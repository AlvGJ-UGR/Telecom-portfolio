#!/usr/bin/env python3
"""
test_gui.py
Tests para la logica de la GUI (gui.py).

Se centra en componentes que no requieren tkinter:
  - Argument parsing
  - Data flow (tracking display, SDR display)
  - Constantes y estructura del paquete

Proyecto 03 — Estacion terrena de satelites
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))


class TestGUIArguments(unittest.TestCase):
    """Tests para el parseo de argumentos de la GUI."""

    def test_default_args(self):
        """Argumentos por defecto."""
        from gui import parse_args

        # Simular argumentos por defecto
        sys.argv = ["gui.py"]
        args = parse_args()

        self.assertTrue(args.demo)  # --demo por defecto en pruebas
        self.assertEqual(args.host, "localhost")
        self.assertEqual(args.port, 4533)
        self.assertEqual(args.timeout, 5.0)
        self.assertAlmostEqual(args.observer_lat, 40.4168, places=4)
        self.assertAlmostEqual(args.observer_lon, -3.7038, places=4)
        self.assertAlmostEqual(args.observer_elev, 650.0, places=1)
        self.assertEqual(args.sdr_freq, 137100000.0)

    def test_custom_args(self):
        """Argumentos personalizados."""
        from gui import parse_args

        sys.argv = [
            "gui.py",
            "--host", "192.168.1.1",
            "--port", "9999",
            "--observer-lat", "41.0",
            "--observer-lon", "-4.0",
            "--observer-elev", "1000",
            "--sdr-freq", "137000000",
        ]
        args = parse_args()

        self.assertEqual(args.host, "192.168.1.1")
        self.assertEqual(args.port, 9999)
        self.assertAlmostEqual(args.observer_lat, 41.0)
        self.assertAlmostEqual(args.observer_lon, -4.0)
        self.assertAlmostEqual(args.observer_elev, 1000.0)
        self.assertEqual(args.sdr_freq, 137000000.0)


class TestGUIConstants(unittest.TestCase):
    """Tests para las constantes de la GUI."""

    def test_app_title(self):
        """Titulo de la aplicacion."""
        from gui import APP_TITLE
        self.assertIn("Satellite Ground Station", APP_TITLE)
        self.assertIn("Proyecto 03", APP_TITLE)

    def test_app_version(self):
        """Version de la aplicacion."""
        from gui import APP_VERSION
        self.assertEqual(APP_VERSION, "0.1.0")

    def test_default_observer(self):
        """Posicion del observador por defecto (Madrid)."""
        from gui import (
            DEFAULT_OBSERVER_LAT,
            DEFAULT_OBSERVER_LON,
            DEFAULT_OBSERVER_ELEV,
        )
        self.assertAlmostEqual(DEFAULT_OBSERVER_LAT, 40.4168, places=4)
        self.assertAlmostEqual(DEFAULT_OBSERVER_LON, -3.7038, places=4)
        self.assertAlmostEqual(DEFAULT_OBSERVER_ELEV, 650.0, places=1)

    def test_default_sdr_freq(self):
        """Frecuencia SDR por defecto (~137.1 MHz, NOAA APT)."""
        from gui import DEFAULT_SDR_FREQ_HZ
        self.assertAlmostEqual(DEFAULT_SDR_FREQ_HZ, 137_100_000, delta=1_000_000)

    def test_track_interval(self):
        """Intervalo de seguimiento."""
        from gui import DEFAULT_TRACK_INTERVAL
        self.assertEqual(DEFAULT_TRACK_INTERVAL, 2.0)


class TestPackageStructure(unittest.TestCase):
    """Tests para la estructura del paquete gui."""

    def test_package_exists(self):
        """El paquete gui se puede importar."""
        from gui import tle_manager, rotctld_client, skyfield_tracker
        self.assertIsNotNone(tle_manager)
        self.assertIsNotNone(rotctld_client)
        self.assertIsNotNone(skyfield_tracker)

    def test_tle_manager_exports(self):
        """tle_manager exporta los simbolos esperados."""
        from gui import tle_manager

        self.assertTrue(hasattr(tle_manager, "TLE"))
        self.assertTrue(hasattr(tle_manager, "TLELibrary"))
        self.assertTrue(hasattr(tle_manager, "get_demo_satellites"))
        self.assertTrue(hasattr(tle_manager, "load_tle_file"))

    def test_rotctld_client_exports(self):
        """rotctld_client exporta los simbolos esperados."""
        from gui import rotctld_client

        self.assertTrue(hasattr(rotctld_client, "RotctldClient"))
        self.assertTrue(hasattr(rotctld_client, "MockRotor"))
        self.assertTrue(hasattr(rotctld_client, "RotorState"))

    def test_skyfield_tracker_exports(self):
        """skyfield_tracker exporta los simbolos esperados."""
        from gui import skyfield_tracker

        self.assertTrue(hasattr(skyfield_tracker, "SkyfieldTracker"))
        self.assertTrue(hasattr(skyfield_tracker, "Observer"))
        self.assertTrue(hasattr(skyfield_tracker, "SatellitePosition"))
        self.assertTrue(hasattr(skyfield_tracker, "PassEvent"))

    def test_package_all_exports(self):
        """__all__ del paquete contiene todos los simbolos publicos."""
        from gui import __all__

        expected = [
            "TLE",
            "TLELibrary",
            "get_demo_satellites",
            "load_tle_file",
            "RotctldClient",
            "MockRotor",
            "RotorState",
            "SkyfieldTracker",
            "Observer",
            "SatellitePosition",
            "PassEvent",
        ]
        for name in expected:
            self.assertIn(name, __all__, f"Falta en __all__: {name}")


class TestMockRotorIntegration(unittest.TestCase):
    """Tests del MockRotor en el contexto del paquete gui."""

    def test_mock_rotor_basic(self):
        """MockRotor funciona correctamente."""
        from gui.rotctld_client import MockRotor

        rotor = MockRotor()
        rotor.set_pos(180.0, 45.0)
        state = rotor.get_state()

        self.assertTrue(state.connected)
        self.assertTrue(state.homed)
        self.assertAlmostEqual(state.az, 180.0)
        self.assertAlmostEqual(state.el, 45.0)
        self.assertIsNone(state.error)

    def test_mock_rotor_demo_mode(self):
        """MockRotor simula correctamente el modo demo."""
        from gui.rotctld_client import MockRotor

        rotor = MockRotor()
        # Simular un pase: az de 0 a 360, el de 0 a 90
        for az in range(0, 361, 90):
            for el in [0, 30, 60, 90]:
                rotor.set_pos(float(az), float(el))
                state = rotor.get_state()
                self.assertAlmostEqual(state.az, float(az))
                self.assertAlmostEqual(state.el, float(el))


if __name__ == "__main__":
    unittest.main()
