#!/usr/bin/env python3
"""
test_rotctld_client.py
Tests para rotctld_client.py — MockRotor, RotorState y logica de cliente.

Proyecto 03 — Estacion terrena de satelites
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))
from rotctld_client import (
    RotctldClient,
    MockRotor,
    RotorState,
)


class TestRotorState(unittest.TestCase):
    """Tests para el dataclass RotorState."""

    def test_default_values(self):
        """Valores por defecto."""
        state = RotorState()
        self.assertEqual(state.az, 0.0)
        self.assertEqual(state.el, 0.0)
        self.assertFalse(state.homed)
        self.assertFalse(state.connected)
        self.assertIsNone(state.error)

    def test_custom_values(self):
        """Valores personalizados."""
        state = RotorState(az=180.0, el=45.0, homed=True, connected=True)
        self.assertEqual(state.az, 180.0)
        self.assertEqual(state.el, 45.0)
        self.assertTrue(state.homed)
        self.assertTrue(state.connected)


class TestMockRotor(unittest.TestCase):
    """Tests para el simulador MockRotor."""

    def test_initial_state(self):
        """Estado inicial."""
        rotor = MockRotor()
        az, el = rotor.get_pos()
        self.assertEqual(az, 0.0)
        self.assertEqual(el, 0.0)
        self.assertTrue(rotor.homed)

    def test_set_pos(self):
        """Establecer posicion."""
        rotor = MockRotor()
        ok = rotor.set_pos(180.0, 45.0)
        self.assertTrue(ok)
        az, el = rotor.get_pos()
        self.assertAlmostEqual(az, 180.0)
        self.assertAlmostEqual(el, 45.0)

    def test_set_pos_invalid(self):
        """set_pos acepta valores fuera de rango (el rotor no valida)."""
        rotor = MockRotor()
        ok = rotor.set_pos(-100.0, 100.0)
        self.assertTrue(ok)  # el mock no valida rangos
        az, el = rotor.get_pos()
        self.assertAlmostEqual(az, -100.0)
        self.assertAlmostEqual(el, 100.0)

    def test_get_state(self):
        """get_state devuelve RotorState correcto."""
        rotor = MockRotor()
        rotor.set_pos(123.45, 67.89)
        state = rotor.get_state()
        self.assertIsInstance(state, RotorState)
        self.assertAlmostEqual(state.az, 123.45)
        self.assertAlmostEqual(state.el, 67.89)
        self.assertTrue(state.homed)
        self.assertTrue(state.connected)

    def test_speed_parameter(self):
        """El parametro de velocidad se almacena."""
        rotor = MockRotor(speed_deg_per_s=2.5)
        self.assertEqual(rotor.speed, 2.5)


class TestRotctldClientIntegration(unittest.TestCase):
    """Tests de integracion del cliente (sin servidor real).

    Verifica la logica del protocolo sin necesidad de un servidor.
    """

    def test_initial_state(self):
        """Estado inicial del cliente."""
        client = RotctldClient("localhost", 4533)
        self.assertFalse(client.state.connected)
        self.assertIsNone(client.state.error)

    def test_repr(self):
        """Representacion string."""
        client = RotctldClient("localhost", 4533)
        repr_str = repr(client)
        self.assertIn("localhost", repr_str)
        self.assertIn("4533", repr_str)
        self.assertIn("disconnected", repr_str)


class TestMockRotorEdgeCases(unittest.TestCase):
    """Casos borde del MockRotor."""

    def test_zero_position(self):
        """Posicion (0, 0)."""
        rotor = MockRotor()
        rotor.set_pos(0.0, 0.0)
        az, el = rotor.get_pos()
        self.assertEqual(az, 0.0)
        self.assertEqual(el, 0.0)

    def test_max_position(self):
        """Posicion maxima (360, 90)."""
        rotor = MockRotor()
        rotor.set_pos(360.0, 90.0)
        az, el = rotor.get_pos()
        self.assertAlmostEqual(az, 360.0)
        self.assertAlmostEqual(el, 90.0)

    def test_negative_position(self):
        """Posicion negativa (aceptada por el mock)."""
        rotor = MockRotor()
        rotor.set_pos(-1.0, -1.0)
        az, el = rotor.get_pos()
        self.assertAlmostEqual(az, -1.0)
        self.assertAlmostEqual(el, -1.0)

    def test_very_large_position(self):
        """Posicion muy grande."""
        rotor = MockRotor()
        rotor.set_pos(1e6, 1e6)
        az, el = rotor.get_pos()
        self.assertAlmostEqual(az, 1e6)
        self.assertAlmostEqual(el, 1e6)

    def test_float_precision(self):
        """Precision de punto flotante."""
        rotor = MockRotor()
        rotor.set_pos(123.456789, 45.678901)
        az, el = rotor.get_pos()
        self.assertAlmostEqual(az, 123.456789, places=6)
        self.assertAlmostEqual(el, 45.678901, places=6)


if __name__ == "__main__":
    unittest.main()
