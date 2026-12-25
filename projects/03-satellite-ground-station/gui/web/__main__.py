#!/usr/bin/env python3
"""
__main__.py — punto de entrada: python3 -m gui.web

Arranca el backend local y sirve el frontend estático.

Configuración (prioridad: CLI > fichero de ajustes > defaults):
  - El fichero de ajustes vive en el directorio de configuración XDG
    (~/.config/satground-station/settings.json); se cambia con --config
    y se persiste con --save-settings.
  - El logging a fichero (rotativo) vive en el directorio de estado XDG
    (~/.local/state/satground-station/gui.log); se cambia con --log-file
    o se desactiva con --no-log-file.

Flags heredados de la GUI histórica: --demo/--no-demo, --host, --port,
--timeout, --observer-lat/-lon/-elev, --sdr-freq, --track-interval,
--web-host, --web-port, --no-browser.
"""

from __future__ import annotations

import os
import sys

# Permitir ejecucion directa del fichero (python3 gui/web/__main__.py)
if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))))

from gui.controller import Controller, APP_TITLE, APP_VERSION  # noqa: E402
from gui.settings import (  # noqa: E402
    Settings,
    SettingsError,
    resolve,
    install_file_logging,
    default_config_path,
    default_log_path,
)
from gui.web.server import run_server, DEFAULT_WEB_HOST, DEFAULT_WEB_PORT  # noqa: E402


def _build_parser():
    import argparse
    p = argparse.ArgumentParser(
        description=f"{APP_TITLE} — interfaz web local",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Prioridad de configuración: CLI > fichero de ajustes > defaults.\n"
            f"Fichero de ajustes por defecto: {default_config_path()}\n"
            f"Log por defecto: {default_log_path()}"
        ),
    )
    g_rot = p.add_argument_group("rotctld (rotor)")
    g_rot.add_argument("--demo", action="store_true", default=None,
                       help="Modo demo sin hardware (anula el fichero de ajustes)")
    g_rot.add_argument("--no-demo", dest="demo", action="store_false",
                       help="Desactiva el modo demo y conecta al rotctld real")
    g_rot.add_argument("--host", default=None, help="Host del servidor rotctld")
    g_rot.add_argument("--port", type=int, default=None, help="Puerto del servidor rotctld")
    g_rot.add_argument("--timeout", type=float, default=None,
                       help="Timeout de conexión TCP")
    g_obs = p.add_argument_group("observador / SDR")
    g_obs.add_argument("--observer-lat", type=float, default=None,
                       help="Latitud del observador (grados)")
    g_obs.add_argument("--observer-lon", type=float, default=None,
                       help="Longitud del observador (grados)")
    g_obs.add_argument("--observer-elev", type=float, default=None,
                       help="Altitud del observador (metros)")
    g_obs.add_argument("--sdr-freq", type=float, default=None,
                       help="Frecuencia SDR por defecto (Hz)")
    g_obs.add_argument("--track-interval", type=float, default=None,
                       help="Segundos entre actualizaciones del seguimiento")
    g_web = p.add_argument_group("servidor web")
    g_web.add_argument("--web-host", default=None,
                       help=f"Host del servidor web (default: {DEFAULT_WEB_HOST})")
    g_web.add_argument("--web-port", type=int, default=None,
                       help=f"Puerto del servidor web (default: {DEFAULT_WEB_PORT})")
    g_web.add_argument("--no-browser", action="store_true", default=None,
                       help="No abrir el navegador automáticamente")
    g_cfg = p.add_argument_group("persistencia local")
    g_cfg.add_argument("--config", default=None, metavar="PATH",
                       help="Ruta del fichero de ajustes (default: XDG)")
    g_cfg.add_argument("--log-file", default=None, metavar="PATH",
                       help="Ruta del log rotativo (default: XDG state)")
    g_cfg.add_argument("--no-log-file", action="store_true",
                       help="Desactiva el logging a fichero")
    g_cfg.add_argument("--save-settings", action="store_true",
                       help="Persiste la configuración efectiva en el fichero de ajustes")
    return p


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)

    # 1) Fichero de ajustes (si existe); inválido -> error claro, sin arrancar
    try:
        settings = Settings(path=args.config)
    except SettingsError as exc:
        print(f"[ERROR] configuración inválida: {exc}", file=sys.stderr)
        return 2

    # 2) Prioridad: CLI (no-None) > fichero > defaults integrados
    cli = {
        "demo": args.demo,
        "rotor_host": args.host,
        "rotor_port": args.port,
        "rotor_timeout": args.timeout,
        "observer_lat": args.observer_lat,
        "observer_lon": args.observer_lon,
        "observer_elev": args.observer_elev,
        "sdr_freq": args.sdr_freq,
        "track_interval": args.track_interval,
        "web_host": args.web_host,
        "web_port": args.web_port,
        "no_browser": args.no_browser,
    }
    try:
        values = resolve(cli, settings.values)
    except SettingsError as exc:
        print(f"[ERROR] configuración inválida: {exc}", file=sys.stderr)
        return 2

    # 3) Persistencia opcional de la configuración efectiva
    if args.save_settings:
        try:
            path = settings.save(values)
        except SettingsError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2
        print(f"[settings] configuración efectiva guardada en: {path}")

    # 4) Logging a fichero (rotativo) puenteado con Controller._log
    log_path = None if args.no_log_file else (args.log_file or default_log_path())
    sink = install_file_logging(log_path)

    # 5) Controlador + servidor
    controller = Controller(
        demo=values["demo"],
        host=values["rotor_host"],
        port=values["rotor_port"],
        timeout=values["rotor_timeout"],
        observer_lat=values["observer_lat"],
        observer_lon=values["observer_lon"],
        observer_elev=values["observer_elev"],
        sdr_freq=values["sdr_freq"],
        track_interval=values["track_interval"],
        log_sink=sink,
    )
    try:
        run_server(controller, host=values["web_host"], port=values["web_port"],
                   open_browser=not values["no_browser"])
    except OSError as exc:
        print(f"[ERROR] no se puede servir en {values['web_host']}:{values['web_port']}: {exc}",
              file=sys.stderr)
        return 1
    finally:
        controller.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())