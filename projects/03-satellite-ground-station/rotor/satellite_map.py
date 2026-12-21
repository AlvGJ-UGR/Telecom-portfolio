#!/usr/bin/env python3
"""
satellite_map.py
Visualizacion de trayectoria de satelite sobre mapa con cobertura de estacion.

Proyecto 03 - Estacion terrena de satelites
Portfolio de Ingenieria de Telecomunicaciones

Plotea la pista terrestre (ground track) de un satelite, el circulo de
cobertura de la estacion (horizonte radioelectrico), y los pases visibles.

Uso:
    python3 satellite_map.py --tle-file iss.tle --lat 40.4168 --lon -3.7038
    python3 satellite_map.py --demo --output track.png
    python3 satellite_map.py --demo --interactive --output track.html
    python3 satellite_map.py --tle-file iss.tle --lat 40.4168 --lon -3.7038 \
        --duration 7200 --output track.png

Requisitos:
    numpy, scipy (siempre)
    matplotlib (para PNG)
    folium (opcional, para HTML interactivo)
    skyfield (opcional, para TLE real; sinon usa demo)
"""
import argparse
import math
import sys
from pathlib import Path
from datetime import datetime, timedelta

import numpy as np


EARTH_RADIUS_KM = 6371.0
SPEED_OF_LIGHT = 299792.458  # km/s


def parse_args():
    p = argparse.ArgumentParser(
        description="Visualizacion de trayectoria de satelite sobre mapa",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Formatos de salida:
  .png  → matplotlib (siempre disponible)
  .html → folium interactivo (requiere folium)

Si no se indica --tle-file, se genera un demo con orbita LEO simulada.

Opciones de visualizacion:
  --duration  Duracion en segundos (default: 7200 = 2 horas)
  --n-samples Numero de muestras en la orbita (default: 500)
  --range-km  Rango de visualizacion en km (default: 300)
  --coverage  Radio de cobertura de la estacion en km (default: 200)
""",
    )
    p.add_argument("--tle-file", type=str, default=None,
                   help="Ruta al archivo TLE de dos lineas")
    p.add_argument("--tle-line1", type=str, default=None,
                   help="Linea 1 del TLE (alternativa a --tle-file)")
    p.add_argument("--tle-line2", type=str, default=None,
                   help="Linea 2 del TLE (alternativa a --tle-file)")
    p.add_argument("--lat", type=float, default=40.4168,
                   help="Latitud de la estacion (default: 40.4168, Madrid)")
    p.add_argument("--lon", type=float, default=-3.7038,
                   help="Longitud de la estacion (default: -3.7038, Madrid)")
    p.add_argument("--elevation-m", type=float, default=650,
                   help="Altitud de la antena en metros (default: 650)")
    p.add_argument("--demo", action="store_true",
                   help="Modo demo: orbita LEO simulada")
    p.add_argument("--output", type=str, default=None,
                   help="Ruta de salida (PNG o HTML)")
    p.add_argument("--interactive", action="store_true",
                   help="Forzar salida HTML con folium")
    p.add_argument("--duration", type=float, default=7200,
                   help="Duracion de la simulacion en segundos (default: 7200)")
    p.add_argument("--n-samples", type=int, default=500,
                   help="Numero de muestras en la orbita (default: 500)")
    p.add_argument("--range-km", type=float, default=300,
                   help="Rango de visualizacion en km (default: 300)")
    p.add_argument("--coverage", type=float, default=200,
                   help="Radio de cobertura de la estacion en km (default: 200)")
    p.add_argument("--style", type=str, default="default",
                   choices=["default", "satellite", "terrain"],
                   help="Estilo de mapa (default: default)")
    return p.parse_args()


def load_tle(tle_file=None, line1=None, line2=None):
    """Carga datos TLE desde archivo o strings."""
    if tle_file:
        path = Path(tle_file)
        if not path.exists():
            print(f"[ERROR] TLE no encontrado: {tle_file}")
            sys.exit(1)
        lines = path.read_text().strip().split("\n")
        if len(lines) < 3:
            print("[ERROR] TLE necesita 3 lineas: nombre, linea1, linea2")
            sys.exit(1)
        return lines[1].strip(), lines[2].strip()
    elif line1 and line2:
        return line1, line2
    else:
        return None, None


def generate_demo_orbit(n_samples, duration_s, inc=51.6, raan=100, arg_perigee=45,
                        ecc=0.001, period_s=5545):
    """Genera datos demo de orbita LEO (ISS-like).

    Devuelve arrays de (lat, lon, alt_km, time_s) para cada muestra.
    """
    # Parametros orbitales
    # μ = GM_earth = 3.986004418e5 km^3/s^2
    MU_EARTH = 3.986004418e5
    a = (MU_EARTH * period_s ** 2 / (4 * math.pi ** 2)) ** (1/3)
    # a en km, alt = a - R_earth
    alt_km = a - EARTH_RADIUS_KM

    times = np.linspace(0, duration_s, n_samples)
    lats = []
    lons = []
    alts = []

    for t in times:
        # Movimiento along the orbit (simplified)
        mean_anomaly = 2 * math.pi * t / period_s
        arg_lat = arg_perigee + mean_anomaly

        # Latitude from orbital inclination
        lat = math.asin(math.sin(math.radians(inc)) * math.sin(arg_lat))
        lat = math.degrees(lat)

        # Longitude (simplified, ignores Earth rotation for demo)
        # Real calculation would need Earth rotation rate
        lon_base = raan + math.degrees(math.atan2(
            math.cos(math.radians(inc)) * math.sin(arg_lat),
            math.cos(arg_lat)
        ))
        lon = lon_base % 360
        if lon > 180:
            lon -= 360

        alt = alt_km  # altitude above Earth surface

        lats.append(lat)
        lons.append(lon)
        alts.append(alt)

    return np.array(lats), np.array(lons), np.array(alts), times


def compute_coverage_radius(station_lat, station_lon, station_alt_m, min_elevation_deg=0):
    """Calcula el radio de cobertura de la estacion (horizonte radioelectrico).

    Args:
        station_lat: Latitud de la estacion (grados)
        station_lon: Longitud de la estacion (grados)
        station_alt_m: Altitud de la estacion (metros)
        min_elevation_deg: Elevacion minima de seguimiento (grados)

    Returns:
        Radio de cobertura en km
    """
    station_alt_km = station_alt_m / 1000.0

    # Horizonte geometrico: d = sqrt(2 * R * h)
    geo_horizon = math.sqrt(2 * EARTH_RADIUS_KM * station_alt_km)

    # Correccion por elevacion minima (si el satelite debe estar al menos
    # a X grados sobre el horizonte, el radio se reduce)
    if min_elevation_deg > 0:
        # Formula simplificada: el radio se reduce proporcionalmente
        # a la elevacion minima requerida
        elevation_rad = math.radians(min_elevation_deg)
        # Radio de cobertura con elevacion minima
        # d = R * arccos(R / (R + h)) / sin(elevation)
        # Simplificado: el radio se reduce con la elevacion minima
        coverage = geo_horizon * math.cos(elevation_rad)
    else:
        coverage = geo_horizon

    return coverage


def compute_satellite_ground_track(tle_line1, tle_line2, station_lat, station_lon,
                                    start_time, duration_s, n_samples):
    """Calcula la pista terrestre de un satelite usando TLE + SGP4.

    Requiere skyfield.
    """
    try:
        from skyfield.api import load, wgs84
        from skyfield.framelib import eci
    except ImportError:
        print("[ERROR] skyfield no instalado. Instala con: pip install skyfield")
        sys.exit(1)

    ts = load.timescale()
    sat = EarthSatellite(tle_line1, tle_line2, "Satelite")

    times = ts.julian_dates(
        start_time.jd + np.linspace(0, duration_s / 86400, n_samples)
    )

    lats = []
    lons = []
    alts = []

    for t in times:
        to_t = ts.julian_dates(t)
        sat_t = sat.at(to_t)
        geocentric = sat_t.geocentric()
        lat, lon, alt = geocentric.latlon()
        lats.append(math.degrees(lat))
        lons.append(math.degrees(lon))
        alts.append(alt.km)

    return np.array(lats), np.array(lons), np.array(alts), np.array(times)


def compute_visibility(sat_lats, sat_lons, sat_alts, station_lat, station_lon,
                       station_alt_m):
    """Determina cuando el satelite es visible desde la estacion.

    Un satelite es visible cuando:
    1. Esta dentro del radio de cobertura
    2. Tiene elevacion >= 0 grados desde la estacion

    Returns:
        Array de booleans (visible/no visible)
    """
    station_alt_km = station_alt_m / 1000.0
    coverage_radius = compute_coverage_radius(station_lat, station_lon, station_alt_m)

    visible = []
    for i in range(len(sat_lats)):
        # Distancia great-circle
        dlat = math.radians(sat_lats[i] - station_lat)
        dlon = math.radians(sat_lons[i] - station_lon)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(station_lat)) *
             math.cos(math.radians(sat_lats[i])) *
             math.sin(dlon / 2) ** 2)
        dist_km = 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))

        # Elevacion aproximada (simplificada)
        # Si el satelite esta dentro del radio de cobertura y es suficientemente alto
        is_in_range = dist_km < coverage_radius
        is_high_enough = sat_alts[i] > 100  # minimo 100 km altitude

        visible.append(is_in_range and is_high_enough)

    return np.array(visible)


def find_passes(visible, times, min_duration_s=120):
    """Encuentra los pases visibles (segmentos continuos de visibilidad).

    Args:
        visible: Array de booleans
        times: Array de tiempos (segundos desde inicio)
        min_duration_s: Duracion minima de un pase en segundos

    Returns:
        Lista de tuplas (start_time, end_time, max_altitude)
    """
    passes = []
    in_pass = False
    pass_start = 0
    pass_max_alt = 0

    for i in range(len(visible)):
        if visible[i] and not in_pass:
            in_pass = True
            pass_start = times[i]
            pass_max_alt = 0
        elif visible[i] and in_pass:
            pass_max_alt = max(pass_max_alt, 0)  # simplified
        elif not visible[i] and in_pass:
            in_pass = False
            duration = times[i] - pass_start
            if duration >= min_duration_s:
                passes.append((pass_start, times[i], pass_max_alt))

    # Cerrar pase abierto al final (satelite visible hasta el final)
    if in_pass:
        duration = times[-1] - pass_start
        if duration >= min_duration_s:
            passes.append((pass_start, times[-1], pass_max_alt))

    return passes


def plot_matplotlib(sat_lats, sat_lons, sat_alts, visible, station_lat, station_lon,
                    station_alt_m, coverage_radius, range_km, style="default"):
    """Plotea la pista terrestre con matplotlib."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, FancyArrowPatch
    from matplotlib.path import Path

    # Calcular limites del mapa
    lat_span = range_km / EARTH_RADIUS_KM * 180 / math.pi
    lon_span = range_km / EARTH_RADIUS_KM * 180 / math.pi / math.cos(
        math.radians(station_lat)
    )

    fig, ax = plt.subplots(figsize=(14, 10), dpi=150)

    # Fondo segun estilo
    if style == "satellite":
        ax.set_facecolor("#0a1628")
        fig.patch.set_facecolor("#0a1628")
        grid_color = "#1a2a4a"
        text_color = "#e0e0e0"
    elif style == "terrain":
        ax.set_facecolor("#f5f0e0")
        fig.patch.set_facecolor("#f5f0e0")
        grid_color = "#c8c0b0"
        text_color = "#333333"
    else:
        ax.set_facecolor("#e8f0f8")
        fig.patch.set_facecolor("#e8f0f8")
        grid_color = "#b0c0d0"
        text_color = "#333333"

    # Circulo de cobertura
    lat_r = coverage_radius / EARTH_RADIUS_KM * 180 / math.pi
    lon_r = lat_r / math.cos(math.radians(station_lat))
    coverage_circle = Circle(
        (station_lon, station_lat), lon_r,
        fill=True, facecolor="#e94560", alpha=0.1,
        edgecolor="#e94560", linewidth=2, linestyle="--",
        label=f"Cobertura ({coverage_radius:.0f} km)"
    )
    ax.add_patch(coverage_circle)

    # Pista terrestre: coloreada por visibilidad
    # Dividir en segmentos visibles y no visibles
    visible_mask = visible.astype(int)
    diff = np.diff(visible_mask)
    start_indices = np.where(diff == 1)[0] + 1
    end_indices = np.where(diff == -1)[0] + 1

    # Pista completa (gris tenue)
    ax.plot(sat_lons, sat_lats, color=grid_color, linewidth=0.5, alpha=0.3,
            label="Pista terrestre")

    # Segmentos visibles (color intenso)
    prev_end = 0
    for start_idx in start_indices:
        if start_idx < len(sat_lats):
            ax.plot(sat_lons[prev_end:start_idx], sat_lats[prev_end:start_idx],
                    color="#e94560", linewidth=2, alpha=0.8)
        prev_end = start_idx
    if prev_end < len(sat_lats):
        ax.plot(sat_lons[prev_end:], sat_lats[prev_end:],
                color="#e94560", linewidth=2, alpha=0.8)

    # Estacion receptora
    ax.plot(station_lon, station_lat, marker="^", markersize=16, color="red",
            markeredgecolor="white", markeredgewidth=2,
            label=f"Estacion ({station_lat:.4f}, {station_lon:.4f})")

    # Titulo con estadisticas
    n_visible = np.sum(visible)
    n_total = len(visible)
    pass_count = len(find_passes(visible, np.arange(len(visible)), 120))

    ax.set_xlim(station_lon - lon_span, station_lon + lon_span)
    ax.set_ylim(station_lat - lat_span, station_lat + lat_span)
    ax.set_xlabel("Longitud (grados)")
    ax.set_ylabel("Latitud (grados)")
    ax.set_title(
        f"Trayectoria de Satelite — {n_total} muestras\n"
        f"Visibilidad: {n_visible}/{n_total} ({n_visible/n_total*100:.1f}%) | "
        f"Pases detectados: {pass_count}"
    )
    ax.legend(loc="upper right", fontsize=9, facecolor="white", edgecolor="gray")
    ax.grid(True, color=grid_color, alpha=0.5, linewidth=0.5)
    ax.set_aspect("equal")

    fig.tight_layout()
    return fig


def plot_folium(sat_lats, sat_lons, sat_alts, visible, station_lat, station_lon,
                station_alt_m, coverage_radius):
    """Plotea la pista terrestre con folium (HTML interactivo)."""
    try:
        import folium
    except ImportError:
        print("[ERROR] folium no instalado. Instala con: pip install folium")
        sys.exit(1)

    m = folium.Map(location=[station_lat, station_lon], zoom_start=4,
                   tiles="CartoDB dark_matter")

    # Circulo de cobertura
    folium.Circle(
        location=[station_lat, station_lon],
        radius=coverage_radius * 1000,
        color="#e94560",
        fill=True,
        fill_color="#e94560",
        fill_opacity=0.1,
        weight=2,
        popup=f"Cobertura: {coverage_radius:.0f} km",
    ).add_to(m)

    # Estacion
    folium.CircleMarker(
        location=[station_lat, station_lon],
        radius=8,
        color="red",
        fill=True,
        fill_color="red",
        popup="Estacion receptora",
        tooltip="Estacion",
    ).add_to(m)

    # Pista terrestre: dividir en segmentos visibles/no visibles
    visible_mask = visible.astype(int)
    diff = np.diff(visible_mask)
    start_indices = np.where(diff == 1)[0] + 1
    end_indices = np.where(diff == -1)[0] + 1

    prev_end = 0
    for start_idx in start_indices:
        if start_idx < len(sat_lats):
            folium.PolyLine(
                locations=list(zip(sat_lons[prev_end:start_idx],
                                   sat_lats[prev_end:start_idx])),
                color="#e94560",
                weight=4,
                opacity=0.8,
                popup="Pase visible",
            ).add_to(m)
        prev_end = start_idx
    if prev_end < len(sat_lats):
        folium.PolyLine(
            locations=list(zip(sat_lons[prev_end:], sat_lats[prev_end:])),
            color="#e94560",
            weight=4,
            opacity=0.8,
            popup="Pase visible",
        ).add_to(m)

    # Pista completa (gris)
    folium.PolyLine(
        locations=list(zip(sat_lons, sat_lats)),
        color="gray",
        weight=1,
        opacity=0.3,
        popup="Pista terrestre completa",
    ).add_to(m)

    # Marcadores de altitud en puntos clave
    step = max(1, len(sat_lats) // 20)
    for i in range(0, len(sat_lats), step):
        alt = sat_alts[i]
        color = "green" if alt > 300 else ("yellow" if alt > 200 else "red")
        folium.CircleMarker(
            location=[sat_lats[i], sat_lons[i]],
            radius=3,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.6,
            popup=f"Alt: {alt:.0f} km",
        ).add_to(m)

    return m


def main():
    args = parse_args()

    # Cargar datos
    if args.demo:
        print(f"[DEMO] Generando orbita LEO simulada")
        sat_lats, sat_lons, sat_alts, times = generate_demo_orbit(
            args.n_samples, args.duration,
            inc=51.6, raan=100, arg_perigee=45,
            ecc=0.001, period_s=5800
        )
        time_labels = np.arange(args.duration)
    else:
        line1, line2 = load_tle(args.tle_file, args.tle_line1, args.tle_line2)
        if line1 is None:
            print("[ERROR] Necesitas --tle-file o --demo")
            sys.exit(1)

        from datetime import datetime
        start_time = datetime.utcnow()
        sat_lats, sat_lons, sat_alts, times = compute_satellite_ground_track(
            line1, line2, args.lat, args.lon,
            start_time, args.duration, args.n_samples
        )
        time_labels = np.arange(args.duration)

    # Calcular cobertura y visibilidad
    coverage_radius = compute_coverage_radius(
        args.lat, args.lon, args.elevation_m, min_elevation_deg=5
    )
    print(f"Cobertura: {coverage_radius:.0f} km (elevacion minima: 5°)")

    visible = compute_visibility(
        sat_lats, sat_lons, sat_alts,
        args.lat, args.lon, args.elevation_m
    )
    n_visible = np.sum(visible)
    print(f"Visibilidad: {n_visible}/{len(visible)} muestras ({n_visible/len(visible)*100:.1f}%)")

    # Encontrar pases
    passes = find_passes(visible, time_labels, min_duration_s=120)
    print(f"Pases detectados: {len(passes)}")
    for i, (start, end, max_alt) in enumerate(passes):
        duration = end - start
        print(f"  Pase {i+1}: {duration:.0f}s")

    # Determinar formato de salida
    use_folium = args.interactive or (args.output and args.output.endswith(".html"))

    if use_folium:
        try:
            import folium
        except ImportError:
            print("[AVISO] folium no disponible. Usando matplotlib (PNG).")
            use_folium = False

    if use_folium:
        m = plot_folium(sat_lats, sat_lons, sat_alts, visible,
                        args.lat, args.lon, args.elevation_m, coverage_radius)
        output_path = args.output or "satellite_map.html"
        m.save(output_path)
        print(f"Mapa HTML guardado en {output_path}")
    else:
        fig = plot_matplotlib(sat_lats, sat_lons, sat_alts, visible,
                              args.lat, args.lon, args.elevation_m,
                              coverage_radius, args.range_km, args.style)
        output_path = args.output or "satellite_map.png"
        fig.savefig(output_path, dpi=150, bbox_inches="tight")
        import matplotlib.pyplot as plt
        plt.close(fig)
        print(f"Mapa PNG guardado en {output_path}")


if __name__ == "__main__":
    main()
