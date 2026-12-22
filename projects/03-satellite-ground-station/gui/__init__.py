"""
gui — GUI de la estacion terrena de satelites (Proyecto 03).

Modulos:
  tle_manager:    gestion de efemerides TLE (carga, parseo, almacenamiento)
  rotctld_client: cliente TCP del protocolo rotctld (Hamlib) + simulador
  skyfield_tracker: tracker orbital con Skyfield (SGP4)
  gui:            interfaz grafica Tkinter + matplotlib

Uso:
  python -m projects.03-satellite-ground-station.gui.gui --demo
  python projects/03-satellite-ground-station/gui/gui.py --demo
"""

from .tle_manager import TLE, TLELibrary, get_demo_satellites, load_tle_file
from .rotctld_client import RotctldClient, MockRotor, RotorState
from .skyfield_tracker import SkyfieldTracker, Observer, SatellitePosition, PassEvent

__all__ = [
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
    # Re-exports perezosos del modulo gui.gui (ver __getattr__)
    "parse_args",
    "APP_TITLE",
    "APP_VERSION",
    "DEFAULT_OBSERVER_LAT",
    "DEFAULT_OBSERVER_LON",
    "DEFAULT_OBSERVER_ELEV",
    "DEFAULT_SDR_FREQ_HZ",
    "DEFAULT_TRACK_INTERVAL",
]

# Simbolos del modulo gui.gui que se exportan de forma perezosa (PEP 562).
# Se resuelven solo cuando se accede a ellos, evitando importar tkinter en
# el import del paquete (util en entornos sin pantalla).
_GUI_LAZY_EXPORTS = frozenset({
    "parse_args",
    "APP_TITLE",
    "APP_VERSION",
    "DEFAULT_OBSERVER_LAT",
    "DEFAULT_OBSERVER_LON",
    "DEFAULT_OBSERVER_ELEV",
    "DEFAULT_SDR_FREQ_HZ",
    "DEFAULT_TRACK_INTERVAL",
})


def __getattr__(name):
    """Exportacion perezosa de simbolos del submodulo gui.gui (PEP 562)."""
    if name in _GUI_LAZY_EXPORTS:
        from . import gui as _gui
        return getattr(_gui, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    """Incluye los exportados perezosamente en la introsuccion."""
    return sorted(set(globals()) | _GUI_LAZY_EXPORTS)
