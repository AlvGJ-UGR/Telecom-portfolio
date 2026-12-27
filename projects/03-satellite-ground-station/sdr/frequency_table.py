#!/usr/bin/env python3
"""
frequency_table.py — Tabla de perfiles de servicio para la Fase G (SDR).

Centraliza los datos de los satélites objetivo del Proyecto 03 con
trazabilidad del origen de cada dato:

  * Parámetros de señal (velocidad de símbolo, modulación): verificados
    contra los artículos Wikipedia "Automatic picture transmission" (APT)
    y "Meteor-M" (LRPT), consulta 2026-12-26. Detalle y citas en
    sdr/reception_chain_design.md.
  * Frecuencias centrales por satélite: conocimiento comunitario; NO figuran
    en las fuentes primarias anteriores. Cada perfil las marca con
    freq_status="community-unverified" -> VERIFICAR ANTES DE USAR en
    recepción real (ver reception_chain_design.md, sección 2).

Nota de acoplamiento: este módulo es intencionalmente independiente de
gui.* y de skyfield (solo datos puros) para poder testearse en cualquier
entorno. La regla de validación de frecuencia duplica de forma deliberada
gui.controller.validate_freq (ver .ai/DECISIONS.md).

Proyecto 03 — Estación terrena de satélites
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Optional

#: Vocabulario controlado para SatelliteProfile.status
STATUS_VALUES = ("active", "inactive", "decommissioned", "unknown")

#: Vocabulario controlado para SatelliteProfile.freq_status
FREQ_STATUS_VALUES = ("community-unverified", "verified")

#: Servicios soportados por la tabla
SERVICE_VALUES = ("APT", "LRPT")


@dataclass(frozen=True)
class SatelliteProfile:
    """Perfil de servicio de un satélite objetivo.

    Attributes:
        name: nombre operativo (clave de lookup case-insensitive).
        norad_id: identificador NORAD (clave alternativa de lookup).
        service: "APT" o "LRPT".
        center_freq_hz: frecuencia central nominal en Hz. OJO: valor
            comunitario sin verificar primariamente (ver freq_status).
        freq_status: estado de verificación de la frecuencia.
        status: estado del servicio ("active" | "inactive" |
            "decommissioned" | "unknown").
        status_note: nota textual con la evidencia del estado.
        modulation: descripción de la modulación del servicio.
        symbol_rate_baud: velocidad de símbolo en baudios (None si no
            aplica o no está verificada).
    """

    name: str
    norad_id: int
    service: str
    center_freq_hz: float
    freq_status: str
    status: str
    status_note: str
    modulation: str
    symbol_rate_baud: Optional[int]


#: Registro de perfiles. Las frecuencias centrales son conocimiento
#: comunitario (freq_status="community-unverified"): verificar antes de usar.
_PROFILES: tuple = (
    SatelliteProfile(
        name="METEOR-M2 3",
        norad_id=57166,
        service="LRPT",
        center_freq_hz=137_100_000.0,
        freq_status="community-unverified",
        status="active",
        status_note=(
            "TLE operativo verificado en CelesTrak el 2026-12-26 "
            "(epoch 26359.77, i=98.58°, mm=14.24)"
        ),
        modulation="LRPT: QPSK 80 kBaud en la banda de 137 MHz",
        symbol_rate_baud=80_000,
    ),
    SatelliteProfile(
        name="METEOR-M2 4",
        norad_id=59051,
        service="LRPT",
        center_freq_hz=137_900_000.0,
        freq_status="community-unverified",
        status="active",
        status_note=(
            "TLE operativo verificado en CelesTrak el 2026-12-26 "
            "(epoch 26357.19, i=98.73°, mm=14.22)"
        ),
        modulation="LRPT: QPSK 80 kBaud en la banda de 137 MHz",
        symbol_rate_baud=80_000,
    ),
    SatelliteProfile(
        name="METEOR-M2",
        norad_id=40069,
        service="LRPT",
        center_freq_hz=137_100_000.0,
        freq_status="community-unverified",
        status="unknown",
        status_note="estado del servicio no verificado a 2026-12-26",
        modulation="LRPT: QPSK 80 kBaud en la banda de 137 MHz",
        symbol_rate_baud=80_000,
    ),
    SatelliteProfile(
        name="METEOR-M2 2",
        norad_id=44387,
        service="LRPT",
        center_freq_hz=137_900_000.0,
        freq_status="community-unverified",
        status="unknown",
        status_note="estado del servicio no verificado a 2026-12-26",
        modulation="LRPT: QPSK 80 kBaud en la banda de 137 MHz",
        symbol_rate_baud=80_000,
    ),
    SatelliteProfile(
        name="NOAA-15",
        norad_id=25338,
        service="APT",
        center_freq_hz=137_620_000.0,
        freq_status="community-unverified",
        status="decommissioned",
        status_note=(
            "Último satélite con APT; desmantelado el 2025-08-19 "
            "(mensaje NOAA OSPO MSG_20250819_1547, vía Wikipedia APT)"
        ),
        modulation="APT: AM 2400 Hz subcarrier sobre FM, 2 líneas/s",
        symbol_rate_baud=4160,
    ),
    SatelliteProfile(
        name="NOAA-18",
        norad_id=28654,
        service="APT",
        center_freq_hz=137_912_500.0,
        freq_status="community-unverified",
        status="inactive",
        status_note=(
            "sin transmisión APT según el estado global verificado "
            "el 2026-12-26 (Wikipedia APT: no hay satélites con APT)"
        ),
        modulation="APT: AM 2400 Hz subcarrier sobre FM, 2 líneas/s",
        symbol_rate_baud=4160,
    ),
    SatelliteProfile(
        name="NOAA-19",
        norad_id=33591,
        service="APT",
        center_freq_hz=137_100_000.0,
        freq_status="community-unverified",
        status="inactive",
        status_note=(
            "sin transmisión APT según el estado global verificado "
            "el 2026-12-26 (Wikipedia APT: no hay satélites con APT)"
        ),
        modulation="APT: AM 2400 Hz subcarrier sobre FM, 2 líneas/s",
        symbol_rate_baud=4160,
    ),
)


def validate_freq(value) -> float:
    """Valida una frecuencia de recepción en Hz.

    Regla idéntica a gui.controller.validate_freq (finita y > 0). Se
    duplica de forma deliberada para mantener sdr/ desacoplado del
    paquete gui (ver .ai/DECISIONS.md).

    Raises:
        ValueError: si la frecuencia no es finita o no es > 0 Hz.
    """
    v = float(value)
    if not (v > 0.0) or v == float("inf"):
        raise ValueError(f"frecuencia debe ser finita y > 0 Hz: {v}")
    return v


def list_profiles(
    service: Optional[str] = None,
    active_only: bool = False,
) -> list:
    """Devuelve los perfiles registrados, opcionalmente filtrados.

    Args:
        service: si se indica, filtra por servicio ("APT" | "LRPT").
        active_only: si True, solo perfiles con status="active".

    Returns:
        Lista de SatelliteProfile (en el orden del registro).
    """
    out = []
    for p in _PROFILES:
        if service is not None and p.service != service:
            continue
        if active_only and p.status != "active":
            continue
        out.append(p)
    return out


def get_profile(name: Optional[str] = None, norad_id: Optional[int] = None):
    """Busca un perfil por nombre (case-insensitive) y/o NORAD.

    Raises:
        ValueError: si no se indica ningún criterio, no hay coincidencia
            o el criterio es ambiguo.
    """
    if name is None and norad_id is None:
        raise ValueError("se requiere name o norad_id")

    matches = []
    for p in _PROFILES:
        if name is not None and p.name.lower() == str(name).strip().lower():
            matches.append(p)
        if norad_id is not None and p.norad_id == int(norad_id):
            matches.append(p)

    # Deduplicar preservando orden (name y norad_id pueden apuntar al mismo)
    unique = []
    for p in matches:
        if p not in unique:
            unique.append(p)

    if not unique:
        available = ", ".join(p.name for p in _PROFILES)
        raise ValueError(
            f"perfil no encontrado (name={name!r}, norad_id={norad_id!r}); "
            f"disponibles: {available}"
        )
    if len(unique) > 1:
        names = ", ".join(p.name for p in unique)
        raise ValueError(f"criterio ambiguo: coinciden varios perfiles: {names}")
    return unique[0]


def profile_to_dict(profile) -> dict:
    """Convierte un perfil a dict JSON-safe (para API/exportación)."""
    return asdict(profile)