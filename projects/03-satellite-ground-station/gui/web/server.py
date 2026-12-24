#!/usr/bin/env python3
"""
server.py
Backend Flask local (127.0.0.1) para la estacion terrena (Proyecto 03).

Capa fina sobre gui.controller: traduce peticiones HTTP a comandos del
controlador y expone el estado via REST (JSON) y SSE (/api/stream).

Seguridad:
  - Bind por defecto solo a 127.0.0.1 (no accesible fuera de la maquina).
  - Validacion de entradas delegada en el controlador (ValueError -> 400).
"""

from __future__ import annotations

import json
import os
import time
from typing import Optional

try:
    from flask import Flask, jsonify, request, Response
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "[ERROR] flask no esta disponible: pip install flask"
    ) from exc

try:  # modo paquete
    from ..controller import Controller, APP_TITLE, APP_VERSION
except ImportError:  # modo script
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from controller import Controller, APP_TITLE, APP_VERSION

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

DEFAULT_WEB_HOST = "127.0.0.1"
DEFAULT_WEB_PORT = 8037


def _err(message: str, status: int):
    return jsonify({"error": message}), status


def create_app(controller: Controller) -> Flask:
    """Construye la app Flask around un Controller existente."""
    app = Flask(
        __name__,
        static_folder=STATIC_DIR,
        static_url_path="/static",
    )
    app.config["JSON_SORT_KEYS"] = False
    app.controller = controller  # accesible en tests: app.controller

    # ---------- Pagina ----------

    @app.route("/")
    def index():
        return app.send_static_file("index.html")

    # ---------- Estado ----------

    @app.route("/api/state")
    def api_state():
        return jsonify(controller.snapshot())

    # ---------- Biblioteca TLE ----------

    @app.route("/api/satellites", methods=["POST"])
    def api_add_satellite():
        data = request.get_json(silent=True) or {}
        try:
            tle = controller.add_tle(
                data.get("name", ""), data.get("line1", ""), data.get("line2", "")
            )
        except ValueError as exc:
            return _err(str(exc), 400)
        return jsonify({"ok": True, "name": tle.name}), 201

    @app.route("/api/satellites/<name>", methods=["DELETE"])
    def api_remove_satellite(name: str):
        removed = controller.remove_tle(name)
        if not removed:
            return _err(f"satelite no encontrado: {name}", 404)
        return jsonify({"ok": True})

    @app.route("/api/satellites/<name>/select", methods=["POST"])
    def api_select_satellite(name: str):
        try:
            controller.select_satellite(name)
        except ValueError as exc:
            return _err(str(exc), 404)
        return jsonify({"ok": True, "selected": name})

    @app.route("/api/demo", methods=["POST"])
    def api_load_demo():
        controller.load_demo_library()
        return jsonify({"ok": True})

    @app.route("/api/tle-file", methods=["POST"])
    def api_tle_file():
        """Carga TLEs subidos (multipart) o desde una ruta local."""
        path: Optional[str] = None
        if "file" in request.files:
            f = request.files["file"]
            path = os.path.join(STATIC_DIR, "_upload_tle.txt")
            f.save(path)
        else:
            data = request.get_json(silent=True) or {}
            path = data.get("path", "")
        if not path:
            return _err("falta fichero (campo 'file' o 'path')", 400)
        try:
            n = controller.load_tle_file(path)
        except (OSError, ValueError) as exc:
            return _err(str(exc), 400)
        finally:
            if path.endswith("_upload_tle.txt") and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
        return jsonify({"ok": True, "added": n})

    # ---------- Seguimiento ----------

    @app.route("/api/tracking/start", methods=["POST"])
    def api_tracking_start():
        try:
            controller.start_tracking()
        except (ValueError, RuntimeError) as exc:
            return _err(str(exc), 409)
        return jsonify({"ok": True, "tracking": True})

    @app.route("/api/tracking/stop", methods=["POST"])
    def api_tracking_stop():
        controller.stop_tracking()
        return jsonify({"ok": True, "tracking": False})

    # ---------- Rotor ----------

    @app.route("/api/rotor/connect", methods=["POST"])
    def api_rotor_connect():
        ok = controller.rotor_connect()
        return (jsonify({"ok": ok}) if ok
                else _err(controller.rotor_state().get("error") or "conexion fallida", 503))

    @app.route("/api/rotor/disconnect", methods=["POST"])
    def api_rotor_disconnect():
        controller.rotor_disconnect()
        return jsonify({"ok": True})

    @app.route("/api/rotor/point", methods=["POST"])
    def api_rotor_point():
        data = request.get_json(silent=True) or {}
        try:
            ok = controller.rotor_point(float(data.get("az", 0)), float(data.get("el", 0)))
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)
        except ConnectionError as exc:
            return _err(str(exc), 409)
        return jsonify({"ok": ok})

    @app.route("/api/rotor/home", methods=["POST"])
    def api_rotor_home():
        try:
            ok = controller.rotor_home()
        except ConnectionError as exc:
            return _err(str(exc), 409)
        return jsonify({"ok": ok})

    @app.route("/api/rotor/stop", methods=["POST"])
    def api_rotor_stop():
        try:
            ok = controller.rotor_stop()
        except ConnectionError as exc:
            return _err(str(exc), 409)
        return jsonify({"ok": ok})

    # ---------- Configuracion ----------

    @app.route("/api/observer", methods=["POST"])
    def api_observer():
        data = request.get_json(silent=True) or {}
        try:
            controller.set_observer(
                float(data.get("lat", 0)), float(data.get("lon", 0)),
                float(data.get("elev", 0)),
            )
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)
        return jsonify({"ok": True})

    @app.route("/api/frequency", methods=["POST"])
    def api_frequency():
        data = request.get_json(silent=True) or {}
        try:
            controller.set_sdr_freq(float(data.get("hz", 0)))
        except (ValueError, TypeError) as exc:
            return _err(str(exc), 400)
        return jsonify({"ok": True})
    # ---------- SSE: flujo de telemetria en vivo ----------

    @app.route("/api/stream")
    def api_stream():
        def event_stream():
            interval = max(0.5, controller._track_interval)  # noqa: SLF001
            # Evento inicial inmediato + uno por intervalo de seguimiento
            yield _sse(controller.snapshot())
            try:
                while True:
                    time.sleep(interval)
                    yield _sse(controller.snapshot())
            except GeneratorExit:
                pass  # cliente desconectado: limpieza silenciosa

        resp = Response(
            event_stream(),
            mimetype="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive",
            },
        )
        return resp

    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            return _err(f"endpoint no encontrado: {request.path}", 404)
        return e

    @app.errorhandler(500)
    def internal_error(e):
        return _err("error interno del servidor", 500)

    return app


def _sse(snapshot: dict) -> str:
    """Formatea un snapshot como evento SSE."""
    return f"event: state\ndata: {json.dumps(snapshot)}\n\n"


def run_server(controller: Controller, host: str = DEFAULT_WEB_HOST,
                port: int = DEFAULT_WEB_PORT, open_browser: bool = True) -> None:
    """Arranca el servidor Flask local (bloqueante hasta Ctrl-C)."""
    app = create_app(controller)
    url = f"http://{host}:{port}"
    print(f"\n  {APP_TITLE} v{APP_VERSION}")
    print(f"  Servidor web local: {url}")
    print(f"  Modo: {'DEMO' if controller._demo else 'ROTCTLD'}")  # noqa: SLF001
    print("  Ctrl-C para salir\n")
    if open_browser:
        import webbrowser
        import threading
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        # threaded=True permite simultaneidad entre REST y SSE.
        app.run(host=host, port=port, threaded=True, debug=False,
                use_reloader=False)
    except KeyboardInterrupt:
        print("\n[Cerrando] ...")
    finally:
        controller.shutdown()
