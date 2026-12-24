#!/usr/bin/env python3
"""
__main__.py — punto de entrada: python3 -m gui.web

Arranca el backend local y sirve el frontend estatico. Reutiliza el
parseo de argumentos de gui.py (--demo, --host, --port, --observer-*,
--sdr-freq, --track-interval) y anade --web-host/--web-port/--no-browser.
"""

from __future__ import annotations

import os
import sys

# Permitir ejecucion directa del fichero (python3 gui/web/__main__.py)
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))

from gui.controller import Controller, APP_TITLE, APP_VERSION  # noqa: E402
from gui.web.server import run_server, DEFAULT_WEB_HOST, DEFAULT_WEB_PORT  # noqa: E402


def _build_parser():
    import argparse
    p = argparse.ArgumentParser(
        description=f"{APP_TITLE} — interfaz web local",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--demo", action="store_true", default=True,
                   help="Modo demo sin hardware (activo por defecto)")
    p.add_argument("--no-demo", dest="demo", action="store_false",
                   help="Desactiva el modo demo y conecta al rotctld real")
    p.add_argument("--host", default="localhost", help="Host del servidor rotctld")
    p.add_argument("--port", type=int, default=4533, help="Puerto del servidor rotctld")
    p.add_argument("--timeout", type=float, default=5.0, help="Timeout de conexion TCP")
    p.add_argument("--observer-lat", type=float, default=40.4168)
    p.add_argument("--observer-lon", type=float, default=-3.7038)
    p.add_argument("--observer-elev", type=float, default=650.0)
    p.add_argument("--sdr-freq", type=float, default=137_100_000.0)
    p.add_argument("--track-interval", type=float, default=2.0)
    p.add_argument("--web-host", default=DEFAULT_WEB_HOST,
                   help=f"Host del servidor web (default: {DEFAULT_WEB_HOST})")
    p.add_argument("--web-port", type=int, default=DEFAULT_WEB_PORT,
                   help=f"Puerto del servidor web (default: {DEFAULT_WEB_PORT})")
    p.add_argument("--no-browser", action="store_true",
                   help="No abrir el navegador automaticamente")
    return p


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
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
        run_server(controller, host=args.web_host, port=args.web_port,
                   open_browser=not args.no_browser)
    except OSError as exc:
        print(f"[ERROR] no se puede servir en {args.web_host}:{args.web_port}: {exc}",
              file=sys.stderr)
        return 1
    finally:
        controller.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())