#!/usr/bin/env python3
"""
test_frequency_table.py — Tests headless para sdr/frequency_table.py.

Sin dependencias externas (el módulo es datos puros por diseño).
Proyecto 03 — Estación terrena de satélites (Fase G)
"""

import os
import sys
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from sdr.frequency_table import (  # noqa: E402
    FREQ_STATUS_VALUES,
    SERVICE_VALUES,
    STATUS_VALUES,
    SatelliteProfile,
    get_profile,
    list_profiles,
    profile_to_dict,
    validate_freq,
)


class TestVocabularies(unittest.TestCase):
    """Los vocabularios controlados son coherentes con los perfiles."""

    def test_service_values(self):
        self.assertEqual(set(SERVICE_VALUES), {"APT", "LRPT"})

    def test_status_values_cover_profiles(self):
        for p in list_profiles():
            self.assertIn(p.status, STATUS_VALUES)

    def test_freq_status_values_cover_profiles(self):
        for p in list_profiles():
            self.assertIn(p.freq_status, FREQ_STATUS_VALUES)


class TestListProfiles(unittest.TestCase):
    """Filtrado de la tabla de perfiles."""

    def test_list_all(self):
        profiles = list_profiles()
        self.assertGreaterEqual(len(profiles), 7)
        for p in profiles:
            self.assertIsInstance(p, SatelliteProfile)

    def test_filter_by_service_apt(self):
        apt = list_profiles(service="APT")
        self.assertTrue(apt)
        for p in apt:
            self.assertEqual(p.service, "APT")
            self.assertEqual(p.symbol_rate_baud, 4160)

    def test_filter_by_service_lrpt(self):
        lrpt = list_profiles(service="LRPT")
        self.assertTrue(lrpt)
        for p in lrpt:
            self.assertEqual(p.service, "LRPT")
            self.assertEqual(p.symbol_rate_baud, 80_000)

    def test_filter_active_only(self):
        active = list_profiles(active_only=True)
        self.assertTrue(active)
        for p in active:
            self.assertEqual(p.status, "active")
        # A 2026-12-26 los únicos activos verificados son Meteor-M2 3/4
        names = {p.name for p in active}
        self.assertEqual(names, {"METEOR-M2 3", "METEOR-M2 4"})

    def test_filter_combo(self):
        both = list_profiles(service="LRPT", active_only=True)
        for p in both:
            self.assertEqual(p.service, "LRPT")
            self.assertEqual(p.status, "active")


class TestGetProfile(unittest.TestCase):
    """Lookup por nombre y NORAD."""

    def test_by_name_case_insensitive(self):
        p = get_profile(name="meteor-m2 3")
        self.assertEqual(p.norad_id, 57166)
        p2 = get_profile(name="METEOR-M2 3")
        self.assertEqual(p, p2)

    def test_by_norad_id(self):
        p = get_profile(norad_id=59051)
        self.assertEqual(p.name, "METEOR-M2 4")

    def test_name_and_norad_consistent(self):
        """name y norad_id apuntando al mismo perfil no es ambiguo."""
        p = get_profile(name="NOAA-19", norad_id=33591)
        self.assertEqual(p.name, "NOAA-19")

    def test_ambiguous_criteria(self):
        """name de un perfil + norad_id de otro -> ambiguo."""
        with self.assertRaises(ValueError):
            get_profile(name="NOAA-15", norad_id=57166)

    def test_not_found(self):
        with self.assertRaises(ValueError):
            get_profile(name="SATELITE-INEXISTENTE")

    def test_no_criteria(self):
        with self.assertRaises(ValueError):
            get_profile()


class TestValidateFreq(unittest.TestCase):
    """Validación de frecuencia (idéntica a gui.controller.validate_freq)."""

    def test_valid(self):
        self.assertEqual(validate_freq(137_100_000), 137_100_000.0)
        self.assertEqual(validate_freq("137100000"), 137_100_000.0)

    def test_zero_rejected(self):
        with self.assertRaises(ValueError):
            validate_freq(0)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            validate_freq(-1.0)

    def test_infinity_rejected(self):
        with self.assertRaises(ValueError):
            validate_freq(float("inf"))

    def test_nan_rejected(self):
        with self.assertRaises(ValueError):
            validate_freq(float("nan"))


class TestProfileSerialization(unittest.TestCase):
    """Exportación JSON-safe."""

    def test_profile_to_dict(self):
        p = get_profile(name="METEOR-M2 3")
        d = profile_to_dict(p)
        self.assertEqual(d["name"], "METEOR-M2 3")
        self.assertEqual(d["norad_id"], 57166)
        self.assertEqual(d["service"], "LRPT")
        self.assertEqual(d["freq_status"], "community-unverified")
        self.assertEqual(d["status"], "active")
        # JSON-safe: tipos primitivos
        import json

        json.dumps(d)

    def test_all_frequencies_flagged_unverified(self):
        """Trazabilidad: toda frecuencia es conocimiento comunitario."""
        for p in list_profiles():
            self.assertEqual(p.freq_status, "community-unverified")


if __name__ == "__main__":
    unittest.main()