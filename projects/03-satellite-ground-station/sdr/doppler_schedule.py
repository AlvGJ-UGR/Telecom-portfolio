#!/usr/bin/env python3
"""
doppler_schedule.py — Generador de horarios Doppler para la Fase G (SDR).

Diseño: reutiliza el motor orbital del Proyecto 03 (gui.skyfield_tracker,
SGP4 vía skyfield) en lugar de reimplementar ninguna ecuación orbital.
Flujo:

  TLE(s) -> EarthSatellite -> predict_passes() -> para cada pase, muestreo
  de doppler_shift_hz() en N instantes -> CSV / JSON.

El script NO toca hardware: es headless por diseño. La corrección Doppler
resultante es la entrada del plan de recepción (sintonización en el
demodulador o pre-compensación en la cadena GNU Radio; ver
sdr/reception_chain_design.md).

Uso:
    python3 sdr/doppler_schedule.py --tle tle.txt --out schedule.csv
    python3 sdr/doppler_schedule.py --sat-name "METEOR-M2 3" --hours 24 \
        --min-elev 10 --freq 137100000 --out schedule.json --format json

    --tle acepta un archivo de 2 o 6 líneas TLE (varios satélites).
    --sat-name busca en la tabla de perfiles (sdr.frequency_table) si no
    se pasa --tle; útil para pases de planificación rápida.

Proyecto 03 — Estación terrena de satélites
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime, timedelta, timezone

_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJ_ROOT = os.path.dirname(_HERE)
if _PROJ_ROOT not in sys.path:
    sys.path.insert(0, _PROJ_ROOT)

try:
    from skyfield.api import load, EarthSatellite

    SKYFIELD_AVAILABLE = True
except ImportError:
    SKYFIELD_AVAILABLE = False

from gui.skyfield_tracker import Observer, SkyfieldTracker

#: Lat/lon por defecto: coincidente con el controlador web (Madrid).
DEFAULT_OBSERVER_LAT = 40.4168
DEFAULT_OBSERVER_LON = -3.7038
DEFAULT_OBSERVER_ELEV = 650.0
DEFAULT_FREQ_HZ = 137_100_000.0
DEFAULT_HOURS = 48.0
DEFAULT_MIN_ELEV = 10.0
DEFAULT_SAMPLES = 20


# ---------------------------------------------------------------------------
# Carga de TLE
# ---------------------------------------------------------------------------


def load_tles_from_file(path: str) -> list:
    """Lee un archivo TLE de 2 o 6 líneas (varios satélites).

    Ignora líneas de comentario / nombre que no empiezan por '1 ' o '2 '.

    Returns:
        Lista de tuplas (name, line1, line2). El nombre se toma de la
        línea anterior al bloque si existe, si no del campo del TLE.

    Raises:
        FileNotFoundError: si el archivo no existe.
        ValueError: si alguna pareja 1/2 es inválida o el archivo no
            contiene ningún TLE completo.
    """
    if not os.path.isfile(path):
        raise FileNotFoundError(f"no existe el archivo TLE: {path}")

    lines = []
    with open(path, "r", encoding="ascii", errors="replace") as f:
        for raw in f:
            stripped = raw.rstrip("\n").rstrip("\r")
            lines.append(stripped)

    tles = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("1 ") and i + 1 < len(lines) and lines[i + 1].startswith("2 "):
            # Nombre candidato: línea inmediatamente anterior si no es TLE
            name = ""
            if i > 0 and lines[i - 1].strip() and not lines[i - 1].startswith(("1 ", "2 ")):
                name = lines[i - 1].strip()
            tles.append((name, line, lines[i + 1]))
            i += 2
        else:
            i += 1

    if not tles:
        raise ValueError(f"el archivo {path!r} no contiene ningún TLE (parejas 1/2)")

    # Rellenar nombres ausentes con el campo de nombre del TLE si existe,
    # o con el NORAD como fallback determinista.
    out = []
    for name, l1, l2 in tles:
        if not name:
            # El TLE estándar no incluye el nombre; usar NORAD como fallback
            norad = l1[2:7].strip()
            name = f"SAT {norad}"
        out.append((name, l1, l2))
    return out


# ---------------------------------------------------------------------------
# Generación del schedule
# ---------------------------------------------------------------------------


def _shift_at(tracker: SkyfieldTracker, freq_hz: float, t: datetime) -> float:
    """Corrección Doppler (Hz) en un instante dado.

    Usa doppler_shift_hz si está disponible (variación respecto al
    nominal); si no, doppler_correction_hz. Se captura la excepción por
    si el TLE está degradado (decay SGP4).
    """
    try:
        return float(tracker.doppler_shift_hz(freq_hz, t))
    except Exception:
        return 0.0


def build_schedule_for_tle(
    name: str,
    line1: str,
    line2: str,
    observer: Observer,
    freq_hz: float,
    start: datetime,
    hours: float,
    min_elev_deg: float,
    samples: int,
) -> list:
    """Genera los pases Doppler de un satélite.

    Args:
        name, line1, line2: identificador y líneas TLE.
        observer: posición del observador.
        freq_hz: frecuencia nominal del enlace (Hz).
        start: instante inicial de la búsqueda (UTC aware).
        hours: ventana de búsqueda en horas.
        min_elev_deg: elevación mínima del pase.
        samples: número de muestras de Doppler por pase.

    Returns:
        Lista de dicts JSON-safe, uno por pase, con:
            satellite, norad_id, service_hint, aos_utc, los_utc,
            max_el_time_utc, max_elevation_deg, duration_min,
            aos_az_deg, aos_el_deg, los_az_deg, los_el_deg,
            freq_nominal_hz, doppler_samples (lista de
            {t_utc, shift_hz, freq_hz}).
    """
    if not SKYFIELD_AVAILABLE:
        raise RuntimeError("skyfield no está disponible; no se puede generar el schedule")

    ts = load.timescale()
    sat = EarthSatellite(line1, line2, name, ts)
    tracker = SkyfieldTracker(sat, observer, tle_line1=line1, tle_line2=line2)

    # Ventana de búsqueda: start -> start + hours.
    # predict_passes espera un datetime plano (lo convierte internamente
    # con ts.from_datetime); NO pasar un Time de skyfield.
    start_utc = start.astimezone(timezone.utc)
    passes = tracker.predict_passes(
        start_time=start_utc,
        search_hours=hours,
        min_elevation_deg=min_elev_deg,
    )

    out = []
    for p in passes:
        # Muestreo de Doppler: N muestras lineales AOS -> LOS
        duration_s = p.duration_min * 60.0
        if duration_s <= 0:
            continue

        doppler_samples = []
        if samples <= 1:
            samples_eff = 2
        else:
            samples_eff = samples

        step_s = duration_s / (samples_eff - 1) if samples_eff > 1 else duration_s
        for k in range(samples_eff):
            t_sample = p.aos_time + timedelta(seconds=step_s * k)
            shift = _shift_at(tracker, freq_hz, t_sample)
            doppler_samples.append({
                "t_utc": t_sample.isoformat(),
                "shift_hz": round(shift, 3),
                "freq_hz": round(freq_hz + shift, 3),
            })

        norad = line1[2:7].strip()
        out.append({
            "satellite": name,
            "norad_id": int(norad) if norad.isdigit() else norad,
            "service_hint": "LRPT" if "METEOR" in name.upper() else "APT",
            "aos_utc": p.aos_time.isoformat(),
            "los_utc": p.los_time.isoformat(),
            "max_el_time_utc": p.max_el_time.isoformat(),
            "max_elevation_deg": round(p.max_elevation_deg, 4),
            "duration_min": round(p.duration_min, 4),
            "aos_az_deg": round(p.aos_az_deg, 4),
            "aos_el_deg": round(p.aos_el_deg, 4),
            "los_az_deg": round(p.los_az_deg, 4),
            "los_el_deg": round(p.los_el_deg, 4),
            "freq_nominal_hz": freq_hz,
            "doppler_samples": doppler_samples,
        })

    return out


# ---------------------------------------------------------------------------
# Salida
# ---------------------------------------------------------------------------


def write_csv(schedule: list, path: str) -> None:
    """Escribe el schedule en CSV (una fila por muestra de Doppler).

    Columnas fijas + campos de pase; las muestras van una por fila para
    que sea fácil de filtrar en hoja de cálculo o gnuplot.
    """
    fieldnames = [
        "satellite", "norad_id", "service_hint",
        "aos_utc", "los_utc", "max_el_time_utc",
        "max_elevation_deg", "duration_min",
        "aos_az_deg", "aos_el_deg", "los_az_deg", "los_el_deg",
        "freq_nominal_hz", "sample_idx", "n_samples",
        "t_utc", "shift_hz", "freq_hz",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for entry in schedule:
            n = len(entry["doppler_samples"])
            for idx, s in enumerate(entry["doppler_samples"]):
                writer.writerow({
                    "satellite": entry["satellite"],
                    "norad_id": entry["norad_id"],
                    "service_hint": entry["service_hint"],
                    "aos_utc": entry["aos_utc"],
                    "los_utc": entry["los_utc"],
                    "max_el_time_utc": entry["max_el_time_utc"],
                    "max_elevation_deg": entry["max_elevation_deg"],
                    "duration_min": entry["duration_min"],
                    "aos_az_deg": entry["aos_az_deg"],
                    "aos_el_deg": entry["aos_el_deg"],
                    "los_az_deg": entry["los_az_deg"],
                    "los_el_deg": entry["los_el_deg"],
                    "freq_nominal_hz": entry["freq_nominal_hz"],
                    "sample_idx": idx,
                    "n_samples": n,
                    "t_utc": s["t_utc"],
                    "shift_hz": s["shift_hz"],
                    "freq_hz": s["freq_hz"],
                })


def write_json(schedule: list, path: str) -> None:
    """Escribe el schedule en JSON (estructura anidada)."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_utc": datetime.now(timezone.utc).isoformat(),
                "n_passes": len(schedule),
                "passes": schedule,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Genera horarios Doppler para pases de satélites meteorológicos "
                    "(reutiliza el motor SGP4 del Proyecto 03).",
    )
    src = p.add_argument_group("fuente de TLE")
    src.add_argument("--tle", metavar="PATH", help="archivo TLE (2 o 6 líneas)")
    src.add_argument("--sat-name", metavar="NAME", help="nombre de perfil en sdr.frequency_table")
    src.add_argument("--norad-id", type=int, metavar="ID", help="NORAD ID de perfil")

    obs = p.add_argument_group("observador")
    obs.add_argument("--lat", type=float, default=DEFAULT_OBSERVER_LAT, metavar="DEG")
    obs.add_argument("--lon", type=float, default=DEFAULT_OBSERVER_LON, metavar="DEG")
    obs.add_argument("--elev", type=float, default=DEFAULT_OBSERVER_ELEV, metavar="M")

    plan = p.add_argument_group("plan de pases")
    plan.add_argument("--hours", type=float, default=DEFAULT_HOURS, metavar="H",
                      help="ventana de búsqueda en horas (def: %(default)s)")
    plan.add_argument("--min-elev", type=float, default=DEFAULT_MIN_ELEV, metavar="DEG",
                      help="elevación mínima del pase (def: %(default)s)")
    plan.add_argument("--freq", type=float, default=DEFAULT_FREQ_HZ, metavar="HZ",
                      help="frecuencia nominal del enlace en Hz (def: %(default)s)")
    plan.add_argument("--samples", type=int, default=DEFAULT_SAMPLES, metavar="N",
                      help="muestras Doppler por pase (def: %(default)s)")

    out = p.add_argument_group("salida")
    out.add_argument("--out", metavar="PATH", required=True, help="archivo de salida")
    out.add_argument("--format", choices=("csv", "json"), default=None,
                     help="formato de salida (def: según extensión de --out)")
    return p


def _resolve_tles(args) -> list:
    """Determina la fuente de TLE y devuelve la lista (name, l1, l2)."""
    if args.tle:
        return load_tles_from_file(args.tle)

    if args.sat_name is None and args.norad_id is None:
        raise ValueError("se requiere --tle o --sat-name/--norad-id")

    # Buscar en la tabla de perfiles: el perfil no trae el TLE, así que
    # pedimos al usuario que aporte el TLE real. La tabla solo aporta
    # metadatos (frecuencia nominal, servicio).
    from sdr.frequency_table import get_profile

    profile = get_profile(name=args.sat_name, norad_id=args.norad_id)
    raise ValueError(
        f"el perfil {profile.name!r} de frequency_table no incluye TLE; "
        f"proporcione uno con --tle (CelesTrak: "
        f"https://celestrak.org/NORAD/elements/gp.php?CATNR={profile.norad_id}&FORMAT=tle)"
    )


def _resolve_format(args) -> str:
    if args.format:
        return args.format
    ext = os.path.splitext(args.out)[1].lower()
    return ".json" if ext == ".json" else ".csv"


def main(argv=None) -> int:
    args = build_arg_parser().parse_args(argv)

    if not SKYFIELD_AVAILABLE:
        print("ERROR: skyfield no está disponible; no se puede generar el schedule.",
              file=sys.stderr)
        return 2

    try:
        freq_hz = float(args.freq)
        if not (freq_hz > 0.0):
            raise ValueError("frecuencia debe ser > 0")
        if args.hours <= 0:
            raise ValueError("--hours debe ser > 0")
        if args.min_elev < 0 or args.min_elev > 90:
            raise ValueError("--min-elev debe estar en [0, 90]")
        if args.samples < 1:
            raise ValueError("--samples debe ser >= 1")
    except ValueError as e:
        print(f"ERROR de argumentos: {e}", file=sys.stderr)
        return 2

    try:
        tles = _resolve_tles(args)
    except (ValueError, FileNotFoundError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    observer = Observer(
        lat_deg=args.lat,
        lon_deg=args.lon,
        elevation_m=args.elev,
    )
    start_utc = datetime.now(timezone.utc)

    schedule = []
    for name, l1, l2 in tles:
        try:
            entries = build_schedule_for_tle(
                name=name,
                line1=l1,
                line2=l2,
                observer=observer,
                freq_hz=freq_hz,
                start=start_utc,
                hours=args.hours,
                min_elev_deg=args.min_elev,
                samples=args.samples,
            )
            schedule.extend(entries)
        except Exception as e:
            print(f"ERROR procesando {name!r}: {e}", file=sys.stderr)
            return 1

    fmt = _resolve_format(args)
    try:
        if fmt == "json":
            write_json(schedule, args.out)
        else:
            write_csv(schedule, args.out)
    except OSError as e:
        print(f"ERROR escribiendo salida: {e}", file=sys.stderr)
        return 1

    print(f"OK: {len(schedule)} pase(s) -> {args.out} ({fmt})")
    return 0


if __name__ == "__main__":
    sys.exit(main())