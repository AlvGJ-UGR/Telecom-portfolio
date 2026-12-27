#!/usr/bin/env python3
"""
skyfield_tracker.py
Calculo de posicion orbital usando Skyfield (SGP4 propagacion).
Proporciona Az/El, distancia y prediccion de pases para un satelite
dado un TLE y una posicion de observador.

Proyecto 03 — Estacion terrena de satelites
Portfolio de Ingenieria de Telecomunicaciones

Dependencias: skyfield (pip install skyfield)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from skyfield.api import load, wgs84, EarthSatellite


@dataclass
class SatellitePosition:
    """Posicion actual de un satelite desde la perspectiva del observador."""

    name: str
    timestamp: datetime
    az_deg: float
    el_deg: float
    distance_km: float
    visible: bool
    elevation_km: Optional[float] = None  # altitud sobre el nivel del mar
    doppler_fraction: float = 0.0  # dv/c, para correccion de frecuencia


@dataclass
class PassEvent:
    """Un evento de pase de satelite."""

    aos_time: datetime  # Acquisition of Signal (salida)
    max_el_time: datetime  # Culminacion (maxima elevacion)
    los_time: datetime  # Loss of Signal (puesta)
    max_elevation_deg: float
    duration_min: float
    aos_az_deg: float
    aos_el_deg: float
    los_az_deg: float
    los_el_deg: float


@dataclass
class Observer:
    """Posicion del observador (estacion terrena)."""

    lat_deg: float
    lon_deg: float
    elevation_m: float = 0.0

    @property
    def skyfield_pos(self):
        return wgs84.latlon(self.lat_deg, self.lon_deg, elevation_m=self.elevation_m)


class SkyfieldTracker:
    """Tracker orbital basado en Skyfield (SGP4).

    No reimplementa SGP4: delega en skyfield.api.EarthSatellite,
    que internamente usa el motor SGP4/SDP4 de Vallado.
    """

    def __init__(
        self,
        satellite: EarthSatellite,
        observer: Observer,
        tle_line1: str = "",
        tle_line2: str = "",
    ):
        self.satellite = satellite
        self.observer = observer
        self._ts = load.timescale()
        self._tle_line1 = tle_line1
        self._tle_line2 = tle_line2

    @property
    def name(self) -> str:
        return self.satellite.name

    @property
    def epoch(self) -> str:
        return self.satellite.epoch.utc_strftime()

    @property
    def tle_line1(self) -> str:
        return self._tle_line1

    @property
    def tle_line2(self) -> str:
        return self._tle_line2

    def current_position(self, t: Optional[datetime] = None) -> SatellitePosition:
        """Calcula la posicion actual (Az/El/distancia) del satelite.

        Args:
            t: Momento especifico (UTC). Si es None, usa el tiempo actual.

        Returns:
            SatellitePosition con Az/El/distancia/visibilidad.
        """
        if t is None:
            ts = self._ts.now()
        else:
            ts = self._ts.from_datetime(t)

        obs = self.observer.skyfield_pos
        diff = self.satellite - obs
        alt, az, dist = diff.at(ts).altaz()

        visible = alt.degrees >= 0.0

        # Correccion Doppler: dv/c = v_radial / c
        # Velocidad radial aproximada: d(distance)/dt
        dt = 1.0  # segundo
        if t is not None:
            dt_now = t + __import__("datetime").timedelta(seconds=dt)
            ts_plus = self._ts.from_datetime(dt_now)
        else:
            utc = ts.utc  # CalendarTuple
            ts_plus = self._ts.utc(
                utc.year, utc.month, utc.day,
                utc.hour, utc.minute, utc.second + dt
            )
        diff_plus = self.satellite - obs
        alt_p, az_p, dist_p = diff_plus.at(ts_plus).altaz()
        radial_velocity = dist_p.km - dist.km  # km/s (approx for dt=1s)
        c_kms = 299792.458  # speed of light in km/s
        doppler_frac = radial_velocity / c_kms

        # Altitud sobre el nivel del mar (aproximacion Esferica a partir
        # del rango topocentrico y la elevacion aparente). NOTA: `alt` es
        # un angulo (skyfield Angle), no una distancia; el rango esta en
        # `dist`. Formula (ley del coseno, Tierra esférica R=6371 km):
        #   h = sqrt((R+h_obs)^2 + d^2 + 2 d (R+h_obs) sin(el)) - R
        if visible:
            r_obs_km = 6371.0 + self.observer.elevation_m / 1000.0
            d_km = dist.km
            sin_el = math.sin(math.radians(alt.degrees))
            elev_km = math.sqrt(
                r_obs_km ** 2 + d_km ** 2 + 2.0 * d_km * r_obs_km * sin_el
            ) - r_obs_km
        else:
            elev_km = None

        return SatellitePosition(
            name=self.satellite.name,
            timestamp=t or datetime.now(timezone.utc),
            az_deg=az.degrees,
            el_deg=alt.degrees,
            distance_km=dist.km,
            visible=visible,
            elevation_km=elev_km,
            doppler_fraction=doppler_frac,
        )

    def predict_passes(
        self,
        start_time: Optional[datetime] = None,
        search_hours: float = 48.0,
        min_elevation_deg: float = 10.0,
    ) -> list[PassEvent]:
        """Predice los proximos pases visibles del satelite.

        Args:
            start_time: Momento de inicio de la busqueda (UTC).
            search_hours: Horas hacia adelante para buscar pases.
            min_elevation_deg: Elevacion minima para considerar un pase visible.

        Returns:
            Lista de PassEvent ordenados por tiempo.
        """
        if start_time is None:
            t0 = self._ts.now()
        else:
            t0 = self._ts.from_datetime(start_time)

        t1 = self._ts.tt_jd(t0.tt + search_hours / 24.0)
        observer = self.observer.skyfield_pos

        times, events = self.satellite.find_events(
            observer, t0, t1, altitude_degrees=min_elevation_deg
        )

        if len(times) == 0:
            return []

        passes = []
        i = 0
        while i < len(times) - 2:
            aos_t = times[i]
            max_t = times[i + 1]
            los_t = times[i + 2]

            # Obtener datos de elevacion en culminacion
            diff_max = self.satellite - observer
            alt_max, az_max, _ = diff_max.at(max_t).altaz()

            # Obtener datos en AOS
            diff_aos = self.satellite - observer
            alt_aos, az_aos, _ = diff_aos.at(aos_t).altaz()

            # Obtener datos en LOS
            diff_los = self.satellite - observer
            alt_los, az_los, _ = diff_los.at(los_t).altaz()

            duration = (los_t.utc_datetime().replace(tzinfo=timezone.utc) -
                        aos_t.utc_datetime().replace(tzinfo=timezone.utc)).total_seconds() / 60.0

            passes.append(PassEvent(
                aos_time=aos_t.utc_datetime().replace(tzinfo=timezone.utc),
                max_el_time=max_t.utc_datetime().replace(tzinfo=timezone.utc),
                los_time=los_t.utc_datetime().replace(tzinfo=timezone.utc),
                max_elevation_deg=alt_max.degrees,
                duration_min=duration,
                aos_az_deg=az_aos.degrees,
                aos_el_deg=alt_aos.degrees,
                los_az_deg=az_los.degrees,
                los_el_deg=alt_los.degrees,
            ))

            i += 3

        return passes

    def next_pass(
        self,
        start_time: Optional[datetime] = None,
        min_elevation_deg: float = 10.0,
    ) -> Optional[PassEvent]:
        """Devuelve el proximo pase visible (o None si no hay)."""
        passes = self.predict_passes(start_time, 48.0, min_elevation_deg)
        return passes[0] if passes else None

    def doppler_correction_hz(self, frequency_hz: float,
                              t: Optional[datetime] = None) -> float:
        """Calcula la correccion Doppler en Hz para una frecuencia dada.

        f_corrected = f_original * (1 - dv/c)

        Args:
            frequency_hz: Frecuencia central de recepcion (Hz).
            t: Momento para el calculo (UTC).

        Returns:
            Frecuencia corregida (Hz).
        """
        pos = self.current_position(t)
        corrected = frequency_hz * (1 - pos.doppler_fraction)
        return corrected

    def doppler_shift_hz(self, frequency_hz: float,
                         t: Optional[datetime] = None) -> float:
        """Devuelve el desplazamiento Doppler en Hz (no la frecuencia corregida).

        Args:
            frequency_hz: Frecuencia central (Hz).
            t: Momento para el calculo (UTC).

        Returns:
            Shift en Hz (positivo = hacia arriba, negativo = hacia abajo).
        """
        pos = self.current_position(t)
        return frequency_hz * (-pos.doppler_fraction)
