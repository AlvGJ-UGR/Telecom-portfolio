#!/usr/bin/env python3
"""
rotctld_client.py
Cliente TCP minimalista del protocolo rotctld (Hamlib) para comunicar
con el puente del rotor. Soporta set_pos, get_pos y cierre de sesion.

Proyecto 03 — Estacion terrena de satelites
Portfolio de Ingenieria de Telecomunicaciones

No requiere hardware: modo 'demo' simula el rotor internamente.
Para modo real, requiere que rotctld_bridge.py este corriendo.
"""

from __future__ import annotations

import socket
import threading
from dataclasses import dataclass
from typing import Optional


@dataclass
class RotorState:
    """Estado del rotor."""

    az: float = 0.0
    el: float = 0.0
    homed: bool = False
    connected: bool = False
    error: Optional[str] = None


class RotctldClient:
    """Cliente TCP del protocolo rotctld (Hamlib).

    Protocolo basico:
        P <az> <el>   -> RPRT <err>   (set position)
        p              -> <az>\\n<el>  (get position)
        S              -> RPRT 0       (stop)
        q              -> (cierra)     (quit)

    Referencia: https://hamlib.sourceforge.net/html/rotctld.1.html
    """

    def __init__(self, host: str = "localhost", port: int = 4533, timeout: float = 5.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sock: Optional[socket.socket] = None
        self._file_in = None
        self._file_out = None
        self.state = RotorState()
        self._lock = threading.Lock()

    def connect(self) -> bool:
        """Conecta al servidor rotctld. Devuelve True si se conecta."""
        with self._lock:
            try:
                self.sock = socket.create_connection(
                    (self.host, self.port), timeout=self.timeout
                )
                self.sock.settimeout(self.timeout)
                self._file_in = self.sock.makefile("r")
                self._file_out = self.sock.makefile("w")
                self.state.connected = True
                self.state.error = None
                return True
            except (socket.timeout, OSError, ConnectionRefusedError) as e:
                self.state.connected = False
                self.state.error = str(e)
                return False

    def set_pos(self, az: float, el: float) -> bool:
        """Envia posicion Az/El al rotor. Devuelve True si la respuesta es OK."""
        with self._lock:
            if not self.state.connected or not self.sock:
                self.state.error = "No conectado"
                return False
            try:
                cmd = f"P {az:.2f} {el:.2f}\n"
                self._file_out.write(cmd)
                self._file_out.flush()
                resp = self._file_in.readline().strip()
                if resp.startswith("RPRT 0"):
                    self.state.error = None
                    return True
                self.state.error = f"Error: {resp}"
                return False
            except (socket.timeout, OSError) as e:
                self.state.error = str(e)
                self.state.connected = False
                return False

    def get_pos(self) -> Optional[tuple[float, float]]:
        """Obtiene la posicion actual del rotor. Devuelve (az, el) o None."""
        with self._lock:
            if not self.state.connected or not self.sock:
                self.state.error = "No conectado"
                return None
            try:
                self._file_out.write("p\n")
                self._file_out.flush()
                az_str = self._file_in.readline().strip()
                el_str = self._file_in.readline().strip()
                az = float(az_str)
                el = float(el_str)
                self.state.az = az
                self.state.el = el
                self.state.error = None
                return (az, el)
            except (socket.timeout, OSError, ValueError) as e:
                self.state.error = str(e)
                return None

    def stop(self) -> bool:
        """Envia comando de parada (no-op para el firmware actual)."""
        with self._lock:
            if not self.state.connected or not self.sock:
                return False
            try:
                self._file_out.write("S\n")
                self._file_out.flush()
                resp = self._file_in.readline().strip()
                return resp.startswith("RPRT 0")
            except (socket.timeout, OSError):
                return False

    def close(self) -> None:
        """Cierra la sesion TCP y desconecta."""
        with self._lock:
            if self.sock:
                try:
                    self._file_out.write("q\n")
                    self._file_out.flush()
                except (socket.timeout, OSError):
                    pass
                try:
                    self.sock.close()
                except OSError:
                    pass
                self.sock = None
                self._file_in = None
                self._file_out = None
                self.state.connected = False

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *args):
        self.close()

    def __repr__(self):
        status = "connected" if self.state.connected else "disconnected"
        return f"RotctldClient({self.host}:{self.port}, {status})"


class MockRotor:
    """Simulador de rotor para modo sin hardware.

    Permite probar el GUI sin necesidad de tener rotctld_bridge.py
    corriendo. Simula un rotor con movimiento continuo (instantaneo
    en modo demo, o con velocidad finita si se activa).
    """

    def __init__(self, speed_deg_per_s: float = 1.0):
        self.az = 0.0
        self.el = 0.0
        self.homed = True
        self.speed = speed_deg_per_s  # grados/segundo para simular movimiento
        self._moving = False
        self._move_start = None

    def set_pos(self, az: float, el: float) -> bool:
        self.az = az
        self.el = el
        return True

    def get_pos(self) -> tuple[float, float]:
        return self.az, self.el

    def get_state(self) -> RotorState:
        return RotorState(
            az=self.az,
            el=self.el,
            homed=self.homed,
            connected=True,
            error=None,
        )
