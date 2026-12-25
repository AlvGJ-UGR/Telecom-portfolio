#!/usr/bin/env python3
"""
test_settings.py — pruebas headless de configuración persistente y logging
a fichero (Proyecto 03 — Fase F).

Cubre gui/settings.py:
  - esquema tipado y validación (validate_values)
  - almacén persistente (Settings): roundtrip, corruptos, guardado atómico
  - prioridad CLI > fichero > defaults (resolve)
  - rutas XDG (default_config_path / default_log_path)
  - logging rotativo a fichero (install_file_logging) y su puente con
    Controller._log mediante log_sink

Ejecutar:
  python3 -m pytest gui/test_settings.py -q
"""

import logging
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from settings import (
    APP_NAME,
    DEFAULTS,
    LOGGER_NAME,
    Settings,
    SettingsError,
    default_config_path,
    default_log_path,
    install_file_logging,
    resolve,
    validate_values,
)
from controller import (
    Controller,
    DEFAULT_OBSERVER_LAT,
    DEFAULT_OBSERVER_LON,
    DEFAULT_OBSERVER_ELEV,
    DEFAULT_SDR_FREQ_HZ,
    DEFAULT_TRACK_INTERVAL,
)


class TestDefaultsSchema(unittest.TestCase):
    def test_defaults_match_controller_constants(self):
        """Los defaults numéricos reutilizan las constantes del controlador."""
        self.assertAlmostEqual(DEFAULTS["observer_lat"], DEFAULT_OBSERVER_LAT)
        self.assertAlmostEqual(DEFAULTS["observer_lon"], DEFAULT_OBSERVER_LON)
        self.assertAlmostEqual(DEFAULTS["observer_elev"], DEFAULT_OBSERVER_ELEV)
        self.assertAlmostEqual(DEFAULTS["sdr_freq"], DEFAULT_SDR_FREQ_HZ)
        self.assertAlmostEqual(DEFAULTS["track_interval"], DEFAULT_TRACK_INTERVAL)

    def test_defaults_have_historical_cli_values(self):
        self.assertTrue(DEFAULTS["demo"])
        self.assertEqual(DEFAULTS["rotor_host"], "localhost")
        self.assertEqual(DEFAULTS["rotor_port"], 4533)
        self.assertAlmostEqual(DEFAULTS["rotor_timeout"], 5.0)
        self.assertFalse(DEFAULTS["no_browser"])

    def test_validate_empty_returns_full_defaults(self):
        out = validate_values({})
        self.assertEqual(out, DEFAULTS)


class TestValidateValues(unittest.TestCase):
    def test_collects_all_errors_before_raising(self):
        raw = {
            "observer_lat": 999.0,     # fuera de [-90, 90]
            "rotor_port": 0,            # fuera de [1, 65535]
            "track_interval": -1.0,     # debe ser > 0
            "rotor_host": "   ",        # cadena vacía
            "demo": "no",               # debe ser booleano
        }
        with self.assertRaises(SettingsError) as ctx:
            validate_values(raw)
        msg = str(ctx.exception)
        for key in raw:
            self.assertIn(key, msg)

    def test_numeric_strings_are_coerced(self):
        out = validate_values({
            "rotor_port": "4533",
            "observer_lat": "40.5",
            "track_interval": "1.5",
            "rotor_host": "  rotord.lan  ",
        })
        self.assertEqual(out["rotor_port"], 4533)
        self.assertIsInstance(out["rotor_port"], int)
        self.assertAlmostEqual(out["observer_lat"], 40.5)
        self.assertAlmostEqual(out["track_interval"], 1.5)
        self.assertEqual(out["rotor_host"], "rotord.lan")

    def test_bool_rejected_in_numeric_fields(self):
        for key in ("rotor_port", "web_port", "track_interval", "observer_lat"):
            with self.assertRaises(SettingsError):
                validate_values({key: True})

    def test_negative_elevation_allowed(self):
        """Una elevación negativa es físicamente válida (Mar Muerto, ~-430 m)."""
        out = validate_values({"observer_elev": -430.0})
        self.assertAlmostEqual(out["observer_elev"], -430.0)

    def test_sdr_freq_must_be_positive_finite(self):
        for bad in (0, -1.0, float("nan"), float("inf")):
            with self.assertRaises(SettingsError):
                validate_values({"sdr_freq": bad})

    def test_lat_lon_ranges(self):
        with self.assertRaises(SettingsError):
            validate_values({"observer_lat": 91.0})
        with self.assertRaises(SettingsError):
            validate_values({"observer_lon": -181.0})

    def test_rejects_non_dict(self):
        with self.assertRaises(SettingsError):
            validate_values([1, 2, 3])


class TestSettingsStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        # ruta anidada: el padre no existe todavía
        self.path = os.path.join(self.tmp.name, "nested", "settings.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_yields_defaults_without_creating(self):
        s = Settings(path=self.path)
        self.assertEqual(s.values, DEFAULTS)
        self.assertFalse(os.path.exists(self.path))

    def test_save_load_roundtrip(self):
        s = Settings(path=self.path)
        new = dict(s.values)
        new.update({"rotor_port": 5555, "observer_lat": 41.0, "demo": False})
        written = s.save(new)
        self.assertEqual(written, self.path)
        self.assertTrue(os.path.exists(self.path))
        # el guardado es atómico: no debe quedar fichero temporal
        self.assertFalse(os.path.exists(self.path + ".tmp"))

        s2 = Settings(path=self.path)
        self.assertEqual(s2["rotor_port"], 5555)
        self.assertAlmostEqual(s2.values["observer_lat"], 41.0)
        self.assertFalse(s2.values["demo"])
        # los campos no especificados conservan los defaults
        self.assertEqual(s2["rotor_host"], DEFAULTS["rotor_host"])

    def test_save_creates_parent_dirs(self):
        s = Settings(path=self.path)
        s.save(None)
        self.assertTrue(os.path.isfile(self.path))

    def test_corrupt_file_raises_settings_error(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("{ esto no es json")
        with self.assertRaises(SettingsError):
            Settings(path=self.path)

    def test_json_array_file_raises(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("[1, 2, 3]")
        with self.assertRaises(SettingsError):
            Settings(path=self.path)

    def test_invalid_values_in_file_raise(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write('{"observer_lat": 999}')
        with self.assertRaises(SettingsError):
            Settings(path=self.path)

    def test_unknown_keys_ignored_forward_compat(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write('{"clave_futura": "valor", "rotor_port": 4533}')
        s = Settings(path=self.path)
        self.assertNotIn("clave_futura", s.values)
        self.assertEqual(s["rotor_port"], 4533)

    def test_values_property_returns_copy(self):
        s = Settings(path=self.path)
        values = s.values
        values["rotor_port"] = 1
        self.assertEqual(s["rotor_port"], DEFAULTS["rotor_port"])


class TestResolve(unittest.TestCase):
    def test_defaults_only(self):
        self.assertEqual(resolve({}, {}), DEFAULTS)

    def test_cli_beats_stored_beats_defaults(self):
        stored = {"rotor_port": 4534}
        self.assertEqual(resolve({"rotor_port": None}, stored)["rotor_port"], 4534)
        self.assertEqual(resolve({"rotor_port": 5555}, stored)["rotor_port"], 5555)
        self.assertEqual(resolve({}, {})["rotor_port"], DEFAULTS["rotor_port"])

    def test_invalid_value_raises(self):
        with self.assertRaises(SettingsError):
            resolve({"rotor_port": "no-es-numero"}, {})
        with self.assertRaises(SettingsError):
            resolve({}, {"observer_lat": 999.0})

    def test_unknown_keys_dropped(self):
        out = resolve({"clave": 1}, {"otra": 2})
        self.assertNotIn("clave", out)
        self.assertNotIn("otra", out)


class TestXdgPaths(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in
                       ("XDG_CONFIG_HOME", "XDG_STATE_HOME")}

    def tearDown(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_config_path_uses_xdg_config_home(self):
        os.environ["XDG_CONFIG_HOME"] = "/tmp/xdg-cfg"
        self.assertEqual(default_config_path(),
                         os.path.join("/tmp/xdg-cfg", APP_NAME, "settings.json"))

    def test_log_path_uses_xdg_state_home(self):
        os.environ["XDG_STATE_HOME"] = "/tmp/xdg-state"
        self.assertEqual(default_log_path(),
                         os.path.join("/tmp/xdg-state", APP_NAME, "gui.log"))

    def test_fallback_to_home_when_env_unset(self):
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("XDG_STATE_HOME", None)
        home = os.path.expanduser("~")
        self.assertEqual(default_config_path(),
                         os.path.join(home, ".config", APP_NAME, "settings.json"))
        self.assertEqual(default_log_path(),
                         os.path.join(home, ".local", "state", APP_NAME, "gui.log"))

    def test_settings_default_path_respects_xdg_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XDG_CONFIG_HOME"] = tmp
            s = Settings()  # sin path explícito
            self.assertEqual(s.path,
                             os.path.join(tmp, APP_NAME, "settings.json"))
            s.save({"rotor_port": 4533})
            self.assertTrue(os.path.isfile(s.path))


class TestFileLogging(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.log_path = os.path.join(self.tmp.name, "logs", "gui.log")

    def tearDown(self):
        # limpiar handlers globales del logger para no contaminar otros tests
        logger = logging.getLogger(LOGGER_NAME)
        for handler in list(logger.handlers):
            if getattr(handler, "satground_path", None):
                logger.removeHandler(handler)
                handler.close()
        self.tmp.cleanup()

    def test_install_none_or_empty_returns_none(self):
        self.assertIsNone(install_file_logging(None))
        self.assertIsNone(install_file_logging(""))

    def test_sink_writes_all_levels(self):
        sink = install_file_logging(self.log_path)
        sink("error", "fallo de rotor")
        sink("success", "todo correcto")
        sink("warning", "aviso")
        sink("nivel_desconocido", "desconocido")
        with open(self.log_path, "r", encoding="utf-8") as fh:
            content = fh.read()
        self.assertIn("[ERROR] fallo de rotor", content)
        self.assertIn("[INFO] todo correcto", content)
        self.assertIn("[WARNING] aviso", content)
        # nivel desconocido -> INFO
        self.assertIn("[INFO] desconocido", content)

    def test_reinstall_same_path_does_not_duplicate_handlers(self):
        install_file_logging(self.log_path)
        install_file_logging(self.log_path)
        logger = logging.getLogger(LOGGER_NAME)
        tagged = [h for h in logger.handlers
                  if getattr(h, "satground_path", None)
                  == os.path.abspath(self.log_path)]
        self.assertEqual(len(tagged), 1)
        sink = install_file_logging(self.log_path)
        sink("info", "mensaje-unico")
        with open(self.log_path, "r", encoding="utf-8") as fh:
            content = fh.read()
        self.assertEqual(content.count("mensaje-unico"), 1)

    def test_controller_forwards_events_to_sink(self):
        sink = install_file_logging(self.log_path)
        controller = Controller(demo=True, log_sink=sink)
        try:
            with open(self.log_path, "r", encoding="utf-8") as fh:
                content = fh.read()
            self.assertIn("Controlador iniciado", content)
        finally:
            controller.shutdown()

    def test_failing_sink_is_isolated(self):
        def bad_sink(level, msg):
            raise RuntimeError("sink roto")

        controller = Controller(demo=True, log_sink=bad_sink)
        try:
            # el controlador sigue funcionando pese al fallo del sink
            self.assertTrue(any("Controlador iniciado" in entry["msg"]
                                for entry in controller.logs()))
            snapshot = controller.snapshot()
            self.assertIsInstance(snapshot, dict)
        finally:
            controller.shutdown()


if __name__ == "__main__":
    unittest.main()