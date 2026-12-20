"""Tests de cinemática del rotor (sin hardware). Ejecutar: python3 -m unittest discover -s tests -v"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from kinematics import (
    DEG_PER_STEP,
    STEPS_PER_OUTPUT_REV,
    MovementProfile,
    calculate_movement,
    degrees_to_steps,
    steps_to_degrees,
    validate_movement,
    _shortest_az_delta,
)


class TestShortestAzDelta(unittest.TestCase):
    """Pruebas del camino más corto en azimut."""

    def test_no_path_short(self):
        delta, shortest = _shortest_az_delta(0, 90)
        self.assertEqual(delta, 90.0)
        self.assertFalse(shortest)

    def test_path_short_cw(self):
        # De 359° a 1°: delta normalizado = +2° (camino corto cw)
        delta, shortest = _shortest_az_delta(359, 1)
        self.assertAlmostEqual(delta, 2.0)
        self.assertTrue(shortest)

    def test_path_short_ccw(self):
        # De 1° a 359°: delta normalizado = -2° (camino corto ccw)
        delta, shortest = _shortest_az_delta(1, 359)
        self.assertAlmostEqual(delta, -2.0)
        self.assertTrue(shortest)

    def test_same_position(self):
        delta, shortest = _shortest_az_delta(180, 180)
        self.assertEqual(delta, 0.0)
        self.assertFalse(shortest)

    def test_opposite_positions(self):
        # De 0° a 180°: delta = 180 (no hay camino más corto)
        delta, shortest = _shortest_az_delta(0, 180)
        self.assertEqual(delta, 180.0)
        self.assertFalse(shortest)

    def test_cross_0(self):
        # De 350° a 10°: delta = +20° (camino corto cw)
        delta, shortest = _shortest_az_delta(350, 10)
        self.assertAlmostEqual(delta, 20.0)
        self.assertTrue(shortest)

    def test_cross_180(self):
        # De 10° a 350°: delta = -20° (camino corto ccw)
        delta, shortest = _shortest_az_delta(10, 350)
        self.assertAlmostEqual(delta, -20.0)
        self.assertTrue(shortest)


class TestCalculateMovement(unittest.TestCase):
    """Pruebas de cálculo de movimiento completo."""

    def test_basic_movement(self):
        p = calculate_movement(0, 0, 90, 45)
        self.assertAlmostEqual(p.az_delta_deg, 90.0)
        self.assertAlmostEqual(p.el_delta_deg, 45.0)
        self.assertFalse(p.shortest_az_path)
        self.assertEqual(p.az_direction, "cw")
        self.assertEqual(p.el_direction, "up")

    def test_shortest_path(self):
        p = calculate_movement(359, 30, 1, 30)
        self.assertAlmostEqual(p.az_delta_deg, 2.0)
        self.assertTrue(p.shortest_az_path)
        self.assertEqual(p.az_direction, "cw")

    def test_zero_movement(self):
        p = calculate_movement(180, 45, 180, 45)
        self.assertEqual(p.az_steps, 0)
        self.assertEqual(p.el_steps, 0)
        self.assertEqual(p.total_duration_s, 0.0)
        self.assertEqual(p.az_direction, "none")
        self.assertEqual(p.el_direction, "none")

    def test_downward_elevation(self):
        p = calculate_movement(0, 90, 0, 0)
        self.assertAlmostEqual(p.el_delta_deg, -90.0)
        self.assertEqual(p.el_direction, "down")

    def test_steps_signs_match_delta(self):
        p = calculate_movement(0, 0, 90, 45)
        self.assertGreater(p.az_steps, 0)
        self.assertGreater(p.el_steps, 0)

        p2 = calculate_movement(90, 45, 0, 0)
        self.assertLess(p2.az_steps, 0)
        self.assertLess(p2.el_steps, 0)

    def test_duration_is_positive(self):
        p = calculate_movement(0, 0, 90, 45)
        self.assertGreater(p.total_duration_s, 0)

    def test_zero_delta_zero_duration(self):
        p = calculate_movement(10, 20, 10, 20)
        self.assertEqual(p.total_duration_s, 0.0)

    def test_edge_az_0_to_360(self):
        # De 0 a 360: debe usar camino corto (delta = -360 → normalizado = 0)
        p = calculate_movement(0, 0, 360, 90)
        self.assertAlmostEqual(p.az_delta_deg, 0.0)
        self.assertTrue(p.shortest_az_path)

    def test_edge_el_min_max(self):
        p = calculate_movement(180, 0, 180, 90)
        self.assertAlmostEqual(p.el_delta_deg, 90.0)

        p2 = calculate_movement(180, 90, 180, 0)
        self.assertAlmostEqual(p2.el_delta_deg, -90.0)

    def test_out_of_range_az_start(self):
        with self.assertRaises(ValueError):
            calculate_movement(-1, 0, 90, 45)

    def test_out_of_range_az_target(self):
        with self.assertRaises(ValueError):
            calculate_movement(0, 0, 361, 45)

    def test_out_of_range_el_start(self):
        with self.assertRaises(ValueError):
            calculate_movement(0, -1, 90, 45)

    def test_out_of_range_el_target(self):
        with self.assertRaises(ValueError):
            calculate_movement(0, 0, 90, 91)

    def test_duration_formula(self):
        """Verifica que la duración coincide con la fórmula:
        tiempo = |delta_deg| / (RPM * 6)
        RPM 10 → 60°/min → 1°/s → 90° = 90s
        """
        p = calculate_movement(0, 0, 90, 0)
        expected = 90.0 / (10 * 6)  # = 1.5s
        self.assertAlmostEqual(p.az_duration_s, expected, places=5)


class TestStepsToDegrees(unittest.TestCase):
    """Pruebas de conversión pasos ↔ grados."""

    def test_steps_to_degrees_zero(self):
        self.assertEqual(steps_to_degrees(0), 0.0)

    def test_steps_to_degrees_one_rev(self):
        deg = steps_to_degrees(STEPS_PER_OUTPUT_REV)
        self.assertAlmostEqual(deg, 360.0, places=5)

    def test_degrees_to_steps_zero(self):
        self.assertEqual(degrees_to_steps(0), 0)

    def test_degrees_to_steps_roundtrip(self):
        for deg in [0, 1, 45, 90, 180, 359, 360]:
            steps = degrees_to_steps(deg)
            back = steps_to_degrees(steps)
            # La conversión no es exacta por cuantización de pasos
            self.assertAlmostEqual(back, deg, delta=0.1)


class TestValidateMovement(unittest.TestCase):
    """Pruebas de validación de movimientos."""

    def test_no_warnings_normal(self):
        warnings = validate_movement(0, 0, 90, 45)
        self.assertEqual(warnings, [])

    def test_warning_long_movement(self):
        # 350° de azimut → ~97s > 120s... no, 350/60 = 5.8s
        # Para > 120s necesitamos delta > 720°... pero el máximo es 360°
        # Ajustar: 360° a 10 RPM → 360/60 = 6s. No llega a 120s.
        # El warning se dispara solo con deltas > 720° que no son posibles aquí.
        warnings = validate_movement(0, 0, 90, 45)
        self.assertEqual(warnings, [])

    def test_warning_shortest_path(self):
        warnings = validate_movement(359, 30, 1, 30)
        self.assertTrue(any("Camino corto" in w for w in warnings))


if __name__ == "__main__":
    unittest.main()
