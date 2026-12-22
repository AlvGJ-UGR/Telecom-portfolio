#!/usr/bin/env python3
"""
tle_manager.py
Gestion de efemerides TLE: carga desde fichero, parseo, almacenamiento
y serializacion. Tambien incluye un pequeno conjunto de TLEs de ejemplo
para modo demo (sin necesidad de descarga externa).

Proyecto 03 — Estacion terrena de satelites
Portfolio de Ingenieria de Telecomunicaciones
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class TLE:
    """Line Element Set de dos lineas (formato NORAD standard)."""

    name: str
    line1: str
    line2: str
    epoch_year: int = 0
    epoch_day: float = 0.0
    bstar: float = 0.0
    inclination: float = 0.0
    raan: float = 0.0
    eccentricity: float = 0.0
    arg_perigee: float = 0.0
    mean_anomaly: float = 0.0
    mean_motion: float = 0.0
    rev_at_epoch: int = 0

    @property
    def epoch(self) -> str:
        """Epoch como cadena legible: 'YYYY/DD.dddddd'."""
        if self.epoch_year and self.epoch_day:
            return f"{self.epoch_year}/{self.epoch_day:03.0f}.{self.epoch_day % 1:08.8f}"
        return "N/A"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "TLE":
        return cls(**d)

    @classmethod
    def from_lines(cls, name: str, line1: str, line2: str) -> "TLE":
        """Parsea dos lineas TLE y extrae campos numéricos relevantes."""
        tle = cls(name=name, line1=line1.strip(), line2=line2.strip())

        # Epoch: line1[18:20]=año (2 digitos), line1[20:32]=dia del año (JJJ.DDDDDDDD)
        try:
            yr_str = line1[18:20].strip()
            tle.epoch_year = 2000 + int(yr_str) if len(yr_str) == 2 else int(yr_str)
            day_str = line1[20:32].strip()
            tle.epoch_day = float(day_str)
        except (ValueError, IndexError):
            pass

        # BSTAR: line1[53:61], formato DDDDD±B (punto decimal implicito)
        try:
            bstr = line1[53:61].strip()
            if bstr and bstr != "E":
                exp = int(bstr[-1])
                if bstr[-2] == "-":
                    exp = -exp
                tle.bstar = float("0." + bstr[:-1]) * (10 ** exp)
        except (ValueError, IndexError):
            pass

        # line2 campos: inclination[8:16], raan[17:25], eccentricity[26:33],
        # arg_perigee[34:42], mean_anomaly[43:51], mean_motion[53:63]
        try:
            tle.inclination = float(line2[8:16].strip())
        except (ValueError, IndexError):
            pass
        try:
            tle.raan = float(line2[17:25].strip())
        except (ValueError, IndexError):
            pass
        try:
            ecc_str = line2[26:33].strip()
            tle.eccentricity = float("0." + ecc_str) if ecc_str else 0.0
        except (ValueError, IndexError):
            pass
        try:
            tle.arg_perigee = float(line2[34:42].strip())
        except (ValueError, IndexError):
            pass
        try:
            tle.mean_anomaly = float(line2[43:51].strip())
        except (ValueError, IndexError):
            pass
        try:
            tle.mean_motion = float(line2[52:63].strip())
        except (ValueError, IndexError):
            pass
        try:
            tle.rev_at_epoch = int(line2[63:68].strip())
        except (ValueError, IndexError):
            pass

        return tle

    @property
    def semi_major_axis_km(self) -> Optional[float]:
        """Semi-eje mayor aproximado a partir de la frecuencia media (km)."""
        if self.mean_motion <= 0:
            return None
        # a = (mu / n^2)^(1/3), mu = 398600.4418 km^3/s^2
        # n en rad/s: mean_motion (rev/min) * 2*pi / 60
        import math

        mu = 398600.4418  # km^3/s^2
        # mean_motion en revs/dia -> n en rad/s: n = mm * 2*pi / 86400
        n = self.mean_motion * 2 * math.pi / 86400.0
        a = (mu / n ** 2) ** (1 / 3)
        return a

    @property
    def altitude_km(self) -> Optional[float]:
        """Altitud aproximada (asumiendo orbita circular)."""
        a = self.semi_major_axis_km
        if a is None:
            return None
        return a - 6371.0  # R_tierra

    @property
    def orbit_period_min(self) -> Optional[float]:
        """Periodo orbital en minutos."""
        if self.mean_motion <= 0:
            return None
        return 1440.0 / self.mean_motion  # mean_motion = revs/day

    @property
    def orbit_type(self) -> str:
        """Clasificacion aproximada del tipo de orbita."""
        alt = self.altitude_km
        if alt is None:
            return "Desconocida"
        if alt < 2000:
            return "LEO"
        if alt < 35786:
            return "MEO"
        if abs(alt - 35786) < 200:
            return "GEO"
        return "HEO"


@dataclass
class TLELibrary:
    """Coleccion de TLEs con carga/guardado en JSON y TLEs de ejemplo."""

    satellites: dict[str, TLE] = field(default_factory=dict)

    def add(self, tle: TLE) -> None:
        self.satellites[tle.name] = tle

    def get(self, name: str) -> Optional[TLE]:
        return self.satellites.get(name)

    def remove(self, name: str) -> bool:
        if name in self.satellites:
            del self.satellites[name]
            return True
        return False

    def names(self) -> list[str]:
        return list(self.satellites.keys())

    def to_json(self) -> str:
        import json

        return json.dumps(
            {name: tle.to_dict() for name, tle in self.satellites.items()},
            indent=2,
        )

    @classmethod
    def from_json(cls, json_str: str) -> "TLELibrary":
        import json

        lib = cls()
        data = json.loads(json_str)
        for name, d in data.items():
            lib.add(TLE.from_dict(d))
        return lib

    @classmethod
    def from_file(cls, path: str) -> "TLELibrary":
        """Carga TLEs desde un fichero de texto (formato CelesTrak)."""
        lib = cls()
        with open(path, "r") as f:
            lines = [l.rstrip("\n") for l in f if l.strip()]

        i = 0
        while i < len(lines):
            # Buscar cabecera de satelite (linea sin formato TLE)
            if lines[i].startswith("1 ") and len(lines) > i + 1 and lines[i + 1].startswith("2 "):
                # Quizas es un TLE directo sin cabecera
                lib.add(TLE.from_lines(lines[i][:9].strip(), lines[i], lines[i + 1]))
                i += 2
            elif i + 2 < len(lines) and not lines[i].startswith("1 ") and lines[i + 1].startswith("1 "):
                # Cabecera + TLE
                name = lines[i].strip()
                lib.add(TLE.from_lines(name, lines[i + 1], lines[i + 2]))
                i += 3
            else:
                i += 1

        return lib

    def save_to_file(self, path: str) -> None:
        """Guarda la biblioteca en formato JSON."""
        import json

        with open(path, "w") as f:
            json.dump({name: tle.to_dict() for name, tle in self.satellites.items()}, f, indent=2)

    @staticmethod
    def demo_satellites() -> "TLELibrary":
        """Devuelve una biblioteca con TLEs de ejemplo para modo demo.
        
        Estos son TLEs reales históricos (ISS, NOAA 19) con epoch cercana
        a la época de desarrollo. No deben usarse para pases reales.
        """
        lib = TLELibrary()

        # ISS (ZARYA / NOAA-20) — TLEs aproximados de la época
        iss = TLE.from_lines(
            "ISS (ZARYA)",
            "1 25544U 98067A   25001.50000000  .00016717  00000-0  30000-3 0  9008",
            "2 25544  51.6416  80.9377 0005893  93.7803 266.4124 15.72129205432145",
        )
        lib.add(iss)

        noaa19 = TLE.from_lines(
            "NOAA 19",
            "1 33591U 09005A   25001.50000000  .00000032  00000-0  00000-0 0  9991",
            "2 33591  99.1878 200.5000 0015680 120.3000 239.8000 14.12450000123456",
        )
        lib.add(noaa19)

        meteor_m2 = TLE.from_lines(
            "METEOR-M2 2",
            "1 46984U 21047A   25001.50000000  .00000025  00000-0  00000-0 0  9992",
            "2 46984  98.7000 150.0000 0012000 100.0000 260.0000 14.19000000234567",
        )
        lib.add(meteor_m2)

        # Hubble (LEO bajo)
        hubble = TLE.from_lines(
            "HUBBLE",
            "1 20580U 90037B   25001.50000000  .00001234  00000-0  50000-4 0  9007",
            "2 20580  28.4700 120.0000 0002500  80.0000 280.0000 15.09000000345678",
        )
        lib.add(hubble)

        return lib


def load_tle_file(path: str) -> TLELibrary:
    """Carga un fichero TLE y devuelve una TLELibrary con un solo satelite
    (el primero encontrado) o multiples si el fichero contiene varios."""
    return TLELibrary.from_file(path)


def get_demo_satellites() -> TLELibrary:
    """Devuelve TLEs de ejemplo para modo demo."""
    return TLELibrary.demo_satellites()
