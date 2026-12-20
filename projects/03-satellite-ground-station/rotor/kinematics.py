#!/usr/bin/env python3
"""
kinematics.py
Cinemática del rotor Az/El para la estación terrena de satélites.

Calcula los pasos necesarios entre posiciones Az/El y la trayectoria de
movimiento (velocidad, aceleración, tiempo estimado), incluyendo la
estrategia de camino más corto en azimut (evita girar 359° cuando basta
con girar 1° en sentido contrario).

Proyecto 03 - Estación terrena de satélites
Portfolio de Ingeniería de Telecomunicaciones

No requiere hardware: todo es cálculo matemático puro.
"""
import math
from dataclasses import dataclass
from typing import Literal


# --- Parámetros del rotor (deben coincidir con rotor_firmware.ino) ---

STEPS_PER_OUTPUT_REV = 4076  # pasos completos por vuelta de salida
DEG_PER_STEP = 360.0 / STEPS_PER_OUTPUT_REV  # ~0.088°/paso

# Velocidades del motor (RPM) — deben coincidir con el firmware
NORMAL_SPEED_RPM = 10
HOMING_SPEED_RPM = 5

# Límites del rotor
AZ_MIN = 0.0
AZ_MAX = 360.0
EL_MIN = 0.0
EL_MAX = 90.0


@dataclass
class MovementProfile:
    """Perfil de movimiento entre dos posiciones Az/El."""
    az_start: float
    el_start: float
    az_target: float
    el_target: float
    az_steps: int       # pasos en azimut (puede ser negativo)
    el_steps: int       # pasos en elevación (puede ser negativo)
    az_delta_deg: float # delta angular en azimut (grados)
    el_delta_deg: float # delta angular en elevación (grados)
    az_duration_s: float  # tiempo estimado en azimut (segundos)
    el_duration_s: float  # tiempo estimado en elevación (segundos)
    total_duration_s: float  # tiempo total (ejes en paralelo, toma el máximo)
    shortest_az_path: bool  # si usó el camino más corto en azimut
    az_direction: Literal["cw", "ccw", "none"]  # dirección en azimut
    el_direction: Literal["up", "down", "none"]  # dirección en elevación


def _shortest_az_delta(az_start: float, az_target: float) -> tuple[float, bool]:
    """Calcula el delta angular más corto entre dos azimuts.

    Devuelve (delta_grados, uso_camino_corto).
    El camino más corto evita girar 359° cuando basta con 1° en sentido
    contrario (ej: de 359° a 1° → delta = -2°, no +358°).
    """
    delta = az_target - az_start

    # Normalizar delta a [-180, 180]
    while delta > 180:
        delta -= 360
    while delta <= -180:
        delta += 360

    # Si el delta normalizado difiere del original, usó el camino corto
    shortest = (delta != (az_target - az_start))

    return delta, shortest


def calculate_movement(az_start: float, el_start: float,
                       az_target: float, el_target: float) -> MovementProfile:
    """Calcula el perfil de movimiento entre dos posiciones Az/El.

    Args:
        az_start: Azimut de inicio (grados, [0, 360]).
        el_start: Elevación de inicio (grados, [0, 90]).
        az_target: Azimut objetivo (grados, [0, 360]).
        el_target: Elevación objetivo (grados, [0, 90]).

    Returns:
        MovementProfile con el cálculo completo del movimiento.

    Raises:
        ValueError: Si las coordenadas están fuera de rango.
    """
    if not (AZ_MIN <= az_start <= AZ_MAX):
        raise ValueError(f"az_start {az_start} fuera de [{AZ_MIN}, {AZ_MAX}]")
    if not (EL_MIN <= el_start <= EL_MAX):
        raise ValueError(f"el_start {el_start} fuera de [{EL_MIN}, {EL_MAX}]")
    if not (AZ_MIN <= az_target <= AZ_MAX):
        raise ValueError(f"az_target {az_target} fuera de [{AZ_MIN}, {AZ_MAX}]")
    if not (EL_MIN <= el_target <= EL_MAX):
        raise ValueError(f"el_target {el_target} fuera de [{EL_MIN}, {EL_MAX}]")

    # Delta en azimut (camino más corto)
    az_delta, shortest = _shortest_az_delta(az_start, az_target)
    az_steps = round(az_delta / DEG_PER_STEP)

    # Delta en elevación
    el_delta = el_target - el_start
    el_steps = round(el_delta / DEG_PER_STEP)

    # Duración estimada (segundos): pasos / (RPM * pasos_por_rev / 60)
    # = pasos * 60 / (RPM * pasos_por_rev)
    # = pasos * DEG_PER_STEP / (RPM * 6 / pasos_por_rev * 60) ... simplificando:
    # tiempo = |delta_deg| / (RPM * 360 / 60) = |delta_deg| / (RPM * 6)
    if az_delta != 0:
        az_duration = abs(az_delta) / (NORMAL_SPEED_RPM * 6)
    else:
        az_duration = 0.0

    if el_delta != 0:
        el_duration = abs(el_delta) / (NORMAL_SPEED_RPM * 6)
    else:
        el_duration = 0.0

    total_duration = max(az_duration, el_duration)

    # Dirección
    if abs(az_delta) < 1e-9:
        az_dir = "none"
    else:
        az_dir = "cw" if az_delta > 0 else "ccw"

    if abs(el_delta) < 1e-9:
        el_dir = "none"
    else:
        el_dir = "up" if el_delta > 0 else "down"

    return MovementProfile(
        az_start=az_start,
        el_start=el_start,
        az_target=az_target,
        el_target=el_target,
        az_steps=az_steps,
        el_steps=el_steps,
        az_delta_deg=az_delta,
        el_delta_deg=el_delta,
        az_duration_s=az_duration,
        el_duration_s=el_duration,
        total_duration_s=total_duration,
        shortest_az_path=shortest,
        az_direction=az_dir,
        el_direction=el_dir,
    )


def steps_to_degrees(steps: int) -> float:
    """Convierte pasos de motor a grados de salida."""
    return steps * DEG_PER_STEP


def degrees_to_steps(degrees: float) -> int:
    """Convierte grados de salida a pasos de motor (redondeado)."""
    return round(degrees / DEG_PER_STEP)


def validate_movement(az_start: float, el_start: float,
                      az_target: float, el_target: float) -> list[str]:
    """Valida un movimiento y devuelve una lista de advertencias.

    Las advertencias no son errores, pero ayudan a detectar movimientos
    potencialmente problemáticos (muy largos, muy rápidos, etc.).
    """
    warnings = []

    profile = calculate_movement(az_start, el_start, az_target, el_target)

    if profile.total_duration_s > 120:
        warnings.append(
            f"Movimiento muy largo: {profile.total_duration_s:.1f}s. "
            f"Considera verificar la posición actual antes de mover."
        )

    if profile.shortest_az_path:
        warnings.append(
            f"Camino corto en azimut: {profile.az_start}°→{profile.az_target}° "
            f"usando {profile.az_direction} ({abs(profile.az_delta_deg):.1f}° "
            f"en vez de {abs(profile.az_delta_deg - 360 * (1 if profile.az_direction == 'ccw' else -1)):.1f}°)"
        )

    return warnings


def print_movement(az_start: float, el_start: float,
                   az_target: float, el_target: float) -> None:
    """Imprime un resumen de movimiento legible para humanos."""
    profile = calculate_movement(az_start, el_start, az_target, el_target)

    print(f"Movimiento: ({profile.az_start:.2f}°, {profile.el_start:.2f}°) "
          f"→ ({profile.az_target:.2f}°, {profile.el_target:.2f}°)")
    print(f"  Delta:  AZ {profile.az_delta_deg:+8.3f}°  EL {profile.el_delta_deg:+8.3f}°")
    print(f"  Pasos:  AZ {profile.az_steps:7d}  EL {profile.el_steps:7d}")
    print(f"  Tiempo: AZ {profile.az_duration_s:6.2f}s  EL {profile.el_duration_s:6.2f}s  "
          f"TOTAL {profile.total_duration_s:6.2f}s")
    if profile.shortest_az_path:
        print(f"  ⚡ Camino corto en AZ ({profile.az_direction})")
    print(f"  Dirección: AZ={profile.az_direction}  EL={profile.el_direction}")

    warnings = validate_movement(az_start, el_start, az_target, el_target)
    if warnings:
        print("  Advertencias:")
        for w in warnings:
            print(f"    ⚠ {w}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 5:
        az_s, el_s = float(sys.argv[1]), float(sys.argv[2])
        az_t, el_t = float(sys.argv[3]), float(sys.argv[4])
    else:
        # Ejemplo: de EL=0° (horizonte) a EL=45° (cénit parcial)
        az_s, el_s = 180.0, 0.0
        az_t, el_t = 225.0, 45.0

    print_movement(az_s, el_s, az_t, el_t)

    # Demo: camino más corto
    print("\n--- Camino más corto en azimut ---")
    print_movement(359.0, 30.0, 1.0, 30.0)
    print_movement(1.0, 30.0, 359.0, 30.0)

    # Demo: movimiento nulo
    print("\n--- Movimiento nulo ---")
    print_movement(180.0, 45.0, 180.0, 45.0)

    # Demo: borde de rango
    print("\n--- Borde de rango ---")
    print_movement(0.0, 0.0, 360.0, 90.0)
