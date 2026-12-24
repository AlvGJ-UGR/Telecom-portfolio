"""
gui.web — interfaz web local de la estacion terrena (Proyecto 03).

Frontend estatico (HTML/CSS/JS sin build) servido por un backend Flask
local (127.0.0.1) con API REST + SSE. Toda la logica de dominio vive en
gui.controller; esta capa solo traduce HTTP <-> controlador.

Uso:
  python3 -m gui.web [--demo] [--web-port 8037]
"""

from .server import create_app, run_server

__all__ = ["create_app", "run_server"]