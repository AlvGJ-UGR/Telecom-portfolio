#!/usr/bin/env python3
"""
controller.py
Controlador agnostico de UI para la estacion terrena (Proyecto 03).

Este es el UNICO modulo que consume tle_manager, rotctld_client y
skyfield_tracker. Cualquier frontend (la web local en gui/web/, tests,
CLI) habla exclusivamente con este controlador mediante:

  - Estado:   Controller.snapshot() -> dict JSON-safe
  - Comandos: add_tle(), select_satellite(), start_tracking(), rotor_point()...

Diseno:
  - Thread-safe: un RLock protege todo el estado mutable.
  - El bucle de seguimiento corre en un hilo daemon con cierre limpio
    (shutdown()/stop_tracking() son idempotentes).
  - La prediccion de pases corre en un hilo aparte para no bloquear.
  - Sin tkinter ni flask: testeable en headless (test_controller.py).

Proyecto 03 — Estacion terrena de satelites
Portfolio de Ingenieria de Telecomunicaciones
"""

from __future__ import annotations

import os
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Optional

try:  # modo paquete (python3 -m gui.web / from gui import controller)
    from .tle_manager import TLE, TLELibrary, get_demo_satellites, load_tle_file
    from .rotctld_client import RotctldClient, MockRotor
    from .skyfield_tracker import SkyfieldTracker, Observer, SatellitePosition
    from skyfield.api import load, EarthSatellite
except ImportError:  # modo script (python3 gui.py)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from tle_manager import TLE, TLELibrary, get_demo_satellites, load_tle_file
    from rotctld_client import RotctldClient, MockRotor
    from skyfield_tracker import SkyfieldTracker, Observer, SatellitePosition
    from skyfield.api import load, EarthSatellite


# --- Constantes de aplicacion (superficie publica reexportada por gui.py) ---

APP_TITLE = "Satellite Ground Station — Proyecto 03"
APP_VERSION = "0.1.0"

DEFAULT_OBSERVER_LAT = 40.4168  # Madrid
DEFAULT_OBSERVER_LON = -3.7038
DEFAULT_OBSERVER_ELEV = 650.0  # metros

DEFAULT_SDR_FREQ_HZ = 137_100_000.0  # NOAA APT ~137.1 MHz
DEFAULT_TRACK_INTERVAL = 2.0  # segundos entre actualizaciones

HISTORY_LEN = 600        # muestras de telemetria conservadas para graficas
LOG_LEN = 500             # entradas de log conservadas
PASS_LOOKAHEAD_H = 48.0   # horas de prediccion de pases
PASS_MIN_ELEV_DEG = 10.0  # elevacion minima para considerar pase util
ROTOR_RETRY_S = 10.0      # reintento de reconexion del rotor (rotctld real)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


# --- Validacion de entradas (usada por comandos y capa web) ---

def validate_angle(value: float, lo: float, hi: float, name: str) -> float:
    v = float(value)
    if not (lo <= v <= hi):
        raise ValueError(f"{name} fuera de rango [{lo}, {hi}]: {v}")
    return v


def validate_freq(value: float) -> float:
    v = float(value)
    if not (v > 0.0) or v == float("inf"):
        raise ValueError(f"frecuencia debe ser finita y > 0 Hz: {v}")
    return v


class Controller:
    """Controlador de aplicacion agnostico de la UI.

    Gestiona la biblioteca TLE, el rotor (real o simulado), el tracker
    orbital y el bucle de seguimiento. Todo el estado es privado y se
    expone unicamente via snapshot() como dict JSON-safe.
    """

    def __init__(
        self,
        *,
        demo: bool = True,
        host: str = "localhost",
        port: int = 4533,
        timeout: float = 5.0,
        observer_lat: float = DEFAULT_OBSERVER_LAT,
        observer_lon: float = DEFAULT_OBSERVER_LON,
        observer_elev: float = DEFAULT_OBSERVER_ELEV,
        sdr_freq: float = DEFAULT_SDR_FREQ_HZ,
        track_interval: float = DEFAULT_TRACK_INTERVAL,
        log_sink=None,
    ) -> None:
        if track_interval <= 0:
            raise ValueError("track_interval debe ser > 0")
        validate_angle(observer_lat, -90.0, 90.0, "latitud")
        validate_angle(observer_lon, -180.0, 180.0, "longitud")
        validate_freq(sdr_freq)

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._closed = False
        # Callback opcional (level, msg) para logging persistente a fichero;
        # ver gui.settings.install_file_logging(). None = sin logging externo.
        self._log_sink = log_sink

        self._demo = bool(demo)
        self._host = host
        self._port = int(port)
        self._timeout = float(timeout)
        self._track_interval = float(track_interval)

        self._observer = Observer(
            lat_deg=float(observer_lat),
            lon_deg=float(observer_lon),
            elevation_m=float(observer_elev),
        )
        self._sdr_freq = float(sdr_freq)

        self._lib: TLELibrary = get_demo_satellites() if self._demo else TLELibrary()
        self._selected: Optional[str] = None
        self._tracker: Optional[SkyfieldTracker] = None

        self._rotor = MockRotor() if self._demo else RotctldClient(
            host=host, port=port, timeout=timeout
        )
        self._rotor_connected = False
        self._rotor_error: Optional[str] = None
        self._last_rotor_retry = 0.0

        self._tracking = False
        self._track_thread: Optional[threading.Thread] = None
        self._tick = 0
        self._history: deque = deque(maxlen=HISTORY_LEN)
        self._logs: deque = deque(maxlen=LOG_LEN)
        self._passes: list = []
        self._predict_thread: Optional[threading.Thread] = None

        self._log("info", f"Controlador iniciado (modo {'DEMO' if self._demo else 'ROTCTLD'})")
        if self._demo:
            self._log("info", f"Biblioteca demo cargada: {len(self._lib.names())} satelites")
    # --- Logging interno ---

    def _log(self, level: str, msg: str) -> None:
        """Registra un evento con marca de tiempo UTC y severidad.

        Si se pasó log_sink en la construcción, además reenvía cada evento
        al callback (p. ej. logging persistente a fichero). Un fallo del
        sink nunca rompe el controlador.
        """
        with self._lock:
            self._logs.append({"t": _iso(_utcnow()), "level": level, "msg": msg})
        sink = self._log_sink
        if sink is not None:
            try:
                sink(level, msg)
            except Exception:  # el logging nunca debe romper el control
                pass

    def logs(self) -> list:
        with self._lock:
            return list(self._logs)

    # --- Gestion de la biblioteca TLE ---

    def load_demo_library(self) -> None:
        """Carga la biblioteca de TLEs de ejemplo (modo demo)."""
        with self._lock:
            self._lib = get_demo_satellites()
            self._selected = None
            self._tracker = None
            self._history.clear()
            self._passes = []
            self._log("success", f"Biblioteca demo cargada: {len(self._lib.names())} satelites")

    def add_tle(self, name: str, line1: str, line2: str) -> TLE:
        """Valida y anade un TLE de dos lineas a la biblioteca."""
        name = (name or "").strip()
        if not name:
            raise ValueError("el nombre del satelite no puede estar vacio")
        l1 = (line1 or "").strip()
        l2 = (line2 or "").strip()
        if not l1.startswith("1 ") or not l2.startswith("2 "):
            raise ValueError("linea 1 debe empezar por '1 ' y linea 2 por '2 '")
        tle = TLE.from_lines(name, l1, l2)  # valida checksums y campos
        with self._lock:
            self._lib.add(tle)
            self._log("success", f"TLE anadido: {name} ({tle.orbit_type})")
        return tle

    def load_tle_file(self, path: str) -> int:
        """Carga TLEs desde un fichero; devuelve cuantos se anadieron."""
        lib = load_tle_file(path)
        if not lib.names():
            raise ValueError(f"el fichero no contiene TLEs validos: {path}")
        with self._lock:
            for name in lib.names():
                self._lib.add(lib.get(name))
            self._log("success", f"{len(lib.names())} TLE(s) cargados desde {os.path.basename(path)}")
        return len(lib.names())

    def remove_tle(self, name: str) -> bool:
        with self._lock:
            removed = self._lib.remove(name)
            if removed:
                self._log("warning", f"TLE eliminado: {name}")
                if self._selected == name:
                    self._selected = None
                    self._tracker = None
                    self._history.clear()
                    self._passes = []
            return removed

    def satellite_names(self) -> list:
        with self._lock:
            return sorted(self._lib.names())

    def satellites_info(self) -> list:
        """Fichas JSON-safe de todos los TLEs de la biblioteca."""
        with self._lock:
            out = []
            for name in sorted(self._lib.names()):
                t = self._lib.get(name)
                out.append({
                    "name": t.name,
                    "epoch": t.epoch,
                    "orbit_type": t.orbit_type,
                    "altitude_km": t.altitude_km,
                    "period_min": t.orbit_period_min,
                    "inclination_deg": t.inclination,
                    "mean_motion": t.mean_motion,
                    "selected": name == self._selected,
                })
            return out

    def selected_satellite(self) -> Optional[str]:
        with self._lock:
            return self._selected

    def select_satellite(self, name: str) -> None:
        """Selecciona un satelite: reconstruye el tracker y reinicia telemetria."""
        with self._lock:
            tle = self._lib.get(name)
            if tle is None:
                raise ValueError(f"satelite no encontrado en la biblioteca: {name}")
            self._selected = name
            self._tracker = self._build_tracker(tle)
            self._tick = 0
            self._history.clear()
            self._passes = []
            self._log("info", f"Satelite seleccionado: {name} ({tle.orbit_type})")
        self._start_pass_prediction()

    def _build_tracker(self, tle: TLE) -> SkyfieldTracker:
        """Construye un SkyfieldTracker a partir de un TLE (llamar con lock)."""
        sat = EarthSatellite(tle.line1, tle.line2, tle.name, load.timescale())
        return SkyfieldTracker(sat, self._observer,
                               tle_line1=tle.line1, tle_line2=tle.line2)

    # --- Observador y SDR ---

    def set_observer(self, lat: float, lon: float, elev_m: float = 0.0) -> None:
        """Cambia la posicion del observador y reconstruye el tracker."""
        lat = validate_angle(lat, -90.0, 90.0, "latitud")
        lon = validate_angle(lon, -180.0, 180.0, "longitud")
        elev_m = float(elev_m)
        if elev_m < -500.0 or elev_m > 10000.0:
            raise ValueError(f"elevacion fuera de rango [-500, 10000] m: {elev_m}")
        with self._lock:
            self._observer = Observer(lat_deg=lat, lon_deg=lon, elevation_m=elev_m)
            if self._selected is not None:
                tle = self._lib.get(self._selected)
                if tle is not None:
                    self._tracker = self._build_tracker(tle)
            self._history.clear()
            self._log("info", f"Observador: lat={lat:.4f} lon={lon:.4f} elev={elev_m:.0f} m")

    def observer_info(self) -> dict:
        with self._lock:
            return {
                "lat_deg": self._observer.lat_deg,
                "lon_deg": self._observer.lon_deg,
                "elevation_m": self._observer.elevation_m,
            }

    def set_sdr_freq(self, freq_hz: float) -> None:
        freq_hz = validate_freq(freq_hz)
        with self._lock:
            self._sdr_freq = freq_hz
            self._log("info", f"Frecuencia SDR: {freq_hz / 1e6:.6f} MHz")

    def sdr_freq(self) -> float:
        with self._lock:
            return self._sdr_freq

    # --- Rotor ---

    def rotor_connect(self) -> bool:
        """Conecta al rotctld real (no-op en modo demo)."""
        if self._demo:
            with self._lock:
                self._rotor_connected = True
                self._rotor_error = None
            return True
        client = self._rotor
        try:
            ok = client.connect()
        except Exception as exc:  # noqa: BLE001 - reporte a UI
            ok = False
            err = str(exc)
        else:
            err = None if ok else "el servidor rotctld no acepto la conexion"
        with self._lock:
            self._rotor_connected = bool(ok)
            self._rotor_error = err if not ok else None
            if ok:
                self._log("success", f"Rotor conectado: {self._host}:{self._port}")
            else:
                self._log("error", f"Fallo al conectar rotor {self._host}:{self._port}: {err}")
        return bool(ok)

    def rotor_disconnect(self) -> None:
        with self._lock:
            try:
                self._rotor.close()
            except Exception:  # noqa: BLE001
                pass
            if not self._demo:
                self._rotor = RotctldClient(host=self._host, port=self._port,
                                            timeout=self._timeout)
            self._rotor_connected = False
            self._log("warning", "Rotor desconectado por el usuario")

    def rotor_point(self, az_deg: float, el_deg: float) -> bool:
        """Apunta el rotor a una posicion (AZ 0-360, EL 0-90)."""
        az_deg = validate_angle(az_deg, 0.0, 360.0, "azimut") % 360.0
        el_deg = validate_angle(el_deg, 0.0, 90.0, "elevacion")
        with self._lock:
            if not self._rotor_connected:
                raise ConnectionError("rotor no conectado")
            try:
                ok = bool(self._rotor.set_pos(az_deg, el_deg))
            except Exception as exc:  # noqa: BLE001
                self._rotor_connected = False
                self._rotor_error = str(exc)
                self._log("error", f"Fallo al apuntar rotor: {exc}")
                raise ConnectionError(str(exc)) from exc
            if not ok:
                self._log("warning", f"El rotor rechazo P {az_deg:.1f} {el_deg:.1f}")
            return ok

    def rotor_home(self) -> bool:
        with self._lock:
            if not self._rotor_connected:
                raise ConnectionError("rotor no conectado")
            try:
                return bool(self._rotor.set_pos(0.0, 90.0))
            except Exception as exc:  # noqa: BLE001
                self._rotor_connected = False
                self._rotor_error = str(exc)
                self._log("error", f"Fallo en home del rotor: {exc}")
                raise ConnectionError(str(exc)) from exc

    def rotor_stop(self) -> bool:
        with self._lock:
            if not self._rotor_connected:
                raise ConnectionError("rotor no conectado")
            try:
                stopper = getattr(self._rotor, "stop", None)
                return bool(stopper()) if callable(stopper) else True
            except Exception as exc:  # noqa: BLE001
                self._rotor_connected = False
                self._rotor_error = str(exc)
                self._log("error", f"Fallo al parar rotor: {exc}")
                raise ConnectionError(str(exc)) from exc

    def rotor_state(self) -> dict:
        """Estado del rotor JSON-safe (MockRotor tiene get_state; RotctldClient no)."""
        with self._lock:
            az = el = None
            homed = False
            getter = getattr(self._rotor, "get_state", None)
            if callable(getter):
                try:
                    st = getter()
                    az, el, homed = st.az, st.el, st.homed
                except Exception:  # noqa: BLE001
                    pass
            elif self._rotor_connected:
                try:
                    pos = self._rotor.get_pos()
                    if pos is not None:
                        az, el = pos
                except Exception:  # noqa: BLE001
                    pass
            return {
                "mode": "demo" if self._demo else "rotctld",
                "connected": self._rotor_connected,
                "homed": homed,
                "az_deg": az,
                "el_deg": el,
                "error": self._rotor_error,
                "host": None if self._demo else self._host,
                "port": None if self._demo else self._port,
            }

    # --- Bucle de seguimiento ---

    @property
    def tracking(self) -> bool:
        with self._lock:
            return self._tracking

    def start_tracking(self) -> None:
        """Arranca (o reanuda) el bucle de seguimiento."""
        with self._lock:
            if self._closed:
                raise RuntimeError("controlador cerrado")
            if self._tracking:
                return
            if self._tracker is None:
                raise ValueError("selecciona primero un satelite")
            self._tracking = True
            self._stop_event.clear()
            self._track_thread = threading.Thread(
                target=self._track_loop, name="tracking", daemon=True
            )
            self._track_thread.start()
            self._log("success", "Seguimiento iniciado")

    def stop_tracking(self) -> None:
        """Detiene el bucle de seguimiento (idempotente)."""
        with self._lock:
            if not self._tracking:
                return
            self._tracking = False
            self._stop_event.set()
            self._log("warning", "Seguimiento detenido")
        thread = self._track_thread
        self._track_thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=5.0)

    def _track_loop(self) -> None:
        """Bucle principal: calcula posicion, correccion Doppler y apunta rotor."""
        interval = self._track_interval
        next_rotor_retry = 0.0
        while not self._stop_event.is_set():
            t_start = time.monotonic()
            try:
                with self._lock:
                    tracker = self._tracker
                    sdr_freq = self._sdr_freq
                    demo = self._demo
                if tracker is None:
                    break

                pos = tracker.current_position()
                corrected_hz = sdr_freq * (1.0 - pos.doppler_fraction)
                shift_hz = -pos.doppler_fraction * sdr_freq

                with self._lock:
                    self._tick += 1
                    self._history.append({
                        "t": _iso(pos.timestamp),
                        "az_deg": float(pos.az_deg),
                        "el_deg": float(pos.el_deg),
                        "distance_km": float(pos.distance_km),
                        "visible": bool(pos.visible),
                    })

                # Apuntado automatico al rotor cuando el satelite es visible
                if pos.visible and not demo:
                    if self._rotor_connected:
                        try:
                            self._rotor.set_pos(pos.az_deg, pos.el_deg)
                        except Exception as exc:  # noqa: BLE001
                            with self._lock:
                                self._rotor_connected = False
                                self._rotor_error = str(exc)
                            self._log("error", f"Enlace rotor perdido: {exc}")
                            next_rotor_retry = time.monotonic() + ROTOR_RETRY_S
                    elif time.monotonic() >= next_rotor_retry:
                        next_rotor_retry = time.monotonic() + ROTOR_RETRY_S
                        self.rotor_connect()

                if self._tick % 30 == 1:  # log periodico (cada ~60 s a 2 s)
                    self._log("info",
                              f"{pos.name}: AZ {pos.az_deg:.1f} EL {pos.el_deg:.1f} "
                              f"dist {pos.distance_km:.0f} km "
                              f"{'VISIBLE' if pos.visible else 'bajo horizonte'}")

            except Exception as exc:  # noqa: BLE001 - el bucle nunca debe morir en silencio
                self._log("error", f"Error en bucle de seguimiento: {exc}")
                with self._lock:
                    self._tracking = False
                break

            elapsed = time.monotonic() - t_start
            self._stop_event.wait(max(0.05, interval - elapsed))

        with self._lock:
            self._tracking = False

    # --- Prediccion de pases (hilo aparte, no bloquea el seguimiento) ---

    def _start_pass_prediction(self) -> None:
        if self._predict_thread is not None and self._predict_thread.is_alive():
            return
        self._predict_thread = threading.Thread(
            target=self._predict_passes, name="pass-prediction", daemon=True
        )
        self._predict_thread.start()

    def _predict_passes(self) -> None:
        try:
            with self._lock:
                tracker = self._tracker
            if tracker is None:
                return
            passes = tracker.predict_passes(
                start_time=None,
                search_hours=PASS_LOOKAHEAD_H,
                min_elevation_deg=PASS_MIN_ELEV_DEG,
            )
            with self._lock:
                self._passes = [
                    {
                        "aos": _iso(p.aos_time),
                        "max_el": _iso(p.max_el_time),
                        "los": _iso(p.los_time),
                        "max_elevation_deg": round(p.max_elevation_deg, 1),
                        "duration_min": round(p.duration_min, 1),
                        "aos_az_deg": round(p.aos_az_deg, 1),
                        "los_az_deg": round(p.los_az_deg, 1),
                    }
                    for p in passes[:12]
                ]
            self._log("info", f"{len(self._passes)} pases previstos en 48 h")
        except Exception as exc:  # noqa: BLE001
            self._log("error", f"Fallo al predecir pases: {exc}")

    # --- Estado inmutable para la UI ---

    def snapshot(self) -> dict:
        """Estado actual de la aplicacion, JSON-safe y defensivo."""
        with self._lock:
            selected = self._selected
            tracker = self._tracker
            pos_info = None
            doppler = None
            if tracker is not None and selected is not None:
                try:
                    p = tracker.current_position()
                    pos_info = {
                        "name": p.name,
                        "utc": _iso(p.timestamp),
                        "az_deg": round(float(p.az_deg), 4),
                        "el_deg": round(float(p.el_deg), 4),
                        "distance_km": round(float(p.distance_km), 1),
                        "visible": bool(p.visible),
                        "elevation_km": None if p.elevation_km is None else round(float(p.elevation_km), 1),
                    }
                    doppler = {
                        "shift_hz": round(-float(p.doppler_fraction) * self._sdr_freq, 1),
                        "corrected_hz": round(self._sdr_freq * (1.0 - float(p.doppler_fraction)), 1),
                    }
                except Exception:  # noqa: BLE001 - TLE obsoleto etc.
                    pass

            history = list(self._history)[-HISTORY_LEN:]
            passes = list(self._passes)
            logs = list(self._logs)[-100:]
            rotor = self.rotor_state()
            observer = self.observer_info()
            sats = self.satellites_info()
            tick = self._tick
            tracking = self._tracking

        return {
            "app": {"title": APP_TITLE, "version": APP_VERSION},
            "utc": _iso(_utcnow()),
            "demo": self._demo,
            "tracking": tracking,
            "tick": tick,
            "observer": observer,
            "satellites": sats,
            "selected": selected,
            "position": pos_info,
            "doppler": doppler,
            "sdr_freq_hz": self._sdr_freq,
            "rotor": rotor,
            "history": history,
            "passes": passes,
            "logs": logs,
        }

    # --- Ciclo de vida ---

    def shutdown(self) -> None:
        """Detiene bucles y cierra recursos (idempotente)."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
        self._stop_event.set()
        self.stop_tracking()
        if self._predict_thread is not None:
            self._predict_thread.join(timeout=2.0)
        with self._lock:
            try:
                self._rotor.close()
            except Exception:  # noqa: BLE001
                pass
            self._log("info", "Controlador cerrado")

    def __enter__(self) -> "Controller":
        return self

    def __exit__(self, *exc) -> None:
        self.shutdown()

    def __repr__(self) -> str:
        with self._lock:
            return (f"<Controller demo={self._demo} selected={self._selected!r} "
                    f"tracking={self._tracking} sats={len(self._lib.satellites)}>")
