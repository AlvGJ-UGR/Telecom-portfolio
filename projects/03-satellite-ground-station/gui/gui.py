#!/usr/bin/env python3
"""
gui.py — punto de entrada de la GUI (Proyecto 03 — Estación terrena).

Desde la migración a la arquitectura web (Opción A), este módulo es un
lanzador retrocompatible:

  - Re-exporta las constantes y el parseo de argumentos que el resto del
    proyecto (y las pruebas) esperan encontrar aquí.
  - ``main()`` arranca el backend web local (Flask, 127.0.0.1) y sirve la
    interfaz "mission control" desde gui.web.

La interfaz Tkinter original se conserva en ``gui/legacy_tk_gui.py``.

Uso:
  python3 gui.py                     # modo demo, abre navegador en :8037
  python3 -m gui.gui --no-demo --host rotord.lan
  python3 -m gui.web                 # equivalente
"""

from __future__ import annotations

import os
import sys

try:  # modo paquete (python3 -m gui.gui / from gui import parse_args)
    from .controller import (
        Controller,
        APP_TITLE,
        APP_VERSION,
        DEFAULT_OBSERVER_LAT,
        DEFAULT_OBSERVER_LON,
        DEFAULT_OBSERVER_ELEV,
        DEFAULT_SDR_FREQ_HZ,
        DEFAULT_TRACK_INTERVAL,
    )
except ImportError:  # modo script (python3 gui.py)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from controller import (
        Controller,
        APP_TITLE,
        APP_VERSION,
        DEFAULT_OBSERVER_LAT,
        DEFAULT_OBSERVER_LON,
        DEFAULT_OBSERVER_ELEV,
        DEFAULT_SDR_FREQ_HZ,
        DEFAULT_TRACK_INTERVAL,
    )

__all__ = [
    "parse_args",
    "main",
    "APP_TITLE",
    "APP_VERSION",
    "DEFAULT_OBSERVER_LAT",
    "DEFAULT_OBSERVER_LON",
    "DEFAULT_OBSERVER_ELEV",
    "DEFAULT_SDR_FREQ_HZ",
    "DEFAULT_TRACK_INTERVAL",
]


# ----------------------------------------------------------------------
# Argument parsing
# ----------------------------------------------------------------------

def parse_args(argv=None):
    """Parsea los argumentos de la aplicación.

    Conserva exactamente los valores por defecto históricos (los usan
    gui/test_gui.py) y añade los opcionales del servidor web.
    """
    import argparse
    try:
        from .web.server import DEFAULT_WEB_HOST, DEFAULT_WEB_PORT
    except ImportError:
        from web.server import DEFAULT_WEB_HOST, DEFAULT_WEB_PORT
    p = argparse.ArgumentParser(
        description="GUI de la estacion terrena de satelites (Proyecto 03)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--demo", action="store_true", default=True,
                   help="Modo demo sin hardware (activo por defecto)")
    p.add_argument("--no-demo", dest="demo", action="store_false",
                   help="Desactiva el modo demo y conecta al rotctld real")
    p.add_argument("--host", default="localhost", help="Host del servidor rotctld")
    p.add_argument("--port", type=int, default=4533, help="Puerto del servidor rotctld")
    p.add_argument("--timeout", type=float, default=5.0, help="Timeout de conexion TCP")
    p.add_argument("--observer-lat", type=float, default=DEFAULT_OBSERVER_LAT,
                   help=f"Latitud del observador (default: {DEFAULT_OBSERVER_LAT})")
    p.add_argument("--observer-lon", type=float, default=DEFAULT_OBSERVER_LON,
                   help=f"Longitud del observador (default: {DEFAULT_OBSERVER_LON})")
    p.add_argument("--observer-elev", type=float, default=DEFAULT_OBSERVER_ELEV,
                   help=f"Altitud del observador en metros (default: {DEFAULT_OBSERVER_ELEV})")
    p.add_argument("--sdr-freq", type=float, default=DEFAULT_SDR_FREQ_HZ,
                   help=f"Frecuencia SDR por defecto en Hz (default: {DEFAULT_SDR_FREQ_HZ})")
    p.add_argument("--track-interval", type=float, default=DEFAULT_TRACK_INTERVAL,
                   help=f"Segundos entre actualizaciones (default: {DEFAULT_TRACK_INTERVAL})")
    p.add_argument("--web-host", default=DEFAULT_WEB_HOST,
                   help=f"Host del servidor web (default: {DEFAULT_WEB_HOST})")
    p.add_argument("--web-port", type=int, default=DEFAULT_WEB_PORT,
                   help=f"Puerto del servidor web (default: {DEFAULT_WEB_PORT})")
    p.add_argument("--no-browser", action="store_true",
                   help="No abrir el navegador automaticamente")
    return p.parse_args(argv)


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------

def main(argv=None):
    """Arranca la estacion terrena: backend local + interfaz web."""
    args = parse_args(argv)
    controller = Controller(
        demo=args.demo,
        host=args.host,
        port=args.port,
        timeout=args.timeout,
        observer_lat=args.observer_lat,
        observer_lon=args.observer_lon,
        observer_elev=args.observer_elev,
        sdr_freq=args.sdr_freq,
        track_interval=args.track_interval,
    )
    try:
        from .web.server import run_server
        run_server(controller, host=args.web_host, port=args.web_port,
                   open_browser=not args.no_browser)
    except ImportError:
        # Lanzamiento como script suelto (sys.path ya corregido arriba)
        from web.server import run_server
        run_server(controller, host=args.web_host, port=args.web_port,
                   open_browser=not args.no_browser)
    finally:
        controller.shutdown()


if __name__ == "__main__":
    main()