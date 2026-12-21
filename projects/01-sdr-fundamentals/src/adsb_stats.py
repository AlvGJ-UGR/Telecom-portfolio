#!/usr/bin/env python3
"""
adsb_stats.py
Estadisticas y analisis de detecciones ADS-B desde CSV.

Proyecto 01 - Fundamentos SDR
Portfolio de Ingenieria de Telecomunicaciones

Genera informes estadisticos de logs ADS-B: distribuciones, metricas de
cobertura, aviones mas frecuentes, patrones de altitud, etc.

Uso:
    python3 adsb_stats.py --csv data/adsb_log.csv
    python3 adsb_stats.py --demo --output stats.html
    python3 adsb_stats.py --csv data/adsb_log.csv --output report.png
    python3 adsb_stats.py --csv data/adsb_log.csv --summary  # solo texto

Requiere: numpy, pandas, matplotlib (para graficos), jinja2 (para HTML)
"""
import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def parse_args():
    p = argparse.ArgumentParser(
        description="Estadisticas y analisis de detecciones ADS-B",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Formatos de salida:
  .html  → informe interactivo con graficos (requiere jinja2)
  .png   → pagina de graficos en PNG (requiere matplotlib)
  (sin --output) → resumen en texto por consola

Si no se indica --csv, se genera un demo con aviones sinteticos.
""",
    )
    p.add_argument("--csv", type=str, default=None,
                   help="Ruta al CSV de detecciones ADS-B")
    p.add_argument("--demo", action="store_true",
                   help="Genera datos demo para analisis")
    p.add_argument("--output", type=str, default=None,
                   help="Ruta de salida (HTML, PNG o texto por consola)")
    p.add_argument("--summary", action="store_true",
                   help="Solo mostrar resumen en texto")
    p.add_argument("--n-top", type=int, default=10,
                   help="Numero de aviones top en ranking (default: 10)")
    p.add_argument("--n-bins", type=int, default=20,
                   help="Numero de bins para histogramas (default: 20)")
    return p.parse_args()


def load_data(csv_path=None, n_demo=500):
    """Carga datos desde CSV o genera demo."""
    import pandas as pd

    if csv_path:
        path = Path(csv_path)
        if not path.exists():
            print(f"[ERROR] CSV no encontrado: {csv_path}")
            sys.exit(1)
        df = pd.read_csv(path)
        if df.empty:
            print("[ERROR] CSV vacio")
            sys.exit(1)
        print(f"Datos cargados: {len(df)} detecciones desde {csv_path}")
    else:
        # Generar datos demo
        rng = np.random.default_rng(42)
        station_lat, station_lon = 40.4168, -3.7038  # Madrid

        flights = [f"IB{rng.integers(100, 9999)}" for _ in range(30)]
        hex_codes = [f"{rng.integers(0, 0xFFFFFF):06x}" for _ in range(30)]

        rows = []
        n = n_demo
        for i in range(n):
            ac_idx = rng.integers(0, len(flights))
            range_km = rng.uniform(5, 300)
            bearing = rng.uniform(0, 360)
            lat = station_lat + (range_km / 6371.0) * math.degrees(
                math.cos(math.radians(bearing))
            )
            lon = station_lon + (range_km / 6371.0) * math.degrees(
                math.sin(math.radians(bearing))
            ) / math.cos(math.radians(station_lat))
            alt = int(rng.lognormal(mean=10.5, sigma=0.6))  # lognormal ~ media 35k ft
            alt = np.clip(alt, 1000, 45000)
            ts = 1700000000 + rng.uniform(0, 86400 * 7)  # 1 semana
            rows.append({
                "timestamp": ts,
                "hex": hex_codes[ac_idx],
                "flight": flights[ac_idx],
                "lat": lat,
                "lon": lon,
                "alt_baro_ft": alt,
                "range_km": round(range_km, 2),
                "bearing_deg": round(bearing, 1),
            })

        df = pd.DataFrame(rows)
        print(f"[DEMO] {n_demo} detecciones sinteticas generadas")

    return df


def compute_stats(df):
    """Calcula estadisticas basicas del dataset."""
    stats = {}

    # Basicas
    stats["n_detections"] = len(df)
    stats["unique_aircraft"] = df["hex"].nunique()
    stats["unique_flights"] = df["flight"].nunique()

    # Altitud
    stats["alt_min_ft"] = df["alt_baro_ft"].min()
    stats["alt_max_ft"] = df["alt_baro_ft"].max()
    stats["alt_median_ft"] = df["alt_baro_ft"].median()
    stats["alt_mean_ft"] = df["alt_baro_ft"].mean()
    stats["alt_std_ft"] = df["alt_baro_ft"].std()

    # Rango
    stats["range_min_km"] = df["range_km"].min()
    stats["range_max_km"] = df["range_km"].max()
    stats["range_median_km"] = df["range_km"].median()
    stats["range_mean_km"] = df["range_km"].mean()

    # Rumbo
    stats["bearing_min_deg"] = df["bearing_deg"].min()
    stats["bearing_max_deg"] = df["bearing_deg"].max()
    stats["bearing_median_deg"] = df["bearing_deg"].median()

    # Top aviones por detecciones
    top_hex = df["hex"].value_counts().head(10)
    stats["top_aircraft"] = []
    for hex_code, count in top_hex.items():
        flight_row = df[df["hex"] == hex_code]["flight"].mode()
        flight = flight_row.iloc[0] if not flight_row.empty else "N/A"
        stats["top_aircraft"].append({
            "hex": hex_code,
            "flight": flight,
            "count": count,
        })

    # Distribucion de altitud por bandas
    alt_bins = [0, 5000, 10000, 15000, 20000, 25000, 30000, 35000, 40000, 50000]
    alt_labels = ["<5k", "5-10k", "10-15k", "15-20k", "20-25k",
                  "25-30k", "30-35k", "35-40k", "40-50k"]
    df["alt_band"] = pd.cut(df["alt_baro_ft"], bins=alt_bins, labels=alt_labels)
    stats["alt_distribution"] = df["alt_band"].value_counts().sort_index()

    # Distribucion de rango por bandas
    range_bins = [0, 30, 60, 100, 150, 200, 300]
    range_labels = ["<30", "30-60", "60-100", "100-150", "150-200", "200-300"]
    df["range_band"] = pd.cut(df["range_km"], bins=range_bins, labels=range_labels)
    stats["range_distribution"] = df["range_band"].value_counts().sort_index()

    # Distribucion de rumbo por cuadrantes
    bearing_bins = [0, 45, 90, 135, 180, 225, 270, 315, 360]
    bearing_labels = ["NE", "E", "SE", "S", "SW", "W", "NW", "N"]
    df["bearing_quadrant"] = pd.cut(df["bearing_deg"], bins=bearing_bins,
                                     labels=bearing_labels)
    stats["bearing_distribution"] = df["bearing_quadrant"].value_counts().sort_index()

    # Cobertura angular (que sectores tiene mas aviones)
    stats["coverage_angle"] = df["bearing_deg"].describe()

    return stats, df


def print_summary(stats):
    """Imprime resumen en texto por consola."""
    print("=" * 60)
    print("INFORME ESTADISTICO ADS-B")
    print("=" * 60)

    print(f"\nResumen general:")
    print(f"  Detecciones totales:  {stats['n_detections']:>8,d}")
    print(f"  Aeronaves unicas:    {stats['unique_aircraft']:>8,d}")
    print(f"  Vuelos unicos:       {stats['unique_flights']:>8,d}")

    print(f"\nAltitud (ft):")
    print(f"  Min:    {stats['alt_min_ft']:>10,.0f}")
    print(f"  Max:    {stats['alt_max_ft']:>10,.0f}")
    print(f"  Mediana:{stats['alt_median_ft']:>10,.0f}")
    print(f"  Media:  {stats['alt_mean_ft']:>10,.0f}")
    print(f"  Desv:   {stats['alt_std_ft']:>10,.0f}")

    print(f"\nRango (km):")
    print(f"  Min:    {stats['range_min_km']:>10.1f}")
    print(f"  Max:    {stats['range_max_km']:>10.1f}")
    print(f"  Mediana:{stats['range_median_km']:>10.1f}")
    print(f"  Media:  {stats['range_mean_km']:>10.1f}")

    print(f"\nDistribucion por altitud:")
    for band, count in stats["alt_distribution"].items():
        pct = count / stats["n_detections"] * 100
        bar = "#" * int(pct / 2)
        print(f"  {band:>8}: {count:>6,d} ({pct:5.1f}%) {bar}")

    print(f"\nDistribucion por rango:")
    for band, count in stats["range_distribution"].items():
        pct = count / stats["n_detections"] * 100
        bar = "#" * int(pct / 2)
        print(f"  {band:>8}: {count:>6,d} ({pct:5.1f}%) {bar}")

    print(f"\nDistribucion por cuadrante:")
    quadrants = ["NE", "E", "SE", "S", "SW", "W", "NW", "N"]
    for q in quadrants:
        count = stats["bearing_distribution"].get(q, 0)
        pct = count / stats["n_detections"] * 100
        bar = "#" * int(pct / 2)
        print(f"  {q:>8}: {count:>6,d} ({pct:5.1f}%) {bar}")

    print(f"\nTop {len(stats['top_aircraft'])} aeronaves:")
    print(f"  {'HEX':<10} {'Vuelo':<12} {'Detecciones'}")
    print(f"  {'-'*10} {'-'*12} {'-'*12}")
    for ac in stats["top_aircraft"]:
        print(f"  {ac['hex']:<10} {ac['flight']:<12} {ac['count']:>8,d}")

    print("\n" + "=" * 60)


def generate_html_report(stats, df, output_path):
    """Genera informe HTML con graficos."""
    try:
        import jinja2
    except ImportError:
        print("[ERROR] jinja2 no instalado. Instala con: pip install jinja2")
        sys.exit(1)

    # Generar graficos como SVG/URL
    charts = generate_charts(stats, df)

    # Template HTML
    template = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Informe Estadistico ADS-B</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
               margin: 0; padding: 20px; background: #f5f5f5; color: #333; }
        .container { max-width: 1200px; margin: 0 auto; }
        h1 { text-align: center; color: #1a1a2e; margin-bottom: 30px; }
        .card { background: white; border-radius: 8px; padding: 20px;
                margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        .card h2 { margin-top: 0; color: #16213e; border-bottom: 2px solid #e94560;
                    padding-bottom: 10px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                       gap: 15px; }
        .stat-box { background: #f8f9fa; padding: 15px; border-radius: 6px;
                    text-align: center; border-left: 4px solid #e94560; }
        .stat-box .value { font-size: 24px; font-weight: bold; color: #e94560; }
        .stat-box .label { font-size: 12px; color: #666; margin-top: 5px; }
        .chart { text-align: center; margin: 20px 0; }
        table { width: 100%; border-collapse: collapse; margin-top: 10px; }
        th, td { padding: 8px 12px; text-align: left; border-bottom: 1px solid #eee; }
        th { background: #f8f9fa; color: #333; font-weight: 600; }
        tr:hover { background: #f0f0f0; }
        .bar { height: 20px; background: linear-gradient(90deg, #e94560, #0f3460);
                border-radius: 3px; min-width: 2px; }
        .footer { text-align: center; color: #999; font-size: 12px; margin-top: 30px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Informe Estadistico ADS-B</h1>

        <div class="card">
            <h2>Resumen General</h2>
            <div class="stats-grid">
                <div class="stat-box">
                    <div class="value">{{ stats.n_detections | format_number }}</div>
                    <div class="label">Detecciones Totales</div>
                </div>
                <div class="stat-box">
                    <div class="value">{{ stats.unique_aircraft | format_number }}</div>
                    <div class="label">Aeronaves Unicas</div>
                </div>
                <div class="stat-box">
                    <div class="value">{{ stats.unique_flights | format_number }}</div>
                    <div class="label">Vuelos Unicos</div>
                </div>
                <div class="stat-box">
                    <div class="value">{{ stats.alt_median_ft | format_alt }}</div>
                    <div class="label">Altitud Mediana (ft)</div>
                </div>
            </div>
        </div>

        <div class="card">
            <h2>Distribucion por Altitud</h2>
            <div class="chart">
                <img src="{{ charts.altitude }}" alt="Distribucion por altitud">
            </div>
        </div>

        <div class="card">
            <h2>Distribucion por Rango</h2>
            <div class="chart">
                <img src="{{ charts.range }}" alt="Distribucion por rango">
            </div>
        </div>

        <div class="card">
            <h2>Distribucion por Cuadrante</h2>
            <div class="chart">
                <img src="{{ charts.bearing }}" alt="Distribucion por cuadrante">
            </div>
        </div>

        <div class="card">
            <h2>Top Aeronaves</h2>
            <table>
                <thead>
                    <tr><th>HEX</th><th>Vuelo</th><th>Detecciones</th><th>Porcentaje</th></tr>
                </thead>
                <tbody>
                    {% for ac in top_aircraft %}
                    <tr>
                        <td><code>{{ ac.hex }}</code></td>
                        <td>{{ ac.flight }}</td>
                        <td>{{ ac.count | format_number }}</td>
                        <td>
                            <div class="bar" style="width: {{ ac.pct }}%"></div>
                        </td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>

        <div class="footer">
            Generado por adsb_stats.py — Portfolio de Ingenieria de Telecomunicaciones
        </div>
    </div>
</body>
</html>"""

    # Renderizar template
    env = jinja2.Environment(
        loader=jinja2.BaseLoader(),
        extensions=["jinja2.ext.loopcontrols"],
    )

    @env.filter
    def format_number(value):
        return f"{value:,}"

    @env.filter
    def format_alt(value):
        return f"{value:,.0f}"

    template_obj = env.from_string(template)

    # Calcular porcentajes para top aircraft
    total = stats["n_detections"]
    top_aircraft = []
    for ac in stats["top_aircraft"]:
        top_aircraft.append({
            **ac,
            "pct": min(ac["count"] / total * 100 * 5, 100),  # escala visual
        })

    html = template_obj.render(
        stats=stats,
        charts=charts,
        top_aircraft=top_aircraft,
    )

    Path(output_path).write_text(html, encoding="utf-8")
    print(f"Informe HTML guardado en {output_path}")


def generate_charts(stats, df):
    """Genera graficos como PNG y devuelve rutas."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.gridspec as gridspec
    from io import BytesIO
    import base64

    charts = {}

    # Grafico 1: Distribucion de altitud
    fig, ax = plt.subplots(figsize=(8, 4))
    alt_dist = stats["alt_distribution"]
    colors_alt = plt.cm.RdYlBu_r(np.linspace(0.2, 0.8, len(alt_dist)))
    bars = ax.bar(alt_dist.index, alt_dist.values, color=colors_alt, edgecolor="white")
    ax.set_xlabel("Altitud (ft)")
    ax.set_ylabel("Detecciones")
    ax.set_title("Distribucion por Altitud")
    ax.grid(axis="y", alpha=0.3)
    for bar, val in zip(bars, alt_dist.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"{val}", ha="center", va="bottom", fontsize=9)
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    charts["altitude"] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    # Grafico 2: Distribucion de rango
    fig, ax = plt.subplots(figsize=(8, 4))
    range_dist = stats["range_distribution"]
    colors_range = plt.cm.Blues(np.linspace(0.3, 0.9, len(range_dist)))
    bars = ax.bar(range_dist.index, range_dist.values, color=colors_range, edgecolor="white")
    ax.set_xlabel("Rango (km)")
    ax.set_ylabel("Detecciones")
    ax.set_title("Distribucion por Rango")
    ax.grid(axis="y", alpha=0.3)
    for bar, val in zip(bars, range_dist.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"{val}", ha="center", va="bottom", fontsize=9)
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    charts["range"] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    # Grafico 3: Distribucion de rumbo
    fig, ax = plt.subplots(figsize=(8, 4))
    bearing_dist = stats["bearing_distribution"]
    quadrants = ["NE", "E", "SE", "S", "SW", "W", "NW", "N"]
    values = [bearing_dist.get(q, 0) for q in quadrants]
    colors_bearing = plt.cm.RdYlGn(np.linspace(0.2, 0.8, len(quadrants)))
    bars = ax.bar(quadrants, values, color=colors_bearing, edgecolor="white")
    ax.set_xlabel("Cuadrante")
    ax.set_ylabel("Detecciones")
    ax.set_title("Distribucion por Cuadrante (Rumbo)")
    ax.grid(axis="y", alpha=0.3)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"{val}", ha="center", va="bottom", fontsize=9)
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    charts["bearing"] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    return charts


def main():
    args = parse_args()

    # Cargar datos
    df = load_data(args.csv if args.csv else None)

    # Calcular estadisticas
    stats, df = compute_stats(df)

    # Output
    if args.summary or not args.output:
        print_summary(stats)
        return

    output = Path(args.output)

    if output.suffix == ".html":
        generate_html_report(stats, df, str(output))
    elif output.suffix == ".png":
        # Generar pagina completa de graficos
        generate_charts_page(stats, df, str(output))
    else:
        # Default: texto
        print_summary(stats)


def generate_charts_page(stats, df, output_path):
    """Genera pagina completa de graficos en PNG."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.gridspec as gridspec

    fig = plt.figure(figsize=(20, 16), dpi=150)
    gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.35, wspace=0.3)

    # 1: Distribucion de altitud
    ax1 = fig.add_subplot(gs[0, 0])
    alt_dist = stats["alt_distribution"]
    colors = plt.cm.RdYlBu_r(np.linspace(0.2, 0.8, len(alt_dist)))
    bars = ax1.bar(alt_dist.index, alt_dist.values, color=colors, edgecolor="white")
    ax1.set_title("Distribucion por Altitud", fontsize=12, fontweight="bold")
    ax1.set_xlabel("Altitud (ft)")
    ax1.set_ylabel("Detecciones")
    ax1.grid(axis="y", alpha=0.3)
    for bar, val in zip(bars, alt_dist.values):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                 f"{val}", ha="center", va="bottom", fontsize=8)

    # 2: Distribucion de rango
    ax2 = fig.add_subplot(gs[0, 1])
    range_dist = stats["range_distribution"]
    colors = plt.cm.Blues(np.linspace(0.3, 0.9, len(range_dist)))
    bars = ax2.bar(range_dist.index, range_dist.values, color=colors, edgecolor="white")
    ax2.set_title("Distribucion por Rango", fontsize=12, fontweight="bold")
    ax2.set_xlabel("Rango (km)")
    ax2.set_ylabel("Detecciones")
    ax2.grid(axis="y", alpha=0.3)
    for bar, val in zip(bars, range_dist.values):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                 f"{val}", ha="center", va="bottom", fontsize=8)

    # 3: Distribucion de rumbo
    ax3 = fig.add_subplot(gs[1, 0])
    bearing_dist = stats["bearing_distribution"]
    quadrants = ["NE", "E", "SE", "S", "SW", "W", "NW", "N"]
    values = [bearing_dist.get(q, 0) for q in quadrants]
    colors = plt.cm.RdYlGn(np.linspace(0.2, 0.8, len(quadrants)))
    bars = ax3.bar(quadrants, values, color=colors, edgecolor="white")
    ax3.set_title("Distribucion por Cuadrante", fontsize=12, fontweight="bold")
    ax3.set_xlabel("Cuadrante")
    ax3.set_ylabel("Detecciones")
    ax3.grid(axis="y", alpha=0.3)
    for bar, val in zip(bars, values):
        ax3.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                 f"{val}", ha="center", va="bottom", fontsize=8)

    # 4: Histograma de altitudes (detallado)
    ax4 = fig.add_subplot(gs[1, 1])
    ax4.hist(df["alt_baro_ft"], bins=50, color="#0f3460", edgecolor="white", alpha=0.8)
    ax4.axvline(df["alt_baro_ft"].median(), color="#e94560", linestyle="--",
                label=f"Mediana: {df['alt_baro_ft'].median():,.0f} ft")
    ax4.axvline(df["alt_baro_ft"].mean(), color="#16c79a", linestyle="--",
                label=f"Media: {df['alt_baro_ft'].mean():,.0f} ft")
    ax4.set_title("Distribucion Detallada de Altitudes", fontsize=12, fontweight="bold")
    ax4.set_xlabel("Altitud (ft)")
    ax4.set_ylabel("Frecuencia")
    ax4.legend(fontsize=8)
    ax4.grid(alpha=0.3)

    # 5: Scatter plot de rango vs altitud
    ax5 = fig.add_subplot(gs[2, 0])
    scatter = ax5.scatter(df["range_km"], df["alt_baro_ft"],
                          c=df["alt_baro_ft"], cmap="RdYlBu_r",
                          alpha=0.5, s=10, edgecolors="none")
    ax5.set_title("Rango vs Altitud", fontsize=12, fontweight="bold")
    ax5.set_xlabel("Rango (km)")
    ax5.set_ylabel("Altitud (ft)")
    cbar = plt.colorbar(scatter, ax=ax5, label="Altitud (ft)")
    ax5.grid(alpha=0.3)

    # 6: Top aeronaves
    ax6 = fig.add_subplot(gs[2, 1])
    top_hex = df["hex"].value_counts().head(args.n_top)
    flights = []
    for hex_code in top_hex.index:
        flight_row = df[df["hex"] == hex_code]["flight"].mode()
        flights.append(flight_row.iloc[0] if not flight_row.empty else "N/A")
    colors_top = plt.cm.viridis(np.linspace(0.2, 0.8, len(top_hex)))
    bars = ax6.barh(flights[::-1], top_hex.values[::-1], color=colors_top[::-1],
                    edgecolor="white")
    ax6.set_title(f"Top {len(top_hex)} Aeronaves", fontsize=12, fontweight="bold")
    ax6.set_xlabel("Detecciones")
    ax6.invert_yaxis()
    ax6.grid(axis="x", alpha=0.3)
    for bar, val in zip(bars, top_hex.values[::-1]):
        ax6.text(bar.get_width() + 1, bar.get_y() + bar.get_height() / 2,
                 f"{val}", ha="left", va="center", fontsize=8)

    fig.suptitle("Informe Estadistico ADS-B", fontsize=16, fontweight="bold", y=0.98)
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Graficos guardados en {output_path}")


if __name__ == "__main__":
    main()
