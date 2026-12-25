#!/usr/bin/env python3
"""
settings.py — configuración persistente y logging a fichero (Proyecto 03).

Aporta las dos piezas de persistencia local de la aplicación:

  1. Settings: almacén tipado en JSON dentro del directorio de
     configuración XDG (~/.config/satground-station/settings.json por
     defecto). Prioridad de valores: argumentos CLI > fichero de
     ajustes > valores por defecto integrados (ver resolve()).

  2. Logging a fichero: handler rotativo (stdlib logging) conectado al
     _log() interno del controlador mediante el callback "log_sink".
     El fichero vive en el directorio de estado XDG
     (~/.local/state/satground-station/gui.log por defecto).

Diseño:
  - Sin dependencias fuera de la stdlib.
  - La validación reutiliza los validadores del controlador
    (validate_angle, validate_freq) para no duplicar reglas.
  - Todas las rutas son inyectables (argumento o variable de entorno
    XDG) para que las pruebas sean headless y no toquen $HOME real.

Proyecto 03 — Estación terrena de satélites
Portfolio de Ingeniería de Telecomunicaciones
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import math
import os
import sys

try:  # modo paquete (python3 -m gui.web / from gui import settings)
    from .controller import (
        DEFAULT_OBSERVER_LAT,
        DEFAULT_OBSERVER_LON,
        DEFAULT_OBSERVER_ELEV,
        DEFAULT_SDR_FREQ_HZ,
        DEFAULT_TRACK_INTERVAL,
        validate_angle,
        validate_freq,
    )
except ImportError:  # modo script (sys.path ya apunta a gui/)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from controller import (
        DEFAULT_OBSERVER_LAT,
        DEFAULT_OBSERVER_LON,
        DEFAULT_OBSERVER_ELEV,
        DEFAULT_SDR_FREQ_HZ,
        DEFAULT_TRACK_INTERVAL,
        validate_angle,
        validate_freq,
    )

try:  # defaults del servidor web; fuente única de verdad: gui.web.server
    try:
        from .web.server import DEFAULT_WEB_HOST, DEFAULT_WEB_PORT
    except ImportError:
        from web.server import DEFAULT_WEB_HOST, DEFAULT_WEB_PORT
except ImportError:  # flask no disponible: espejo local de los defaults
    DEFAULT_WEB_HOST, DEFAULT_WEB_PORT = "127.0.0.1", 8037

__all__ = [
    "APP_NAME",
    "DEFAULTS",
    "LOGGER_NAME",
    "Settings",
    "SettingsError",
    "default_config_path",
    "default_log_path",
    "install_file_logging",
    "resolve",
    "validate_values",
]

# Nombre de la aplicación usado como directorio dentro de $XDG_*
APP_NAME = "satground-station"

# Nombre del logger stdlib dedicado al logging de fichero
LOGGER_NAME = "satground"

# Valores por defecto integrados. Los numéricos reutilizan las constantes
# del controlador (fuente única de verdad); el resto son los defaults
# históricos de la CLI (rotctld localhost:4533, web 127.0.0.1:8037).
DEFAULTS = {
    "demo": True,
    "rotor_host": "localhost",
    "rotor_port": 4533,
    "rotor_timeout": 5.0,
    "observer_lat": DEFAULT_OBSERVER_LAT,
    "observer_lon": DEFAULT_OBSERVER_LON,
    "observer_elev": DEFAULT_OBSERVER_ELEV,
    "sdr_freq": DEFAULT_SDR_FREQ_HZ,
    "track_interval": DEFAULT_TRACK_INTERVAL,
    "web_host": DEFAULT_WEB_HOST,
    "web_port": DEFAULT_WEB_PORT,
    "no_browser": False,
}

_BOOL_KEYS = ("demo", "no_browser")
_STR_KEYS = ("rotor_host", "web_host")
_INT_KEYS = ("rotor_port", "web_port")
_FLOAT_KEYS = ("rotor_timeout", "observer_lat", "observer_lon",
               "observer_elev", "sdr_freq", "track_interval")


class SettingsError(ValueError):
    """Valor de configuración inválido (tipo, rango o fichero corrupto)."""


# ----------------------------------------------------------------------
# Rutas XDG
# ----------------------------------------------------------------------

def _xdg_dir(env_var: str, fallback_parts: tuple) -> str:
    """Directorio de la app dentro de una base XDG (con fallback a ~)."""
    base = os.environ.get(env_var, "").strip()
    if not base:
        base = os.path.join(os.path.expanduser("~"), *fallback_parts)
    return os.path.join(base, APP_NAME)


def default_config_path() -> str:
    """Ruta del fichero de ajustes: $XDG_CONFIG_HOME/satground-station/settings.json."""
    return os.path.join(_xdg_dir("XDG_CONFIG_HOME", (".config",)), "settings.json")


def default_log_path() -> str:
    """Ruta del log rotativo: $XDG_STATE_HOME/satground-station/gui.log."""
    return os.path.join(_xdg_dir("XDG_STATE_HOME", (".local", "state")), "gui.log")


# ----------------------------------------------------------------------
# Validación del esquema
# ----------------------------------------------------------------------

def validate_values(raw: dict) -> dict:
    """Valida y coerciona un diccionario de ajustes al esquema completo.

    Acepta números como str ("4533") para tolerar ficheros a mano, pero
    rechaza bools en campos numéricos y cualquier valor fuera de rango.
    Recoge TODOS los errores antes de fallar (mensaje único por clave).

    Raises:
        SettingsError: si algún campo es inválido.
    """
    if not isinstance(raw, dict):
        raise SettingsError("los ajustes deben ser un diccionario")

    errors: list = []
    out: dict = {}

    def err(key: str, msg: str) -> None:
        errors.append(f"{key}: {msg}")

    # --- booleanos ---
    for key in _BOOL_KEYS:
        v = raw.get(key, DEFAULTS[key])
        if isinstance(v, bool):
            out[key] = v
        else:
            err(key, "debe ser booleano (true/false)")

    # --- cadenas no vacías ---
    for key in _STR_KEYS:
        v = raw.get(key, DEFAULTS[key])
        if isinstance(v, str) and v.strip():
            out[key] = v.strip()
        else:
            err(key, "debe ser una cadena no vacía")

    # --- puertos TCP ---
    for key in _INT_KEYS:
        v = raw.get(key, DEFAULTS[key])
        if isinstance(v, bool):
            err(key, "debe ser un entero [1, 65535]")
            continue
        try:
            n = int(str(v).strip())
        except (TypeError, ValueError):
            err(key, "debe ser un entero [1, 65535]")
            continue
        if not (1 <= n <= 65535):
            err(key, f"puerto fuera de rango [1, 65535]: {n}")
        else:
            out[key] = n

    # --- numéricos con validadores del controlador ---
    def _num(key: str, coerce=float) -> None:
        v = raw.get(key, DEFAULTS[key])
        if isinstance(v, bool):
            err(key, "debe ser numérico")
            return
        try:
            out[key] = coerce(str(v).strip() if isinstance(v, str) else v)
        except (TypeError, ValueError):
            err(key, "debe ser numérico")
            return
        if not math.isfinite(out[key]):
            err(key, "debe ser finito")
            out.pop(key, None)

    _num("rotor_timeout")
    _num("observer_lat")
    _num("observer_lon")
    _num("observer_elev")
    _num("sdr_freq")
    _num("track_interval")

    # Rangos de negocio (reutilizando los validadores del controlador)
    try:
        if "observer_lat" in out:
            validate_angle(out["observer_lat"], -90.0, 90.0, "observer_lat")
    except ValueError as exc:
        err("observer_lat", str(exc))
        out.pop("observer_lat", None)
    try:
        if "observer_lon" in out:
            validate_angle(out["observer_lon"], -180.0, 180.0, "observer_lon")
    except ValueError as exc:
        err("observer_lon", str(exc))
        out.pop("observer_lon", None)
    try:
        if "sdr_freq" in out:
            validate_freq(out["sdr_freq"])
    except ValueError as exc:
        err("sdr_freq", str(exc))
        out.pop("sdr_freq", None)
    for key in ("rotor_timeout", "track_interval"):
        if key in out and out[key] <= 0.0:
            err(key, "debe ser > 0")
            out.pop(key, None)
    # observer_elev solo se exige finito: una elevación negativa es físicamente
    # válida (p. ej. una estación en el Mar Muerto, ~-430 m).

    if errors:
        raise SettingsError("; ".join(errors))
    return out


# ----------------------------------------------------------------------
# Almacén persistente
# ----------------------------------------------------------------------

class Settings:
    """Ajustes tipados persistidos como JSON en disco.

    Al construirse carga el fichero si existe (validándolo); si no,
    arranca con DEFAULTS. Las claves desconocidas del fichero se ignoran
    (compatibilidad hacia adelante). save() escribe de forma atómica
    (fichero temporal + os.replace) creando directorios padre.
    """

    def __init__(self, path: str | None = None) -> None:
        self.path = os.path.abspath(os.path.expanduser(path)) if path \
            else default_config_path()
        self._values: dict = dict(DEFAULTS)
        self._load()

    def _load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
        except FileNotFoundError:
            return  # primera ejecución: se usan los defaults
        except (OSError, json.JSONDecodeError) as exc:
            raise SettingsError(f"no se pueden leer los ajustes de {self.path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise SettingsError(f"el fichero de ajustes debe contener un objeto JSON: {self.path}")
        merged = dict(DEFAULTS)
        merged.update(raw)
        self._values = validate_values(merged)

    @property
    def values(self) -> dict:
        """Copia de los ajustes vigentes (defaults + fichero)."""
        return dict(self._values)

    def __getitem__(self, key: str):
        return self._values[key]

    def get(self, key: str, default=None):
        return self._values.get(key, default)

    def save(self, values: dict | None = None) -> str:
        """Valida y escribe los ajustes de forma atómica. Devuelve la ruta."""
        data = validate_values({**DEFAULTS, **(values if values is not None else self._values)})
        payload = {k: data[k] for k in sorted(data)}
        parent = os.path.dirname(self.path) or "."
        try:
            os.makedirs(parent, exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, ensure_ascii=False)
                fh.write("\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        except OSError as exc:
            raise SettingsError(f"no se pueden escribir los ajustes en {self.path}: {exc}") from exc
        self._values = data
        return self.path


# ----------------------------------------------------------------------
# Prioridad CLI > fichero > defaults
# ----------------------------------------------------------------------

def resolve(cli: dict, stored: dict | None = None) -> dict:
    """Aplica la prioridad: argumentos CLI > fichero > defaults integrados.

    Los valores None en `cli` se tratan como "no especificado en CLI"
    (los usan los parsers con sentinela None). El resultado queda
    validado contra el esquema completo.
    """
    merged: dict = dict(DEFAULTS)
    for src in (stored, cli):
        if not src:
            continue
        for key, value in src.items():
            if key in merged and value is not None:
                merged[key] = value
    return validate_values(merged)


# ----------------------------------------------------------------------
# Logging a fichero (handler rotativo puenteado con Controller._log)
# ----------------------------------------------------------------------

_LEVELS = {
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "success": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
}


def install_file_logging(path: str | None = None, *,
                         max_bytes: int = 512 * 1024,
                         backup_count: int = 3):
    """Activa el logging a fichero y devuelve el sink(level, msg).

    - path None o vacío  -> desactivado (devuelve None).
    - Crea el directorio padre si falta.
    - RotatingFileHandler: max_bytes por fichero, backup_count copias.
    - Idempotente por ruta: reinstalar la misma ruta no duplica handlers.

    El sink devuelve None si el logging está desactivado; el Controller
    lo trata como "sin sink" y su comportamiento no cambia.
    """
    if not path:
        return None
    path = os.path.abspath(os.path.expanduser(str(path)))

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # Evitar duplicados si se reinstala la misma ruta (p. ej. en pruebas)
    for handler in list(logger.handlers):
        if getattr(handler, "satground_path", None) == path:
            logger.removeHandler(handler)
            handler.close()

    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        path, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8")
    handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S%z"))
    handler.satground_path = path  # marca para la deduplicación anterior
    logger.addHandler(handler)

    def sink(level: str, msg: str) -> None:
        logger.log(_LEVELS.get(str(level).lower(), logging.INFO), msg)

    return sink