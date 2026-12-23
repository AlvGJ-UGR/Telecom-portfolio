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

# --- Deteccion de fuentes del sistema ---

def _best_font(candidates: list[str], fallback: str) -> str:
    """Devuelve la primera fuente de `candidates` disponible en el sistema."""
    try:
        import tkinter.font as tkfont
        try:
            available = set(tkfont.families())
        except RuntimeError:
            # Aun no hay root window (importacion previa a main): crear uno
            # temporal oculto solo para consultar las fuentes del sistema.
            _tmp = tk.Tk()
            _tmp.withdraw()
            available = set(tkfont.families())
            _tmp.destroy()
    except Exception:
        return fallback
    for fam in candidates:
        if fam in available:
            return fam
    return fallback


# Fuente de interfaz (prioridad: Cantarell > Fira Sans > Ubuntu > Segoe UI)
UI_FONT = _best_font(
    ["Cantarell", "Fira Sans", "Ubuntu", "Segoe UI", "DejaVu Sans"],
    "TkDefaultFont",
)
# Fuente monoespaciada para valores numericos y logs
MONO_FONT = _best_font(
    ["JetBrains Mono Nerd Font Mono", "JetBrains Mono", "Fira Code",
     "DejaVu Sans Mono", "Consolas", "Courier New"],
    "Courier",
)


# --- Tema visual ---
COLOR_BG = "#1e1e1e"           # Fondo oscuro principal
COLOR_BG_LIGHT = "#2d2d30"     # Fondo claro para frames
COLOR_BG_HOVER = "#3e3e42"     # Hover para botones
COLOR_FG = "#e8e8e8"           # Texto principal
COLOR_FG_MUTED = "#a0a0a0"     # Texto secundario
COLOR_ACCENT = "#0078d4"       # Azul de acento (Windows-style)
COLOR_ACCENT_HOVER = "#1a8ae8" # Hover del acento
COLOR_SUCCESS = "#13a10e"       # Verde para activo/conectado
COLOR_ERROR = "#d13438"         # Rojo para error/desconectado
COLOR_WARNING = "#f7630c"       # Naranja para advertencias
COLOR_PLOT_BG = "#252526"      # Fondo de graficos
COLOR_PLOT_FG = "#cccccc"      # Lineas de grafico


# --- Widget auxiliar: etiqueta con formato ---

class InfoLabel(ttk.Frame):
    """Marco con etiqueta + valor, estilo consistente."""

    def __init__(self, parent, label_text, value="", font_value=(MONO_FONT, 14, "bold")):
        super().__init__(parent)
        ttk.Label(self, text=label_text, font=(UI_FONT, 9),
                  foreground=COLOR_FG_MUTED).pack(side=tk.LEFT)
        self._value_label = ttk.Label(self, text=value, font=font_value,
                                        foreground=COLOR_ACCENT)
        self._value_label.pack(side=tk.LEFT, padx=(10, 0))

    def set_value(self, value: str):
        """Actualiza el valor mostrado."""
        self._value_label.config(text=value)


# --- Widget: indicador de estado (circulo de color) ---

class StatusIndicator(ttk.Frame):
    """Indicador visual de estado con circulo de color."""

    def __init__(self, parent, text="", color=COLOR_FG_MUTED, font=(UI_FONT, 9),
                 bg=COLOR_BG):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, width=12, height=12, highlightthickness=0,
                                bg=bg)
        self.canvas.pack(side=tk.LEFT, padx=(0, 5))
        self._circle = self.canvas.create_oval(2, 2, 10, 10, fill=color, outline="")
        self._label = ttk.Label(self, text=text, font=font, foreground=COLOR_FG)
        self._label.pack(side=tk.LEFT)

    def set_color(self, color: str):
        """Cambia el color del indicador."""
        self.canvas.itemconfig(self._circle, fill=color)

    def set_text(self, text: str):
        """Cambia el texto del indicador."""
        self._label.config(text=text)


# --- Widget: grafico embebido ---

class TrackingPlot:
    """Grafico matplotlib embebido para visualizacion en tiempo real."""

    def __init__(self, parent, title: str, x_label: str, y_label: str,
                 y_min: Optional[float] = None, y_max: Optional[float] = None,
                 line_color: str = "#0078d4"):
        self.figure = Figure(figsize=(5, 3), dpi=100, facecolor=COLOR_PLOT_BG)
        self.ax = self.figure.add_subplot(111)
        self.ax.set_facecolor(COLOR_PLOT_BG)
        self.ax.set_title(title, fontsize=10, color=COLOR_FG, fontweight="bold")
        self.ax.set_xlabel(x_label, fontsize=8, color=COLOR_FG_MUTED)
        self.ax.set_ylabel(y_label, fontsize=8, color=COLOR_FG_MUTED)
        self.ax.grid(True, alpha=0.2, color=COLOR_FG_MUTED, linestyle="--", linewidth=0.5)
        self.ax.tick_params(colors=COLOR_FG_MUTED, labelsize=7)

        # Spines (bordes del grafico)
        for spine in self.ax.spines.values():
            spine.set_color(COLOR_FG_MUTED)
            spine.set_linewidth(0.5)

        if y_min is not None and y_max is not None:
            self.ax.set_ylim(y_min, y_max)

        self.x_data = []
        self.y_data = []
        self.line, = self.ax.plot([], [], color=line_color, linewidth=1.5, label="Signal")
        # Relleno de area bajo la curva (aspecto moderno)
        self._fill = self.ax.fill_between([], [], alpha=0.12, color=line_color,
                                          linewidth=0)
        legend = self.ax.legend(fontsize=7, loc="upper right", facecolor=COLOR_PLOT_BG,
                                edgecolor="none", labelcolor=COLOR_FG, framealpha=1.0)

        # Canvas Tkinter
        self.canvas = FigureCanvasTkAgg(self.figure, master=parent)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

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
            self._fill.set_data(self.x_data, self.y_data)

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
        self._fill.set_data([], [])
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
        self.root.geometry("1280x850")
        self.root.configure(bg=COLOR_BG)
        self._center_window()

        # Cierre limpio: detener hilo de tracking antes de destruir
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Configurar estilo ttk para tema oscuro
        self._setup_styles()

        # === Panel superior: control de satelite ===
        self._build_satellite_panel()

        # === Panel central: tracking + pases ===
        self._build_center_panel()

        # === Panel inferior: control manual + estado ===
        self._build_bottom_panel()

    def _center_window(self):
        """Centra la ventana en la pantalla."""
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        # geometry ya establecida; usar size solicitado
        w = 1280
        h = 850
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _on_close(self):
        """Cierre limpio: detiene el tracking y destruye la ventana."""
        self._stop_event.set()
        if self.track_thread and self.track_thread.is_alive():
            self.track_thread.join(timeout=2.0)
        self.root.destroy()

    def _setup_styles(self):
        """Configura los estilos ttk para el tema oscuro."""
        style = ttk.Style()
        style.theme_use("clam")

        # Frames
        style.configure("TFrame", background=COLOR_BG)
        style.configure("Light.TFrame", background=COLOR_BG_LIGHT)

        # Labels
        style.configure("TLabel", background=COLOR_BG, foreground=COLOR_FG, font=(UI_FONT, 9))
        style.configure("Muted.TLabel", background=COLOR_BG, foreground=COLOR_FG_MUTED)
        style.configure("Title.TLabel", background=COLOR_BG, foreground=COLOR_FG,
                        font=(UI_FONT, 11, "bold"))
        style.configure("Value.TLabel", background=COLOR_BG, foreground=COLOR_ACCENT,
                        font=(MONO_FONT, 12, "bold"))

        # Botones
        style.configure("TButton", background=COLOR_BG_LIGHT, foreground=COLOR_FG,
                        font=(UI_FONT, 9), padding=(12, 6), borderwidth=0)
        style.map("TButton",
                  background=[("active", COLOR_BG_HOVER), ("pressed", COLOR_ACCENT)],
                  foreground=[("pressed", "white")])

        # Boton de acento (para acciones principales)
        style.configure("Accent.TButton", background=COLOR_ACCENT, foreground="white",
                        font=(UI_FONT, 9, "bold"), padding=(16, 8))
        style.map("Accent.TButton",
                  background=[("active", COLOR_ACCENT_HOVER), ("pressed", "#005a9e")])

        # Boton de peligro (para detener)
        style.configure("Danger.TButton", background=COLOR_ERROR, foreground="white",
                        font=(UI_FONT, 9, "bold"), padding=(16, 8))
        style.map("Danger.TButton",
                  background=[("active", "#e04040"), ("pressed", "#a02020")])

        # Entry
        style.configure("TEntry", fieldbackground=COLOR_BG_LIGHT, foreground=COLOR_FG,
                        insertcolor=COLOR_FG, borderwidth=1, relief="solid", padding=5)

        # Combobox
        style.configure("TCombobox", fieldbackground=COLOR_BG_LIGHT, foreground=COLOR_FG,
                        background=COLOR_BG_LIGHT, borderwidth=1)
        style.map("TCombobox",
                  fieldbackground=[("readonly", COLOR_BG_LIGHT)],
                  foreground=[("readonly", COLOR_FG)])

        # LabelFrame
        style.configure("TLabelframe", background=COLOR_BG, foreground=COLOR_FG,
                        bordercolor=COLOR_BG_HOVER)
        style.configure("TLabelframe.Label", background=COLOR_BG, foreground=COLOR_ACCENT,
                        font=(UI_FONT, 9, "bold"))

        # Separator
        style.configure("TSeparator", background=COLOR_BG_HOVER)

        # Treeview
        style.configure("Treeview", background=COLOR_BG_LIGHT, foreground=COLOR_FG,
                        fieldbackground=COLOR_BG_LIGHT, borderwidth=0, font=(UI_FONT, 9),
                        rowheight=24)
        style.configure("Treeview.Heading", background=COLOR_BG_HOVER, foreground=COLOR_FG,
                        font=(UI_FONT, 9, "bold"), relief="flat", padding=(6, 4))
        style.map("Treeview",
                  background=[("selected", COLOR_ACCENT)],
                  foreground=[("selected", "white")])

        # Lista desplegable del combobox (Tk clásico: via option_add)
        mono_ui = f"{{{UI_FONT} 10}}"
        for campo, valor in [
            ("background", COLOR_BG_LIGHT), ("foreground", COLOR_FG),
            ("selectBackground", COLOR_ACCENT), ("selectForeground", "white"),
            ("font", mono_ui), ("borderWidth", 0), ("highlightThickness", 0),
        ]:
            self.root.option_add(f"*TCombobox*Listbox*.{campo}", valor)

        # Spinbox
        style.configure("TSpinbox", fieldbackground=COLOR_BG_LIGHT, foreground=COLOR_FG,
                        arrowcolor=COLOR_FG, borderwidth=1, padding=3)

        # Scrollbar
        style.configure("Vertical.TScrollbar", background=COLOR_BG_HOVER,
                        troughcolor=COLOR_BG_LIGHT, borderwidth=0,
                        arrowcolor=COLOR_FG_MUTED)
        style.configure("Horizontal.TScrollbar", background=COLOR_BG_HOVER,
                        troughcolor=COLOR_BG_LIGHT, borderwidth=0,
                        arrowcolor=COLOR_FG_MUTED)
        style.map("Vertical.TScrollbar", background=[("active", COLOR_ACCENT)])
        style.map("Horizontal.TScrollbar", background=[("active", COLOR_ACCENT)])

        # Matplotlib: tema oscuro coherente con la GUI
        import matplotlib as _mpl
        _mpl.rcParams.update({
            "text.color": COLOR_PLOT_FG,
            "axes.labelcolor": COLOR_FG_MUTED,
            "xtick.color": COLOR_FG_MUTED,
            "ytick.color": COLOR_FG_MUTED,
            "axes.edgecolor": COLOR_FG_MUTED,
            "figure.facecolor": COLOR_PLOT_BG,
            "savefig.facecolor": COLOR_PLOT_BG,
        })

    def _build_satellite_panel(self):
        """Panel superior: seleccion de satelite, carga TLE, controles."""
        frame = ttk.Frame(self.root)
        frame.pack(fill=tk.X, padx=15, pady=(15, 5))

        # Titulo del panel
        ttk.Label(frame, text="🛰️  SATÉLITE", style="Title.TLabel").pack(side=tk.LEFT, padx=(0, 15))

        # Lista de satelites
        self.sat_list = ttk.Combobox(frame, width=30, state="readonly", font=(UI_FONT, 10))
        self.sat_list.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 15))
        self.sat_list.bind("<<ComboboxSelected>>", self._on_satellite_selected)

        # Botones de carga
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="📂 Cargar TLE",
                   command=self._load_tle_file).pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="📊 Demo",
                   command=self._load_demo_tles).pack(side=tk.LEFT, padx=3)
        ttk.Button(btn_frame, text="✏️ Manual",
                   command=self._manual_tle_input).pack(side=tk.LEFT, padx=3)

        # Separador visual
        ttk.Separator(self.root, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=15, pady=5)

        # Informacion del satelite (fila de indicadores)
        info_frame = ttk.Frame(self.root)
        info_frame.pack(fill=tk.X, padx=15, pady=5)

        self.info_type = InfoLabel(info_frame, "TIPO ÓRBITA:")
        self.info_type.pack(side=tk.LEFT, padx=(0, 25))
        self.info_alt = InfoLabel(info_frame, "ALTITUD:")
        self.info_alt.pack(side=tk.LEFT, padx=(0, 25))
        self.info_period = InfoLabel(info_frame, "PERIODO:")
        self.info_period.pack(side=tk.LEFT, padx=(0, 25))
        self.info_epoch = InfoLabel(info_frame, "EPOCH:")
        self.info_epoch.pack(side=tk.LEFT, padx=(0, 25))

    def _build_center_panel(self):
        """Panel central: datos de tracking, pases, graficos."""
        center = ttk.Frame(self.root)
        center.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Columna izquierda: datos de posicion + pases
        left = ttk.Frame(center)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # Datos de posicion actual (tarjeta grande)
        pos_frame = ttk.LabelFrame(left, text="  📍 POSICIÓN ACTUAL  ")
        pos_frame.pack(fill=tk.X, pady=(0, 8))

        pos_grid = ttk.Frame(pos_frame)
        pos_grid.pack(fill=tk.X, padx=10, pady=8)

        self.pos_az = ttk.Label(pos_grid, text="Az: ---.-°", style="Value.TLabel",
                                font=(MONO_FONT, 16, "bold"))
        self.pos_az.pack(side=tk.LEFT, padx=(0, 30))
        self.pos_el = ttk.Label(pos_grid, text="El: ---.-°", style="Value.TLabel",
                                font=(MONO_FONT, 16, "bold"))
        self.pos_el.pack(side=tk.LEFT, padx=(0, 30))
        self.pos_dist = ttk.Label(pos_grid, text="Dist: ---- km", style="Value.TLabel",
                                  font=(MONO_FONT, 16, "bold"))
        self.pos_dist.pack(side=tk.LEFT, padx=(0, 30))

        # Indicador de visibilidad
        self.pos_visible = StatusIndicator(pos_grid, text="NO VISIBLE",
                                            color=COLOR_ERROR)
        self.pos_visible.pack(side=tk.RIGHT, padx=10)

        # Prediccion de pases
        passes_frame = ttk.LabelFrame(left, text="  📅 PRÓXIMOS PASES  ")
        passes_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        # Treeview para pases
        cols = ("Hora AOS", "El Máx", "Duración", "Hora LOS")
        self.passes_tree = ttk.Treeview(passes_frame, columns=cols, show="headings", height=5)
        for col in cols:
            self.passes_tree.heading(col, text=col)
            self.passes_tree.column(col, width=110, anchor=tk.CENTER)
        scrollbar = ttk.Scrollbar(passes_frame, orient=tk.VERTICAL, command=self.passes_tree.yview)
        self.passes_tree.configure(yscrollcommand=scrollbar.set)
        self.passes_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0), pady=5)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 5), pady=5)

        # Graficos (fila horizontal)
        plots_frame = ttk.Frame(left)
        plots_frame.pack(fill=tk.BOTH, expand=True)
        plots_frame.columnconfigure(0, weight=1)
        plots_frame.columnconfigure(1, weight=1)

        az_plot_frame = ttk.Frame(plots_frame)
        az_plot_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.plot_az = TrackingPlot(az_plot_frame, "Azimut (°)", "Tiempo (s)", "Az (°)",
                                     -10, 110, line_color="#0078d4")

        el_plot_frame = ttk.Frame(plots_frame)
        el_plot_frame.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.plot_el = TrackingPlot(el_plot_frame, "Elevación (°)", "Tiempo (s)", "El (°)",
                                     -10, 100, line_color="#49c4cc")

        # Columna derecha: SDR + control manual + estado
        right = ttk.Frame(center, width=280)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))
        right.pack_propagate(False)

        # Panel SDR
        sdr_frame = ttk.LabelFrame(right, text="  📻 SDR  ")
        sdr_frame.pack(fill=tk.X, pady=(0, 8))

        freq_grid = ttk.Frame(sdr_frame)
        freq_grid.pack(fill=tk.X, padx=8, pady=5)

        ttk.Label(freq_grid, text="Frecuencia (Hz):", style="Muted.TLabel").pack(anchor=tk.W)
        self.sdr_freq_var = tk.StringVar(value=str(int(DEFAULT_SDR_FREQ_HZ)))
        freq_entry = ttk.Entry(freq_grid, textvariable=self.sdr_freq_var, font=(MONO_FONT, 10))
        freq_entry.pack(fill=tk.X, pady=(2, 5))

        ttk.Button(freq_grid, text="Aplicar frecuencia",
                   command=self._apply_sdr_freq, style="Accent.TButton").pack(fill=tk.X, pady=2)

        # Separador
        ttk.Separator(sdr_frame, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=5, pady=5)

        doppler_grid = ttk.Frame(sdr_frame)
        doppler_grid.pack(fill=tk.X, padx=8, pady=5)

        self.sdr_doppler = ttk.Label(doppler_grid, text="Doppler: ---.- Hz",
                                       font=(MONO_FONT, 10), foreground=COLOR_WARNING)
        self.sdr_doppler.pack(anchor=tk.W, pady=1)
        self.sdr_corrected = ttk.Label(doppler_grid, text="Corregida: ---.--- MHz",
                                        font=(MONO_FONT, 10), foreground=COLOR_SUCCESS)
        self.sdr_corrected.pack(anchor=tk.W, pady=1)

        # Panel control manual
        ctrl_frame = ttk.LabelFrame(right, text="  🎮 CONTROL MANUAL  ")
        ctrl_frame.pack(fill=tk.X, pady=(0, 8))

        ctrl_grid = ttk.Frame(ctrl_frame)
        ctrl_grid.pack(fill=tk.X, padx=8, pady=5)

        ttk.Label(ctrl_grid, text="Azimut (°):", style="Muted.TLabel").grid(
            row=0, column=0, sticky=tk.W, pady=2)
        self.manual_az_var = tk.StringVar(value="0.0")
        ttk.Entry(ctrl_grid, textvariable=self.manual_az_var, font=(MONO_FONT, 10),
                  width=10).grid(row=0, column=1, sticky=tk.E, padx=(10, 0), pady=2)

        ttk.Label(ctrl_grid, text="Elevación (°):", style="Muted.TLabel").grid(
            row=1, column=0, sticky=tk.W, pady=2)
        self.manual_el_var = tk.StringVar(value="0.0")
        ttk.Entry(ctrl_grid, textvariable=self.manual_el_var, font=(MONO_FONT, 10),
                  width=10).grid(row=1, column=1, sticky=tk.E, padx=(10, 0), pady=2)

        btn_ctrl = ttk.Frame(ctrl_frame)
        btn_ctrl.pack(fill=tk.X, padx=8, pady=8)
        ttk.Button(btn_ctrl, text="🎯 Apuntar", command=self._manual_point).pack(
            side=tk.LEFT, expand=True, padx=(0, 4))
        ttk.Button(btn_ctrl, text="🏠 Homing", command=self._homing).pack(
            side=tk.LEFT, expand=True, padx=(4, 0))

        # Panel estado del sistema
        state_frame = ttk.LabelFrame(right, text="  📊 ESTADO  ")
        state_frame.pack(fill=tk.X, pady=(0, 8))

        state_grid = ttk.Frame(state_frame)
        state_grid.pack(fill=tk.X, padx=8, pady=8)

        self.state_connected = StatusIndicator(state_grid, text="Rotor: demo",
                                                color=COLOR_FG_MUTED)
        self.state_connected.pack(anchor=tk.W, pady=3)

        self.state_homed = StatusIndicator(state_grid, text="Homing: NO",
                                            color=COLOR_ERROR)
        self.state_homed.pack(anchor=tk.W, pady=3)

        self.state_tracking = StatusIndicator(state_grid, text="Tracking: detenido",
                                               color=COLOR_ERROR)
        self.state_tracking.pack(anchor=tk.W, pady=3)


    def _build_bottom_panel(self):
        """Panel inferior: botones de inicio/parada y log."""
        bottom = ttk.Frame(self.root)
        bottom.pack(fill=tk.X, padx=15, pady=(5, 15))

        # Boton principal de tracking
        self.btn_track = ttk.Button(bottom, text="▶  INICIAR SEGUIMIENTO",
                                     command=self._toggle_tracking, style="Accent.TButton")
        self.btn_track.pack(side=tk.LEFT, padx=(0, 15))

        ttk.Button(bottom, text="🔄 Actualizar pases",
                   command=self._update_passes).pack(side=tk.LEFT, padx=3)
        ttk.Button(bottom, text="🗑 Limpiar graficos",
                   command=self._clear_plots).pack(side=tk.LEFT, padx=3)

        # Log (mas ancho y con borde)
        log_frame = ttk.LabelFrame(bottom, text="  📝 REGISTRO  ")
        log_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(15, 0))
        
        log_container = ttk.Frame(log_frame)
        log_container.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.log_text = tk.Text(log_container, height=4, font=(MONO_FONT, 9),
                                bg=COLOR_BG_LIGHT, fg=COLOR_FG_MUTED,
                                insertbackground=COLOR_FG, relief=tk.FLAT,
                                borderwidth=0, highlightthickness=0,
                                selectbackground=COLOR_ACCENT,
                                selectforeground="white")
        self.log_text.pack(fill=tk.BOTH, expand=True)
        self.log_text.config(state=tk.DISABLED)
        # Colores por severidad en el log
        self.log_text.tag_configure("error", foreground=COLOR_ERROR)
        self.log_text.tag_configure("warning", foreground=COLOR_WARNING)
        self.log_text.tag_configure("success", foreground=COLOR_SUCCESS)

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
        dialog.configure(bg=COLOR_BG)
        dialog.transient(self.root)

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
        self.state_tracking.set_text("Seguimiento: activo")
        self.state_tracking.set_color(COLOR_SUCCESS)
        self._log(f"Iniciando seguimiento de {self.tracker.name}")

        self.track_thread = threading.Thread(target=self._track_loop, daemon=True)
        self.track_thread.start()

    def _stop_tracking(self):
        self.is_tracking = False
        self._stop_event.set()
        self.btn_track.config(text="▶ Iniciar seguimiento")
        self.state_tracking.set_text("Seguimiento: detenido")
        self.state_tracking.set_color(COLOR_FG_MUTED)
        self._log("Seguimiento detenido")

    def _track_loop(self):
        """Bucle de seguimiento en hilo separado.

        Todas las actualizaciones de UI se despachan al hilo principal via
        root.after(). Si la ventana se cierra durante el seguimiento, las
        llamadas a root.after() pueden fallar con RuntimeError: en ese caso
        el hilo termina limpiamente.
        """
        interval = DEFAULT_TRACK_INTERVAL
        start_time = time.monotonic()
        t0_mono = start_time

        def _post(func, *args):
            """Encola una funcion en el hilo principal; False si la ventana murio."""
            try:
                self.root.after(0, func, *args)
                return True
            except RuntimeError:
                return False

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
                if not _post(self._update_tracking_display, pos):
                    break
                if not _post(self._update_plots, elapsed, pos):
                    break

                # Actualizar SDR info
                if self.sdr_freq_hz > 0:
                    doppler = self.tracker.doppler_shift_hz(self.sdr_freq_hz)
                    corrected = self.tracker.doppler_correction_hz(self.sdr_freq_hz)
                    if not _post(self._update_sdr_display, doppler, corrected):
                        break

                # Enviar al rotor si hay conexion
                if self.client and self.client.state.connected and pos.visible:
                    if not _post(self._send_to_rotor, pos.az_deg, pos.el_deg):
                        break

                # Esperar intervalo
                self._stop_event.wait(interval)

            except Exception as e:
                # Registrar el error solo si la ventana sigue viva
                if not _post(lambda msg=f"Error en tracking: {e}": self._log(msg)):
                    break
                self._stop_event.wait(5)

    def _update_tracking_display(self, pos: SatellitePosition):
        """Actualiza los labels de posicion (se llama desde el hilo principal)."""
        self.pos_az.config(text=f"Az: {pos.az_deg:7.2f}°")
        self.pos_el.config(text=f"El: {pos.el_deg:7.2f}°")
        self.pos_dist.config(text=f"Dist: {pos.distance_km:8.1f} km")

        status_color = COLOR_SUCCESS if pos.visible else COLOR_ERROR
        self.pos_visible.set_text(f"Visible: {'SI' if pos.visible else 'NO'}")
        self.pos_visible.set_color(status_color)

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
            self.state_homed.set_text(f"Homing: {'SI' if state.homed else 'NO'}")
            self.state_homed.set_color(COLOR_SUCCESS if state.homed else COLOR_FG_MUTED)
        if self.client:
            connected_str = "conectado" if self.client.state.connected else "desconectado"
            self.state_connected.set_text(f"Rotor: {connected_str}")
            self.state_connected.set_color(COLOR_SUCCESS if self.client.state.connected else COLOR_ERROR)
        else:
            self.state_connected.set_text("Rotor: modo demo")
            self.state_connected.set_color(COLOR_FG_MUTED)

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
        # Tag de severidad segun el contenido del mensaje
        tag = ""
        low = message.lower()
        if "error" in low or "fallo" in low or "no se pudo" in low:
            tag = "error"
        elif "aviso" in low or "advertencia" in low:
            tag = "warning"
        elif "ok" in low or "conectado" in low:
            tag = "success"
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{ts}] {message}\n", tag or None)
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

    app = SatelliteGroundStationGUI(root, args)

    # Actualizar estado del rotor
    app._update_rotor_state()

    # Prediccion inicial de pases
    app._update_passes()

    root.mainloop()


if __name__ == "__main__":
    main()
