#!/usr/bin/env python3
"""
adsb_map.py
Plotea detecciones ADS-B sobre un mapa (matplotlib o folium).

Proyecto 01 - Fundamentos SDR
Portfolio de Ingeniería de Telecomunicaciones

Uso:
    python3 adsb_map.py --csv data/adsb_log.csv --lat 40.4168 --lon -3.7038
    python3 adsb_map.py --demo --lat 40.4168 --lon -3.7038 --output mapa.html
    python3 adsb_map.py --csv data/adsb_log.csv --interactive  # folium (HTML)
    python3 adsb_map.py --demo --output mapa.png --style satellite  # estilo mapa

Requisitos:
    matplotlib (siempre)
    folium (opcional, para mapas interactivos HTML)
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np


EARTH_RADIUS_KM = 6371.0


def parse_args():
    p = argparse.ArgumentParser(
        description="Plotea detecciones ADS-B sobre un mapa",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Estilos de mapa (solo --style):
  default     — mapa básico con grilla (default)
  satellite   — vista satelital (requiere folium)
  terrain     — vista de terreno (requiere folium)

Formato de salida:
  .png  → matplotlib (siempre disponible)
  .html → folium interactivo (requiere folium)
""",
    )
    p.add_argument("--csv", type=str, default=None,
                   help="Ruta al CSV de detecciones ADS-B")
    p.add_argument("--demo", action="store_true",
                   help="Genera detecciones sintéticas para demo")
    p.add_argument("--lat", type=float, default=40.4168,
                   help="Latitud de la estación (default: 40.4168, Madrid)")
    p.add_argument("--lon", type=float, default=-3.7038,
                   help="Longitud de la estación (default: -3.7038, Madrid)")
    p.add_argument("--output", type=str, default="adsb_map.png",
                   help="Ruta de salida (PNG o HTML)")
    p.add_argument("--range-km", type=float, default=300,
                   help="Rango máximo de visualización en km (default: 300)")
    p.add_argument("--style", type=str, default="default",
                   choices=["default", "satellite", "terrain"],
                   help="Estilo de mapa (default: default)")
    p.add_argument("--interactive", action="store_true",
                   help="Forzar salida HTML con folium (requiere folium)")
    p.add_argument("--n-aircraft", type=int, default=50,
                   help="Número de aviones en modo demo (default: 50)")
    p.add_argument("--n-circles", type=int, default=5,
                   help="Número de circunferencias de rango (default: 5)")
    return p.parse_args()


def generate_demo_aircraft(rng, station_lat, station_lon, n=50, max_range_km=300):
    """Genera aviones sintéticos distribuidos en un radio alrededor de la estación."""
    aircraft = []
    for _ in range(n):
        range_km = rng.uniform(5, max_range_km)
        bearing = rng.uniform(0, 360)
        lat = station_lat + (range_km / EARTH_RADIUS_KM) * math.degrees(
            math.cos(math.radians(bearing))
        )
        lon = station_lon + (range_km / EARTH_RADIUS_KM) * math.degrees(
            math.sin(math.radians(bearing))
        ) / math.cos(math.radians(station_lat))
        alt = int(rng.uniform(3000, 40000))
        aircraft.append({
            "lat": lat,
            "lon": lon,
            "alt_baro_ft": alt,
            "flight": f"DEMO{rng.integers(100, 999)}",
            "hex": f"{rng.integers(0, 0xFFFFFF):06x}",
            "range_km": range_km,
            "bearing_deg": bearing,
        })
    return aircraft


def plot_matplotlib(aircraft, station_lat, station_lon, max_range_km, n_circles,
                    output_path, style="default"):
    """Plotea ADS-B con matplotlib (siempre disponible)."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle

    # Calcular límites del mapa
    lat_span = max_range_km / EARTH_RADIUS_KM * 180 / math.pi
    lon_span = max_range_km / EARTH_RADIUS_KM * 180 / math.pi / math.cos(
        math.radians(station_lat)
    )
    lon_min = station_lon - lon_span
    lon_max = station_lon + lon_span
    lat_min = station_lat - lat_span
    lat_max = station_lat + lat_span

    fig, ax = plt.subplots(figsize=(12, 10), dpi=150)

    if style == "satellite":
        # Fondo oscuro (simula vista satelital)
        ax.set_facecolor("#0a1628")
        fig.patch.set_facecolor("#0a1628")
        grid_color = "#1a2a4a"
        text_color = "#e0e0e0"
    elif style == "terrain":
        # Fondo claro (simula vista de terreno)
        ax.set_facecolor("#f5f0e0")
        fig.patch.set_facecolor("#f5f0e0")
        grid_color = "#c8c0b0"
        text_color = "#333333"
    else:
        ax.set_facecolor("#e8f0f8")
        fig.patch.set_facecolor("#e8f0f8")
        grid_color = "#b0c0d0"
        text_color = "#333333"

    # Circunferencias de rango
    circle_radii = np.linspace(max_range_km / (n_circles + 1), max_range_km, n_circles)
    for r in circle_radii:
        lat_r = r / EARTH_RADIUS_KM * 180 / math.pi
        lon_r = lat_r / math.cos(math.radians(station_lat))
        circ = Circle(
            (station_lon, station_lat), lon_r,
            fill=False, edgecolor=grid_color, linewidth=0.8,
            linestyle="--", alpha=0.6
        )
        ax.add_patch(circ)
        ax.text(
            station_lon + lon_r + 0.05, station_lat,
            f"{r:.0f} km", fontsize=7, color=grid_color,
        )

    # Aviones: color por altitud
    alts = [a["alt_baro_ft"] for a in aircraft]
    if alts:
        norm = plt.Normalize(vmin=min(alts), vmax=max(alts))
        cmap = plt.cm.RdYlBu_r
    else:
        cmap = plt.cm.viridis

    for ac in aircraft:
        color = cmap(norm(ac["alt_baro_ft"])) if alts else "blue"
        ax.plot(
            ac["lon"], ac["lat"],
            marker="o", markersize=6, color=color,
            markeredgecolor="white", markeredgewidth=0.5,
            linestyle="none", alpha=0.8,
        )
        # Etiqueta de vuelo (solo si cabe)
        if ac.get("flight") and len(aircraft) < 100:
            ax.text(
                ac["lon"] + 0.05, ac["lat"] + 0.05,
                ac["flight"], fontsize=6, color=text_color,
                bbox=dict(boxstyle="round,pad=0.15", facecolor="white",
                          edgecolor="none", alpha=0.7),
            )

    # Estación receptora
    ax.plot(
        station_lon, station_lat,
        marker="^", markersize=14, color="red",
        markeredgecolor="white", markeredgewidth=1.5,
        label=f"Estación ({station_lat:.4f}, {station_lon:.4f})",
    )

    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.set_xlabel("Longitud (grados)")
    ax.set_ylabel("Latitud (grados)")
    ax.set_title(
        f"Mapa ADS-B — {len(aircraft)} aviones detectados\n"
        f"Estación: ({station_lat:.4f}, {station_lon:.4f}) | "
        f"Altitudes: {min(alts):.0f}–{max(alts):.0f} ft"
        if alts
        else f"Mapa ADS-B — 0 aviones\n"
        f"Estación: ({station_lat:.4f}, {station_lon:.4f})"
    )
    ax.legend(loc="upper right", fontsize=8, facecolor="white", edgecolor="gray")
    ax.grid(True, color=grid_color, alpha=0.5, linewidth=0.5)
    ax.set_aspect("equal")

    fig.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_folium(aircraft, station_lat, station_lon, output_path, style="satellite"):
    """Plotea ADS-B con folium (mapa interactivo HTML)."""
    try:
        import folium
    except ImportError:
        print("[ERROR] folium no está instalado. Instala con: pip install folium")
        sys.exit(1)

    # Seleccionar tileset según estilo
    tile_styles = {
        "satellite": "CartoDB dark_matter",
        "terrain": "OpenTopoMap",
        "default": "OpenStreetMap",
    }
    tiles = tile_styles.get(style, "CartoDB dark_matter")

    m = folium.Map(location=[station_lat, station_lon], zoom_start=7, tiles=tiles)

    # Círculos de rango
    for r_km in [60, 120, 180, 240, 300]:
        folium.Circle(
            location=[station_lat, station_lon],
            radius=r_km * 1000,
            color="#3498db",
            fill=False,
            weight=1.5,
            opacity=0.4,
        ).add_to(m)

    # Estación
    folium.CircleMarker(
        location=[station_lat, station_lon],
        radius=8,
        color="red",
        fill=True,
        fill_color="red",
        fill_opacity=1.0,
        popup="Estación receptora",
        tooltip="Estación",
    ).add_to(m)

    # Aviones: color por altitud
    for ac in aircraft:
        alt = ac["alt_baro_ft"]
        if alt < 10000:
            color = "#2ecc71"  # verde: bajo
        elif alt < 25000:
            color = "#f39c12"  # amarillo: medio
        else:
            color = "#e74c3c"  # rojo: alto

        folium.CircleMarker(
            location=[ac["lat"], ac["lon"]],
            radius=5,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.8,
            popup=f"""
                <b>{ac.get('flight', 'N/A')}</b><br>
                HEX: {ac.get('hex', 'N/A')}<br>
                Altitud: {alt:,} ft<br>
                Distancia: {ac.get('range_km', 0):.0f} km<br>
                Rumbo: {ac.get('bearing_deg', 0):.0f}°
            """,
            tooltip=f"{ac.get('flight', 'N/A')} | {alt:,} ft",
        ).add_to(m)

    m.save(output_path)


def main():
    args = parse_args()
    rng = np.random.default_rng(42)

    # Cargar o generar datos
    if args.csv:
        csv_path = Path(args.csv)
        if not csv_path.exists():
            print(f"[ERROR] CSV no encontrado: {csv_path}")
            sys.exit(1)
        aircraft = []
        with open(csv_path) as f:
            reader = csv.DictReader(f)
            for row in reader:
                aircraft.append({
                    "lat": float(row["lat"]),
                    "lon": float(row["lon"]),
                    "alt_baro_ft": int(row.get("alt_baro_ft", 0)),
                    "flight": row.get("flight", ""),
                    "hex": row.get("hex", ""),
                    "range_km": float(row.get("range_km", 0)),
                    "bearing_deg": float(row.get("bearing_deg", 0)),
                })
    elif args.demo:
        aircraft = generate_demo_aircraft(rng, args.lat, args.lon,
                                          args.n_aircraft, args.range_km)
        print(f"[DEMO] {len(aircraft)} aviones sintéticos generados")
    else:
        print("[ERROR] Necesitas --csv <archivo> o --demo")
        sys.exit(1)

    # Determinar formato de salida
    use_folium = args.interactive or args.output.endswith(".html")

    if use_folium:
        try:
            import folium
        except ImportError:
            print("[AVISO] folium no disponible. Usando matplotlib (PNG).")
            use_folium = False

    if use_folium:
        plot_folium(aircraft, args.lat, args.lon, args.output, args.style)
        print(f"Mapa HTML guardado en {args.output} ({len(aircraft)} aviones)")
    else:
        plot_matplotlib(
            aircraft, args.lat, args.lon, args.range_km, args.n_circles,
            args.output, args.style,
        )
        print(f"Mapa PNG guardado en {args.output} ({len(aircraft)} aviones)")


if __name__ == "__main__":
    main()
