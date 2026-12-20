"""
satellite_tracker.py
Cliente de seguimiento standalone: calcula la posicion Az/El real de un
satelite concreto (TLE + ubicacion del observador) y se la manda al rotor
via el protocolo rotctld, hablando directamente con rotctld_bridge.py.

Proyecto 03 - Estacion terrena de satelites
Portfolio de Ingenieria de Telecomunicaciones

POR QUE EXISTE ESTE SCRIPT (no duplica a Gpredict, lo complementa):
La arquitectura de este proyecto ya decidio (ver rotor_design.md,
DECISIONS.md) delegar la prediccion orbital en Gpredict en vez de
reimplementarla. Este script no reemplaza esa decision ni reimplementa
SGP4: usa Skyfield (libreria estandar de la comunidad de astrodinamica en
Python, no un calculo propio) exactamente para el mismo proposito con el
que ya se usa Gpredict. Su valor real es distinto y complementario:

  - Permite apuntar el rotor a un satelite concreto por linea de comandos
    o script, sin necesitar la GUI de Gpredict abierta -- util para
    automatizar capturas, para pruebas de banco, o para integrarlo en
    otro pipeline (p.ej. lanzar automaticamente noaa-apt/SatDump al
    empezar un pase).
  - Sirve como prueba de integracion end-to-end del propio protocolo
    rotctld_bridge.py con un cliente real (no solo el modo --demo
    interno), verificando la tuberia completa: calculo orbital -> TCP
    rotctld -> puente -> firmware.

Requiere: skyfield (pip install skyfield)

Uso:
    # Apuntar continuamente a la ISS hasta que se ponga por el horizonte,
    # contra un rotctld_bridge.py --demo ya corriendo en localhost:4533
    python3 satellite_tracker.py --tle-file iss.tle --lat 40.4168 --lon -3.7038 \
        --elevation-m 650 --rotctld-host localhost --rotctld-port 4533

    # Solo calcular y mostrar Az/El sin conectar a ningun rotor (dry-run)
    python3 satellite_tracker.py --tle-file iss.tle --lat 40.4168 --lon -3.7038 \
        --dry-run

    # Predecir el proximo pase visible sin hacer seguimiento
    python3 satellite_tracker.py --tle-file iss.tle --lat 40.4168 --lon -3.7038 \
        --predict-next-pass
"""
import argparse
import socket
import sys
import time
from datetime import timedelta

from skyfield.api import load, wgs84, EarthSatellite


def parse_args():
    p = argparse.ArgumentParser(description="Seguimiento de un satelite concreto via rotctld")
    p.add_argument("--tle-file", type=str, required=True,
                    help="Fichero con el TLE (2 o 3 lineas) del satelite a seguir")
    p.add_argument("--sat-name", type=str, default=None,
                    help="Nombre del satelite si el fichero TLE contiene varios (formato 3LE)")
    p.add_argument("--lat", type=float, required=True, help="Latitud del observador (grados)")
    p.add_argument("--lon", type=float, required=True, help="Longitud del observador (grados)")
    p.add_argument("--elevation-m", type=float, default=0.0, help="Altitud del observador sobre el nivel del mar (m)")
    p.add_argument("--rotctld-host", type=str, default="localhost")
    p.add_argument("--rotctld-port", type=int, default=4533)
    p.add_argument("--interval", type=float, default=2.0,
                    help="Segundos entre actualizaciones de posicion durante el seguimiento")
    p.add_argument("--min-elevation", type=float, default=0.0,
                    help="Elevacion minima (grados) para considerar el satelite visible y mandar posicion")
    p.add_argument("--max-duration", type=float, default=3600.0,
                    help="Duracion maxima de seguimiento en segundos, por si el pase no termina de detectarse")
    p.add_argument("--dry-run", action="store_true",
                    help="Solo calcula y muestra Az/El, no se conecta a ningun rotctld")
    p.add_argument("--predict-next-pass", action="store_true",
                    help="En vez de seguir, calcula y muestra el proximo pase visible (AOS/LOS/culminacion) y termina")
    p.add_argument("--search-hours", type=float, default=48.0,
                    help="Horas hacia adelante en las que buscar el proximo pase (con --predict-next-pass)")
    return p.parse_args()


def load_satellite(tle_file, sat_name, ts):
    with open(tle_file) as f:
        lines = [l.rstrip("\n") for l in f if l.strip()]

    if sat_name:
        for i, line in enumerate(lines):
            if line.strip() == sat_name or sat_name in line:
                line1, line2 = lines[i + 1], lines[i + 2]
                return EarthSatellite(line1, line2, line.strip(), ts)
        raise ValueError(f"No se encontro '{sat_name}' en {tle_file}")

    # Sin nombre: aceptar 2LE (2 lineas) o 3LE (nombre + 2 lineas), usando
    # el primer satelite del fichero
    if lines[0].startswith("1 ") and lines[1].startswith("2 "):
        return EarthSatellite(lines[0], lines[1], "SAT", ts)
    return EarthSatellite(lines[1], lines[2], lines[0].strip(), ts)


class RotctldClient:
    """Cliente TCP minimo del protocolo rotctld -- lo mismo que hace
    Gpredict al hablar con rotctld_bridge.py, aqui como cliente propio
    para poder automatizar el seguimiento sin la GUI."""

    def __init__(self, host, port, timeout=5.0):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.buf = self.sock.makefile("rwb")

    def set_pos(self, az, el):
        self.buf.write(f"P {az:.2f} {el:.2f}\n".encode())
        self.buf.flush()
        resp = self.buf.readline().decode(errors="ignore").strip()
        return resp

    def close(self):
        self.sock.close()


def predict_next_pass(sat, observer, ts, min_elevation, search_hours):
    t0 = ts.now()
    t1 = ts.tt_jd(t0.tt + search_hours / 24.0)
    times, events = sat.find_events(observer, t0, t1, altitude_degrees=min_elevation)
    if len(times) == 0:
        print(f"No se ha encontrado ningun pase por encima de {min_elevation} deg "
              f"en las proximas {search_hours}h.")
        return None

    names = ("AOS (salida)", "Culminacion (max elevacion)", "LOS (puesta)")
    print(f"Proximos eventos (elevacion minima {min_elevation} deg):")
    for ti, event in zip(times, events):
        diff = sat - observer
        alt, az, _ = diff.at(ti).altaz()
        print(f"  {names[event]:28s} {ti.utc_strftime('%Y-%m-%d %H:%M:%S UTC')}  "
              f"az={az.degrees:6.1f} deg  el={alt.degrees:5.1f} deg")
    return times, events


def track(sat, observer, ts, args):
    diff = sat - observer
    client = None
    if not args.dry_run:
        client = RotctldClient(args.rotctld_host, args.rotctld_port)
        print(f"Conectado a rotctld en {args.rotctld_host}:{args.rotctld_port}")

    print(f"Siguiendo {sat.name} -- Ctrl+C para parar. "
          f"Intervalo {args.interval}s, elevacion minima {args.min_elevation} deg.")

    t_start = time.monotonic()
    was_visible = False
    try:
        while time.monotonic() - t_start < args.max_duration:
            t = ts.now()
            alt, az, dist = diff.at(t).altaz()
            visible = alt.degrees >= args.min_elevation

            ts_str = t.utc_strftime("%H:%M:%S")
            if visible:
                was_visible = True
                if client is not None:
                    resp = client.set_pos(az.degrees, alt.degrees)
                    print(f"[{ts_str}] az={az.degrees:6.2f} el={alt.degrees:5.2f} "
                          f"dist={dist.km:7.1f}km -> rotctld: {resp}")
                else:
                    print(f"[{ts_str}] (dry-run) az={az.degrees:6.2f} el={alt.degrees:5.2f} "
                          f"dist={dist.km:7.1f}km")
            else:
                print(f"[{ts_str}] {sat.name} bajo el horizonte de seguimiento "
                      f"(el={alt.degrees:5.2f} < {args.min_elevation} deg)")
                if was_visible:
                    print("Pase terminado (elevacion volvio a caer por debajo del minimo).")
                    break

            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nSeguimiento interrumpido por el usuario.")
    finally:
        if client is not None:
            client.close()


def main():
    args = parse_args()
    ts = load.timescale()
    sat = load_satellite(args.tle_file, args.sat_name, ts)
    observer = wgs84.latlon(args.lat, args.lon, elevation_m=args.elevation_m)

    print(f"Satelite: {sat.name}")
    print(f"Epoch del TLE: {sat.epoch.utc_strftime()}")
    age_days = ts.now().tt - sat.epoch.tt
    if abs(age_days) > 5:
        print(f"[AVISO] El TLE tiene {age_days:.1f} dias de antiguedad respecto a ahora -- "
              f"la precision de SGP4 se degrada con el tiempo, ver docs/tle_update.md. "
              f"Considera actualizar el fichero TLE antes de un pase real.")

    if args.predict_next_pass:
        predict_next_pass(sat, observer, ts, args.min_elevation, args.search_hours)
        return

    track(sat, observer, ts, args)


if __name__ == "__main__":
    main()
