#!/usr/bin/env python3
"""
gui.py
Interfaz grafica de usuario para la estacion terrena de satelites.

Proporciona:
  - Seleccion y carga de TLEs (fichero o demo)
  - Prediccion de pases (AOS/culminacion/LOS)
  - Seguimiento en tiempo real con Az/El y distancia
  - Visualizacion en tiempo real (grafico Az/El y elevacion)
  - Control manual de la antena (Az/El)
  - Correccion Doppler automatica para el SDR
  - Estado del sistema (conexion, homing, etc.)

Proyecto 03 — Estacion terrena de satelites
Portfolio de Ingenieria de Telecomunicaciones

Dependencias:
  - tkinter (estandar, Python 3)
  - matplotlib
  - skyfield
  - pyserial (solo para modo hardware)

Uso:
  python gui.py                          # modo demo (sin hardware)
  python gui.py --host localhost --port 4533  # modo real (rotctld_bridge)
  python gui.py --observer-lat 40.4168 --observer-lon -3.7038 --observer-elev 650
"""

from __future__ import annotations

import math
import os
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Optional

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
except ImportError:
    print("[ERROR] tkinter no esta disponible. Instala python3-tk.")
    sys.exit(1)

try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
except ImportError:
    print("[ERROR] matplotlib no esta disponible. pip install matplotlib")
    sys.exit(1)

from skyfield.api import load, wgs84, EarthSatellite

try:
    from .tle_manager import TLE, TLELibrary, get_demo_satellites
    from .rotctld_client import RotctldClient, MockRotor, RotorState
    from .skyfield_tracker import SkyfieldTracker, Observer, SatellitePosition, PassEvent
except ImportError:
    # Ejecucion directa (python3 gui.py): no hay paquete padre,
    # se usan imports absolutos con el directorio del script en sys.path
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from tle_manager import TLE, TLELibrary, get_demo_satellites
    from rotctld_client import RotctldClient, MockRotor, RotorState
    from skyfield_tracker import SkyfieldTracker, Observer, SatellitePosition, PassEvent


# --- Constantes de la aplicacion ---

DEFAULT_OBSERVER_LAT = 40.4168  # Madrid
DEFAULT_OBSERVER_LON = -3.7038
DEFAULT_OBSERVER_ELEV = 650.0  # metros

DEFAULT_SDR_FREQ_HZ = 137_100_000.0  # NOAA APT ~137.1 MHz
DEFAULT_TRACK_INTERVAL = 2.0  # segundos entre actualizaciones

APP_TITLE = "Satellite Ground Station — Proyecto 03"
APP_VERSION = "0.1.0"


# --- Widget auxiliar: etiqueta con formato ---

class InfoLabel(ttk.Frame):
    """Marco con etiqueta + valor, estilo consistente."""

    def __init__(self, parent, label_text, value="", font_value=("Courier", 14, "bold")):
        super().__init__(parent)
        ttk.Label(self, text=label_text, font=("Segoe UI", 9)).pack(side=tk.LEFT)
        self._value_label = ttk.Label(self, text=value, font=font_value)
        self._value_label.pack(side=tk.LEFT, padx=(10, 0))

    def set_value(self, value: str):
        """Actualiza el valor mostrado."""
        self._value_label.config(text=value)


# --- Widget: grafico embebido ---

class TrackingPlot:
    """Grafico matplotlib embebido para visualizacion en tiempo real."""

    def __init__(self, parent, title: str, x_label: str, y_label: str,
                 y_min: Optional[float] = None, y_max: Optional[float] = None):
        self.figure = Figure(figsize=(5, 3), dpi=100)
        self.ax = self.figure.add_subplot(111)
        self.ax.set_title(title, fontsize=10)
        self.ax.set_xlabel(x_label)
        self.ax.set_ylabel(y_label)
        self.ax.grid(True, alpha=0.3)

        if y_min is not None and y_max is not None:
            self.ax.set_ylim(y_min, y_max)

        self.x_data = []
        self.y_data = []
        self.line, = self.ax.plot([], [], "b-", linewidth=1.2, label="Señal")
        self.ax.legend(fontsize=7, loc="upper right")

        # Canvas Tkinter
        self.canvas = FigureCanvasTkAgg(self.figure, master=parent)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def update(self, x, y):
        """Añade un punto y redibuja."""
        self.x_data.append(x)
        self.y_data.append(y)

        # Mantener solo los ultimos 500 puntos para rendimiento
        if len(self.x_data) > 500:
            self.x_data = self.x_data[-500:]
            self.y_data = self.y_data[-500:]

        self.line.set_data(self.x_data, self.y_data)

        if self.y_data:
            y_min = min(self.y_data)
            y_max = max(self.y_data)
            margin = (y_max - y_min) * 0.1 if y_max != y_min else 1.0
            self.ax.set_ylim(y_min - margin, y_max + margin)

        self.ax.relim()
        self.ax.autoscale_view()
        self.figure.canvas.draw()
        self.figure.canvas.flush_events()

    def clear(self):
        """Limpia los datos del grafico."""
        self.x_data.clear()
        self.y_data.clear()
        self.line.set_data([], [])
        self.figure.canvas.draw()
        self.figure.canvas.flush_events()


# --- Aplicacion principal ---

class SatelliteGroundStationGUI:
    """GUI principal de la estacion terrena de satelites."""

    def __init__(self, root: tk.Tk, args):
        self.root = root
        self.args = args

        # Estado
        self.current_tle: Optional[TLE] = None
        self.tracker: Optional[SkyfieldTracker] = None
        self.observer = Observer(
            lat_deg=args.observer_lat,
            lon_deg=args.observer_lon,
            elevation_m=args.observer_elev,
        )
        self.sdr_freq_hz = args.sdr_freq
        self.is_tracking = False
        self.track_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # Rotor
        if args.demo:
            self.rotor = MockRotor()
            self.client: Optional[RotctldClient] = None
        else:
            self.rotor = MockRotor()  # fallback
            self.client = RotctldClient(args.host, args.port, args.timeout)
            connected = self.client.connect()
            if connected:
                pos = self.client.get_pos()
                if pos:
                    self.rotor.az, self.rotor.el = pos
                    self.rotor.homed = True
            else:
                print(f"[AVISO] No se pudo conectar a {args.host}:{args.port}. "
                      f"Usando modo demo.")
                self.client = None

        # TLEs
        self.tle_lib = TLELibrary()
        self.demo_sats = get_demo_satellites()

        # Datos de tracking
        self.az_history: list[float] = []
        self.el_history: list[float] = []
        self.dist_history: list[float] = []
        self.time_history: list[datetime] = []

        # Construir la interfaz
        self._build_ui()

        # Cargar TLEs demo por defecto
        for name in self.demo_sats.names():
            self.tle_lib.add(self.demo_sats.get(name))

        if self.tle_lib.names():
            self._select_satellite(self.tle_lib.names()[0])

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        """Construye toda la interfaz de usuario."""
        self.root.title(f"{APP_TITLE} v{APP_VERSION}")
        self.root.geometry("1200x800")

        # === Panel superior: control de satelite ===
        self._build_satellite_panel()

        # === Panel central: tracking + pases ===
        self._build_center_panel()

        # === Panel inferior: control manual + estado ===
        self._build_bottom_panel()

    def _build_satellite_panel(self):
        """Panel superior: seleccion de satelite, carga TLE, controles."""
        frame = ttk.Frame(self.root)
        frame.pack(fill=tk.X, padx=10, pady=5)

        # Lista de satelites
        ttk.Label(frame, text="Satelite:").pack(side=tk.LEFT, padx=(0, 5))
        self.sat_list = ttk.Combobox(frame, width=25, state="readonly")
        self.sat_list.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.sat_list.bind("<<ComboboxSelected>>", self._on_satellite_selected)

        # Botones de carga
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="📂 Cargar TLE",
                   command=self._load_tle_file).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="📊 Demo",
                   command=self._load_demo_tles).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="✏️ Manual",
                   command=self._manual_tle_input).pack(side=tk.LEFT, padx=2)

        # Informacion del satelite
        ttk.Separator(frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)
        self.info_type = InfoLabel(frame, "Tipo orbita:")
        self.info_type.pack(side=tk.LEFT, padx=(0, 10))
        self.info_alt = InfoLabel(frame, "Altitud:")
        self.info_alt.pack(side=tk.LEFT, padx=(0, 10))
        self.info_period = InfoLabel(frame, "Periodo:")
        self.info_period.pack(side=tk.LEFT, padx=(0, 10))
        self.info_epoch = InfoLabel(frame, "Epoch:")
        self.info_epoch.pack(side=tk.LEFT, padx=(0, 10))

    def _build_center_panel(self):
        """Panel central: datos de tracking, pases, graficos."""
        center = ttk.Frame(self.root)
        center.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Columna izquierda: datos de posicion + pases
        left = ttk.Frame(center)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # Datos de posicion actual
        pos_frame = ttk.LabelFrame(left, text="Posicion actual")
        pos_frame.pack(fill=tk.X, pady=(0, 5))

        self.pos_az = ttk.Label(pos_frame, text="Az: --°", font=("Courier", 12))
        self.pos_az.pack(side=tk.LEFT, padx=10, pady=2)
        self.pos_el = ttk.Label(pos_frame, text="El: --°", font=("Courier", 12))
        self.pos_el.pack(side=tk.LEFT, padx=10, pady=2)
        self.pos_dist = ttk.Label(pos_frame, text="Dist: -- km", font=("Courier", 12))
        self.pos_dist.pack(side=tk.LEFT, padx=10, pady=2)
        self.pos_visible = ttk.Label(pos_frame, text="Visible: --", font=("Courier", 12))
        self.pos_visible.pack(side=tk.LEFT, padx=10, pady=2)

        # Prediccion de pases
        passes_frame = ttk.LabelFrame(left, text="Proximos pases")
        passes_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))

        # Treeview para pases
        cols = ("Hora AOS", "El Max", "Duracion", "Hora LOS")
        self.passes_tree = ttk.Treeview(passes_frame, columns=cols, show="headings", height=6)
        for col in cols:
            self.passes_tree.heading(col, text=col)
            self.passes_tree.column(col, width=120)
        scrollbar = ttk.Scrollbar(passes_frame, orient=tk.VERTICAL, command=self.passes_tree.yview)
        self.passes_tree.configure(yscrollcommand=scrollbar.set)
        self.passes_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Graficos
        plots_frame = ttk.Frame(left)
        plots_frame.pack(fill=tk.BOTH, expand=True)
        self.plot_az = TrackingPlot(plots_frame, "Azimut (°)", "Tiempo (s)", "Az (°)", -10, 110)
        self.plot_el = TrackingPlot(plots_frame, "Elevacion (°)", "Tiempo (s)", "El (°)", -10, 100)

        # Columna derecha: SDR + control manual
        right = ttk.Frame(center)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))

        # Panel SDR
        sdr_frame = ttk.LabelFrame(right, text="SDR")
        sdr_frame.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(sdr_frame, text="Frecuencia:").pack(anchor=tk.W, padx=5, pady=2)
        self.sdr_freq_var = tk.StringVar(value=str(DEFAULT_SDR_FREQ_HZ))
        ttk.Entry(sdr_frame, textvariable=self.sdr_freq_var).pack(fill=tk.X, padx=5, pady=2)
        ttk.Button(sdr_frame, text="Aplicar freq",
                   command=self._apply_sdr_freq).pack(fill=tk.X, padx=5, pady=2)

        self.sdr_doppler = ttk.Label(sdr_frame, text="Doppler: -- Hz", font=("Courier", 9))
        self.sdr_doppler.pack(anchor=tk.W, padx=5, pady=2)
        self.sdr_corrected = ttk.Label(sdr_frame, text="Corregida: -- MHz", font=("Courier", 9))
        self.sdr_corrected.pack(anchor=tk.W, padx=5, pady=2)

        # Panel control manual
        ctrl_frame = ttk.LabelFrame(right, text="Control manual")
        ctrl_frame.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(ctrl_frame, text="Az (°):").pack(anchor=tk.W, padx=5, pady=2)
        self.manual_az_var = tk.StringVar(value="0.0")
        ttk.Entry(ctrl_frame, textvariable=self.manual_az_var).pack(fill=tk.X, padx=5, pady=1)

        ttk.Label(ctrl_frame, text="El (°):").pack(anchor=tk.W, padx=5, pady=2)
        self.manual_el_var = tk.StringVar(value="0.0")
        ttk.Entry(ctrl_frame, textvariable=self.manual_el_var).pack(fill=tk.X, padx=5, pady=1)

        btn_ctrl = ttk.Frame(ctrl_frame)
        btn_ctrl.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(btn_ctrl, text="Apuntar", command=self._manual_point).pack(
            side=tk.LEFT, expand=True, padx=2)
        ttk.Button(btn_ctrl, text="Homing", command=self._homing).pack(
            side=tk.LEFT, expand=True, padx=2)

        # Panel estado
        state_frame = ttk.LabelFrame(right, text="Estado del sistema")
        state_frame.pack(fill=tk.X, pady=(0, 5))

        self.state_connected = ttk.Label(state_frame, text="Rotor: desconectado",
                                         font=("Courier", 9))
        self.state_connected.pack(anchor=tk.W, padx=5, pady=2)
        self.state_homed = ttk.Label(state_frame, text="Homing: --",
                                     font=("Courier", 9))
        self.state_homed.pack(anchor=tk.W, padx=5, pady=2)
        self.state_tracking = ttk.Label(state_frame, text="Seguimiento: detenido",
                                        font=("Courier", 9))
        self.state_tracking.pack(anchor=tk.W, padx=5, pady=2)

    def _build_bottom_panel(self):
        """Panel inferior: botones de inicio/parada y log."""
        bottom = ttk.Frame(self.root)
        bottom.pack(fill=tk.X, padx=10, pady=(5, 10))

        self.btn_track = ttk.Button(bottom, text="▶ Iniciar seguimiento",
                                    command=self._toggle_tracking)
        self.btn_track.pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(bottom, text="🔄 Actualizar pases",
                   command=self._update_passes).pack(side=tk.LEFT, padx=2)
        ttk.Button(bottom, text="🗑 Limpiar graficos",
                   command=self._clear_plots).pack(side=tk.LEFT, padx=2)

        # Log
        log_frame = ttk.LabelFrame(bottom, text="Log")
        log_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self.log_text = tk.Text(log_frame, height=3, width=40, font=("Courier", 8))
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.log_text.config(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # Satellite management
    # ------------------------------------------------------------------

    def _load_tle_file(self):
        """Abre un dialogo para cargar un fichero TLE."""
        path = filedialog.askopenfilename(
            title="Cargar fichero TLE",
            filetypes=[("TLE files", "*.tle *.txt"), ("All files", "*.*")],
        )
        if not path:
            return

        try:
            lib = TLELibrary.from_file(path)
            for name, tle in lib.satellites.items():
                self.tle_lib.add(tle)
                if self.tracker is None or self.tracker.name != name:
                    self._select_satellite(name)
            self._log(f"TLE cargado: {path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo cargar el TLE:\n{e}")

    def _load_demo_tles(self):
        """Carga los TLEs de ejemplo."""
        for name, tle in self.demo_sats.satellites.items():
            self.tle_lib.add(tle)
        self._update_sat_list()
        if not self.tracker and self.tle_lib.names():
            self._select_satellite(self.tle_lib.names()[0])
        self._log("TLEs demo cargados")

    def _manual_tle_input(self):
        """Abre un dialogo para introducir un TLE manualmente."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Introducir TLE")
        dialog.geometry("500x300")

        ttk.Label(dialog, text="Nombre:").pack(anchor=tk.W, padx=10, pady=(10, 2))
        name_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=name_var).pack(fill=tk.X, padx=10)

        ttk.Label(dialog, text="Linea 1:").pack(anchor=tk.W, padx=10, pady=(10, 2))
        l1_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=l1_var).pack(fill=tk.X, padx=10)

        ttk.Label(dialog, text="Linea 2:").pack(anchor=tk.W, padx=10, pady=(10, 2))
        l2_var = tk.StringVar()
        ttk.Entry(dialog, textvariable=l2_var).pack(fill=tk.X, padx=10)

        def on_ok():
            name = name_var.get().strip()
            l1 = l1_var.get().strip()
            l2 = l2_var.get().strip()
            if not name or not l1 or not l2:
                messagebox.showwarning("Advertencia", "Todos los campos son obligatorios.")
                return
            tle = TLE.from_lines(name, l1, l2)
            self.tle_lib.add(tle)
            self._update_sat_list()
            self._select_satellite(name)
            self._log(f"TLE manual añadido: {name}")
            dialog.destroy()

        ttk.Button(dialog, text="Aceptar", command=on_ok).pack(pady=10)

    def _select_satellite(self, name: str):
        """Selecciona un satelite y crea el tracker."""
        tle = self.tle_lib.get(name)
        if not tle:
            return

        self.current_tle = tle
        ts = load.timescale()
        sat = EarthSatellite(tle.line1, tle.line2, tle.name, ts)
        self.tracker = SkyfieldTracker(sat, self.observer, tle.line1, tle.line2)

        # Actualizar informacion
        self.info_type.set_value(self.tracker.satellite.orbit_type if hasattr(self.tracker.satellite, 'orbit_type') else "N/A")
        alt = tle.altitude_km
        self.info_alt.set_value(f"{alt:.0f} km" if alt else "N/A")
        period = tle.orbit_period_min
        self.info_period.set_value(f"{period:.1f} min" if period else "N/A")
        self.info_epoch.set_value(tle.epoch)

        # Actualizar lista
        self._update_sat_list()

        # Actualizar pases
        self._update_passes()

    def _update_sat_list(self):
        """Refresca la lista de satelites en el combobox."""
        names = self.tle_lib.names()
        self.sat_list["values"] = names
        if names and self.tracker:
            self.sat_list.set(self.tracker.name)

    def _on_satellite_selected(self, event=None):
        sel = self.sat_list.get()
        if sel:
            self._select_satellite(sel)

    # ------------------------------------------------------------------
    # Pass prediction
    # ------------------------------------------------------------------

    def _update_passes(self):
        """Actualiza la lista de proximos pases."""
        if not self.tracker:
            return

        try:
            passes = self.tracker.predict_passes(min_elevation_deg=10.0)
            # Limpiar treeview
            for item in self.passes_tree.get_children():
                self.passes_tree.delete(item)

            now = datetime.now(timezone.utc)
            for p in passes[:10]:  # max 10 pases
                aos_str = p.aos_time.strftime("%H:%M")
                los_str = p.los_time.strftime("%H:%M")
                max_el_str = f"{p.max_elevation_deg:.1f}°"
                dur_str = f"{p.duration_min:.0f} min"
                self.passes_tree.insert("", tk.END, values=(aos_str, max_el_str, dur_str, los_str))
            self._log(f"Pases actualizados: {len(passes)} encontrados")
        except Exception as e:
            self._log(f"Error al predecir pases: {e}")

    # ------------------------------------------------------------------
    # Tracking
    # ------------------------------------------------------------------

    def _toggle_tracking(self):
        """Inicia o detiene el seguimiento."""
        if self.is_tracking:
            self._stop_tracking()
        else:
            self._start_tracking()

    def _start_tracking(self):
        if not self.tracker:
            messagebox.showwarning("Advertencia", "Selecciona un satelite primero.")
            return

        self.is_tracking = True
        self._stop_event.clear()
        self.btn_track.config(text="⏹ Detener seguimiento")
        self.state_tracking.config(text="Seguimiento: activo", foreground="green")
        self._log(f"Iniciando seguimiento de {self.tracker.name}")

        self.track_thread = threading.Thread(target=self._track_loop, daemon=True)
        self.track_thread.start()

    def _stop_tracking(self):
        self.is_tracking = False
        self._stop_event.set()
        self.btn_track.config(text="▶ Iniciar seguimiento")
        self.state_tracking.config(text="Seguimiento: detenido")
        self._log("Seguimiento detenido")

    def _track_loop(self):
        """Bucle de seguimiento en hilo separado."""
        interval = DEFAULT_TRACK_INTERVAL
        start_time = time.monotonic()
        t0_mono = start_time

        while not self._stop_event.is_set():
            if not self.tracker:
                break

            try:
                pos = self.tracker.current_position()

                # Actualizar datos
                elapsed = time.monotonic() - t0_mono
                self.az_history.append(elapsed)
                self.el_history.append(pos.el_deg)
                self.dist_history.append(pos.distance_km)
                self.time_history.append(pos.timestamp)

                # Actualizar UI (desde el hilo principal)
                self.root.after(0, self._update_tracking_display, pos)

                # Actualizar graficos
                self.root.after(0, self._update_plots, elapsed, pos)

                # Actualizar SDR info
                if self.sdr_freq_hz > 0:
                    doppler = self.tracker.doppler_shift_hz(self.sdr_freq_hz)
                    corrected = self.tracker.doppler_correction_hz(self.sdr_freq_hz)
                    self.root.after(0, self._update_sdr_display, doppler, corrected)

                # Enviar al rotor si hay conexion
                if self.client and self.client.state.connected and pos.visible:
                    self.root.after(0, self._send_to_rotor, pos.az_deg, pos.el_deg)

                # Esperar intervalo
                self._stop_event.wait(interval)

            except Exception as e:
                self.root.after(0, lambda msg=f"Error en tracking: {e}": self._log(msg))
                self._stop_event.wait(5)

    def _update_tracking_display(self, pos: SatellitePosition):
        """Actualiza los labels de posicion (se llama desde el hilo principal)."""
        self.pos_az.config(text=f"Az: {pos.az_deg:7.2f}°")
        self.pos_el.config(text=f"El: {pos.el_deg:7.2f}°")
        self.pos_dist.config(text=f"Dist: {pos.distance_km:8.1f} km")

        status_color = "green" if pos.visible else "red"
        self.pos_visible.config(
            text=f"Visible: {'SI' if pos.visible else 'NO'}",
            foreground=status_color,
        )

    def _update_plots(self, elapsed: float, pos: SatellitePosition):
        """Actualiza los graficos (se llama desde el hilo principal)."""
        if pos.visible:
            self.plot_az.update(elapsed, pos.az_deg)
            self.plot_el.update(elapsed, pos.el_deg)

    def _update_sdr_display(self, doppler_hz: float, corrected_hz: float):
        """Actualiza la informacion del SDR (se llama desde el hilo principal)."""
        shift_str = f"{doppler_hz:+.2f} Hz"
        self.sdr_doppler.config(text=f"Doppler: {shift_str}")

        corrected_mhz = corrected_hz / 1e6
        self.sdr_corrected.config(text=f"Corregida: {corrected_mhz:.3f} MHz")

    def _send_to_rotor(self, az: float, el: float):
        """Envia posicion al rotor (se llama desde el hilo principal)."""
        if not self.client or not self.client.state.connected:
            return
        try:
            self.client.set_pos(az, el)
        except Exception:
            pass

    def _clear_plots(self):
        """Limpia los graficos."""
        self.plot_az.clear()
        self.plot_el.clear()
        self.az_history.clear()
        self.el_history.clear()
        self.dist_history.clear()
        self.time_history.clear()
        self._log("Graficos limpiados")

    # ------------------------------------------------------------------
    # Manual control
    # ------------------------------------------------------------------

    def _manual_point(self):
        """Apunta la antena a la posicion manual especificada."""
        try:
            az = float(self.manual_az_var.get())
            el = float(self.manual_el_var.get())
        except ValueError:
            messagebox.showwarning("Advertencia", "Valores Az/El no validos.")
            return

        # Validar rangos
        if not (0 <= az <= 360):
            messagebox.showwarning("Advertencia", f"Azimut fuera de rango [0, 360]: {az}")
            return
        if not (0 <= el <= 90):
            messagebox.showwarning("Advertencia", f"Elevacion fuera de rango [0, 90]: {el}")
            return

        # Enviar al rotor
        if self.client and self.client.state.connected:
            ok = self.client.set_pos(az, el)
            if not ok:
                messagebox.showerror("Error", f"Fallo al enviar al rotor: {self.client.state.error}")
                return
            self._log(f"Manual: Az={az:.1f}° El={el:.1f}° -> OK")
        else:
            # Modo demo: actualizar estado local
            self.rotor.az = az
            self.rotor.el = el
            self._log(f"Manual (demo): Az={az:.1f}° El={el:.1f}°")

        # Actualizar display
        self._update_rotor_state()

    def _homing(self):
        """Inicia la secuencia de homing."""
        if self.client and self.client.state.connected:
            self._log("Homing iniciado... (requiere firmware con soporte)")
            # El firmware maneja el homing por serie; el bridge lo traduce
        else:
            # Modo demo: simular homing
            self.rotor.az = 0.0
            self.rotor.el = 0.0
            self.rotor.homed = True
            self._log("Homing (demo): Az=0° El=0°")
            self.manual_az_var.set("0.0")
            self.manual_el_var.set("0.0")
        self._update_rotor_state()

    def _update_rotor_state(self):
        """Actualiza los labels de estado del rotor."""
        state = self.rotor.get_state() if hasattr(self.rotor, 'get_state') else None
        if state:
            self.state_homed.config(text=f"Homing: {'SI' if state.homed else 'NO'}")
        if self.client:
            connected_str = "conectado" if self.client.state.connected else "desconectado"
            self.state_connected.config(text=f"Rotor: {connected_str}")
        else:
            self.state_connected.config(text="Rotor: modo demo")

    def _apply_sdr_freq(self):
        """Aplica la frecuencia del SDR desde el campo de entrada."""
        try:
            freq = float(self.sdr_freq_var.get())
            self.sdr_freq_hz = freq
            self._log(f"Frecuencia SDR aplicada: {freq / 1e6:.3f} MHz")
        except ValueError:
            messagebox.showwarning("Advertencia", "Frecuencia no valida.")

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------

    def _log(self, message: str):
        """Añade un mensaje al log (llamar desde el hilo principal)."""
        ts = datetime.now().strftime("%H:%M:%S")
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{ts}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)


# ----------------------------------------------------------------------
# Argument parsing
# ----------------------------------------------------------------------

def parse_args():
    import argparse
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
    return p.parse_args()


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------

def main():
    args = parse_args()

    root = tk.Tk()

    # Estilo ttk
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TLabel", font=("Segoe UI", 9))
    style.configure("TButton", padding=5)
    style.configure("TEntry", padding=3)

    app = SatelliteGroundStationGUI(root, args)

    # Actualizar estado del rotor
    app._update_rotor_state()

    # Prediccion inicial de pases
    app._update_passes()

    root.mainloop()


if __name__ == "__main__":
    main()
