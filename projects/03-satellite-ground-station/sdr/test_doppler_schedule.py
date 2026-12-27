#!/usr/bin/env python3
"""
test_doppler_schedule.py — Tests headless para sdr/doppler_schedule.py.

Sigue el patrón de gui/test_skyfield_tracker.py: sys.path + guarda
SKYFIELD_AVAILABLE. Los tests de cálculo orbital se omiten si skyfield
no está instalado; el resto (carga TLE, writers, CLI) siempre corre.

Proyecto 03 — Estación terrena de satélites (Fase G)
"""

import csv
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from sdr import doppler_schedule as ds  # noqa: E402

try:
    from skyfield.api import load  # noqa: F401

    SKYFIELD_AVAILABLE = True
except ImportError:
    SKYFIELD_AVAILABLE = False


def _make_tle():
    """Devuelve lineas TLE de la ISS (formato valido), como los tests gui."""
    return (
        "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
        "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
    )


def _write_tmp_tle(content: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".tle", prefix="fase_g_test_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(content)
    return path


class TestLoadTlesFromFile(unittest.TestCase):
    """Carga de archivos TLE (2 o 6 líneas, con/sin nombres)."""

    def test_single_tle_two_lines(self):
        l1, l2 = _make_tle()
        path = _write_tmp_tle(l1 + "\n" + l2 + "\n")
        try:
            tles = ds.load_tles_from_file(path)
            self.assertEqual(len(tles), 1)
            name, line1, line2 = tles[0]
            self.assertEqual(line1, l1)
            self.assertEqual(line2, l2)
            # Sin línea de nombre previa -> fallback determinista por NORAD
            self.assertIn("25544", name)
        finally:
            os.unlink(path)

    def test_six_lines_with_names(self):
        l1a, l2a = _make_tle()
        l1b, l2b = _make_tle()
        # Segundo bloque con NORAD distinto (checksum no verificado aquí)
        l1b = "1 57166U 23091A   26359.77313881 -.00000023  00000+0  88923-5 0  9993"
        l2b = "2 57166  98.5838  50.5680 0003519 349.4934  10.6171 14.24059004181786"
        content = (
            "ISS (ZARYA)\n" + l1a + "\n" + l2a + "\n"
            "METEOR-M2 3\n" + l1b + "\n" + l2b + "\n"
        )
        path = _write_tmp_tle(content)
        try:
            tles = ds.load_tles_from_file(path)
            self.assertEqual(len(tles), 2)
            self.assertEqual(tles[0][0], "ISS (ZARYA)")
            self.assertEqual(tles[1][0], "METEOR-M2 3")
        finally:
            os.unlink(path)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            ds.load_tles_from_file("/nonexistent/fase_g.tle")

    def test_file_without_tles(self):
        path = _write_tmp_tle("# comentario\nlínea suelta\n")
        try:
            with self.assertRaises(ValueError):
                ds.load_tles_from_file(path)
        finally:
            os.unlink(path)


class TestWriters(unittest.TestCase):
    """Writers CSV/JSON con un schedule sintético."""

    def _fake_schedule(self):
        return [{
            "satellite": "FAKE-SAT",
            "norad_id": 12345,
            "service_hint": "LRPT",
            "aos_utc": "2026-12-26T10:00:00+00:00",
            "los_utc": "2026-12-26T10:10:00+00:00",
            "max_el_time_utc": "2026-12-26T10:05:00+00:00",
            "max_elevation_deg": 45.0,
            "duration_min": 10.0,
            "aos_az_deg": 0.0,
            "aos_el_deg": 0.0,
            "los_az_deg": 180.0,
            "los_el_deg": 0.0,
            "freq_nominal_hz": 137_100_000.0,
            "doppler_samples": [
                {"t_utc": "2026-12-26T10:00:00+00:00", "shift_hz": 1000.0,
                 "freq_hz": 137_101_000.0},
                {"t_utc": "2026-12-26T10:05:00+00:00", "shift_hz": 0.0,
                 "freq_hz": 137_100_000.0},
                {"t_utc": "2026-12-26T10:10:00+00:00", "shift_hz": -1000.0,
                 "freq_hz": 137_099_000.0},
            ],
        }]

    def test_write_csv_roundtrip(self):
        sched = self._fake_schedule()
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
            path = tf.name
        try:
            ds.write_csv(sched, path)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 3)  # una fila por muestra
            self.assertEqual(rows[0]["satellite"], "FAKE-SAT")
            self.assertEqual(rows[0]["n_samples"], "3")
            self.assertEqual(float(rows[1]["shift_hz"]), 0.0)
            self.assertEqual(float(rows[2]["freq_hz"]), 137_099_000.0)
        finally:
            os.unlink(path)

    def test_write_json_roundtrip(self):
        sched = self._fake_schedule()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            path = tf.name
        try:
            ds.write_json(sched, path)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data["n_passes"], 1)
            self.assertEqual(len(data["passes"][0]["doppler_samples"]), 3)
        finally:
            os.unlink(path)

    def test_write_csv_empty_schedule(self):
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
            path = tf.name
        try:
            ds.write_csv([], path)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows, [])  # solo cabecera
        finally:
            os.unlink(path)


@unittest.skipUnless(SKYFIELD_AVAILABLE, "skyfield no instalado")
class TestBuildScheduleOrbital(unittest.TestCase):
    """Generación real de pases Doppler (requiere skyfield)."""

    def setUp(self):
        from gui.skyfield_tracker import Observer

        l1, l2 = _make_tle()
        self.observer = Observer(lat_deg=40.4168, lon_deg=-3.7038, elevation_m=650.0)
        self.entries = ds.build_schedule_for_tle(
            name="ISS (ZARYA)",
            line1=l1,
            line2=l2,
            observer=self.observer,
            freq_hz=137_100_000.0,
            start=datetime.now(timezone.utc),
            hours=48.0,
            min_elev_deg=10.0,
            samples=10,
        )

    def test_returns_list(self):
        self.assertIsInstance(self.entries, list)

    def test_entry_structure(self):
        """Si hay pases, cada entrada tiene la estructura completa."""
        for e in self.entries:
            for key in ("satellite", "norad_id", "service_hint", "aos_utc",
                        "los_utc", "max_el_time_utc", "max_elevation_deg",
                        "duration_min", "freq_nominal_hz", "doppler_samples"):
                self.assertIn(key, e)
            self.assertEqual(len(e["doppler_samples"]), 10)
            for s in e["doppler_samples"]:
                self.assertEqual(
                    s["freq_hz"], round(137_100_000.0 + s["shift_hz"], 3)
                )
                self.assertLess(abs(s["shift_hz"]), 100_000)

    def test_json_safe(self):
        json.dumps(self.entries)


class TestMainCli(unittest.TestCase):
    """CLI end-to-end con códigos de salida."""

    def _run(self, argv):
        return ds.main(argv)

    def test_missing_source(self):
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
            out = tf.name
        try:
            rc = self._run(["--out", out])
            self.assertEqual(rc, 2)
        finally:
            if os.path.exists(out):
                os.unlink(out)

    def test_missing_tle_file(self):
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
            out = tf.name
        try:
            rc = self._run(["--tle", "/nonexistent/x.tle", "--out", out])
            self.assertEqual(rc, 2)
        finally:
            if os.path.exists(out):
                os.unlink(out)

    def test_invalid_freq(self):
        l1, l2 = _make_tle()
        tle_path = _write_tmp_tle(l1 + "\n" + l2 + "\n")
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
            out = tf.name
        try:
            rc = self._run(["--tle", tle_path, "--freq", "0", "--out", out])
            self.assertEqual(rc, 2)
        finally:
            os.unlink(tle_path)
            if os.path.exists(out):
                os.unlink(out)

    def test_sat_name_without_tle_explains(self):
        """--sat-name sin --tle debe salir con 2 y explicar la fuente TLE."""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
            out = tf.name
        try:
            rc = self._run(["--sat-name", "METEOR-M2 3", "--out", out])
            self.assertEqual(rc, 2)
        finally:
            if os.path.exists(out):
                os.unlink(out)

    @unittest.skipUnless(SKYFIELD_AVAILABLE, "skyfield no instalado")
    def test_csv_end_to_end(self):
        l1, l2 = _make_tle()
        tle_path = _write_tmp_tle("ISS (ZARYA)\n" + l1 + "\n" + l2 + "\n")
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
            out = tf.name
        try:
            rc = self._run([
                "--tle", tle_path, "--out", out, "--samples", "5",
                "--hours", "24", "--min-elev", "10",
                "--freq", "137100000",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.isfile(out))
            with open(out, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            # O puede haber 0 pases (TLE desactualizado): solo se exige
            # que la estructura sea válida y coherente si hay filas.
            for row in rows:
                self.assertEqual(row["satellite"], "ISS (ZARYA)")
                self.assertEqual(int(row["n_samples"]), 5)
        finally:
            os.unlink(tle_path)
            if os.path.exists(out):
                os.unlink(out)

    @unittest.skipUnless(SKYFIELD_AVAILABLE, "skyfield no instalado")
    def test_json_end_to_end(self):
        l1, l2 = _make_tle()
        tle_path = _write_tmp_tle(l1 + "\n" + l2 + "\n")
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
            out = tf.name
        try:
            rc = self._run(["--tle", tle_path, "--out", out, "--format", "json"])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as f:
                data = json.load(f)
            self.assertIn("n_passes", data)
            self.assertEqual(data["n_passes"], len(data["passes"]))
        finally:
            os.unlink(tle_path)
            if os.path.exists(out):
                os.unlink(out)


if __name__ == "__main__":
    unittest.main()