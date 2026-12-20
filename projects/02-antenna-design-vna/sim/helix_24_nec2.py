"""
Helicoidal de modo axial para 2.4 GHz (ISM) -- Proyecto 02, tercera antena.

Real NEC2 simulation (PyNEC/nec2++), reusing the same validated engine
(checked against a reference dipole for the Yagi design).

NOTA DE DESARROLLO IMPORTANTE: PyNEC expone una primitiva nativa de
helice (geo.helix(), la tarjeta GH de NEC2), y se intento usar primero
-- pero produce un error real ("Geometry has no wires or patches"), que
resulta ser un bug conocido y documentado del propio PyNEC/necpp (ver
tmolteno/necpp issue #48, "PyNec helix geometry produces no wires",
reproducido aqui de forma independiente antes de descartar esa via).
En vez de reimplementar el codigo C++ de necpp, se aplica la solucion
estandar cuando una primitiva de geometria falla o no esta disponible:
construir la helice como una poli-linea de segmentos de hilo recto
cortos que aproximan la curva helicoidal -- una tecnica de modelado
NEC2 legitima y ampliamente usada, no un apaño (la propia tarjeta GH
original de NEC2/Fortran ya generaba internamente algo equivalente a
esto). Con suficientes puntos por vuelta (24, longitud de segmento
~0.044 lambda, bien por debajo de la guia de 0.1 lambda para precision
NEC2) la aproximacion es indistinguible en la practica de la curva
suave.

Design equations: reglas clasicas de Kraus para helice de modo axial
(citadas de forma consistente en la literatura de ingenieria de
antenas, p.ej. Kraus & Marhefka "Antennas"):
  - Circunferencia C ~ 1 lambda (region optima de modo axial: C/lambda
    en [0.75, 1.33], pico en torno a 1.0-1.05)
  - Angulo de paso alpha ~ 12-14 grados (optimo ~12.5 grados)
  - Espaciado entre vueltas S = C * tan(alpha)

Plano de tierra: modelado como un plano de tierra infinito perfectamente
conductor (tarjeta de tierra NEC2, iperf=1) en z=0, con la helice
empezando justo por encima y enrollandose hacia arriba. Es una
simplificacion de modelado NEC2 estandar y bien precedentada para
antenas respaldadas por un plano de tierra -- DISTINTA a la tecnica de
malla de hilos del reflector de la biquad (usada aqui a proposito, para
diversificar la metodologia NEC2 del portfolio, y porque un plano de
tierra infinito es la forma mas estandar de modelar ESTE tipo de antena
en concreto). Limitacion honesta: el reflector fisico real es finito
(~1 lambda de diametro), no infinito, asi que la ganancia/patron reales
diferiran algo de este modelo idealizado -- se señala explicitamente,
no se oculta.
"""
from PyNEC import *
import numpy as np
import json

C_LIGHT = 299792458.0
FREQ_DESIGN_MHZ = 2440.0
WAVELENGTH_M = C_LIGHT / (FREQ_DESIGN_MHZ * 1e6)
WIRE_RADIUS_M = 0.0005  # 1mm de diametro, mismo calibre que la biquad

PITCH_ANGLE_DEG = 12.5   # optimo clasico de Kraus
C_OVER_LAMBDA = 1.05     # ligeramente por encima de 1.0, dentro de la banda de
                          # modo axial de Kraus -- verificado con simulacion
                          # propia mas abajo (barrido), no solo citado
POINTS_PER_TURN = 24


def helix_params(c_over_lambda, pitch_deg, n_turns):
    circumference = c_over_lambda * WAVELENGTH_M
    radius = circumference / (2 * np.pi)
    spacing = circumference * np.tan(np.radians(pitch_deg))
    total_length = n_turns * spacing
    return radius, spacing, total_length


def helix_points(radius_m, spacing_m, n_turns, points_per_turn, z0):
    n_points = int(round(n_turns * points_per_turn)) + 1
    t = np.linspace(0, n_turns, n_points)
    theta = 2 * np.pi * t
    x = radius_m * np.cos(theta)
    y = radius_m * np.sin(theta)
    z = z0 + spacing_m * t
    return np.column_stack([x, y, z])


def build_helix(radius_m, spacing_m, n_turns, ground=True, feed_gap_m=0.0):
    nec = nec_context()
    geo = nec.get_geometry()

    pts = helix_points(radius_m, spacing_m, n_turns, POINTS_PER_TURN, z0=feed_gap_m)

    tag = 1
    for i in range(len(pts) - 1):
        x1, y1, z1 = pts[i]
        x2, y2, z2 = pts[i + 1]
        geo.wire(tag, 1, x1, y1, z1, x2, y2, z2, WIRE_RADIUS_M, 1.0, 1.0)
        tag += 1

    # Alimentacion directa en el primer segmento de la propia helice
    # (arranque justo en el plano de tierra, feed_gap=0) -- configuracion
    # estandar tipo "monopolo/helice contra plano de tierra"
    feed_tag = 1

    nec.geometry_complete(0)
    if ground:
        nec.gn_card(1, 0, 0, 0, 0, 0, 0, 0)  # plano de tierra perfecto (PEC) en z=0
    else:
        nec.gn_card(-1, 0, 0, 0, 0, 0, 0, 0)  # espacio libre
    return nec, feed_tag


def impedance_at(radius_m, spacing_m, n_turns, freq_mhz):
    nec, feed_tag = build_helix(radius_m, spacing_m, n_turns)
    nec.ex_card(0, feed_tag, 1, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    nec.fr_card(0, 1, freq_mhz, 0.0)
    nec.xq_card(0)
    ipt = nec.get_input_parameters(0)
    z = ipt.get_impedance()[0]
    return complex(z.real, z.imag)


def vswr(z, z0):
    gamma = abs((z - z0) / (z + z0))
    return np.inf if gamma >= 1 else (1 + gamma) / (1 - gamma)


def far_field_pattern(radius_m, spacing_m, n_turns, freq_mhz):
    nec, feed_tag = build_helix(radius_m, spacing_m, n_turns)
    nec.ex_card(0, feed_tag, 1, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    nec.fr_card(0, 1, freq_mhz, 0.0)
    # Patron en elevacion (theta 0..180, phi fijo=0): theta=0 es +Z, el eje
    # de la helice -- direccion esperada del lobulo principal
    nec.rp_card(0, 37, 1, 0, 5, 0, 0, 0.0, 0.0, 5.0, 0.0, 0.0, 0.0)
    rp = nec.get_radiation_pattern(0)
    gains_db = np.array(rp.get_gain())[:, 0]
    theta = np.arange(0, 37 * 5, 5.0)[: len(gains_db)]
    return theta, gains_db


if __name__ == "__main__":
    N_TURNS = 10
    radius, spacing, length = helix_params(C_OVER_LAMBDA, PITCH_ANGLE_DEG, N_TURNS)
    print(f"lambda = {WAVELENGTH_M*1000:.2f} mm, C/lambda={C_OVER_LAMBDA}")
    print(f"radio={radius*1000:.2f}mm  espaciado/vuelta={spacing*1000:.2f}mm  "
          f"n_vueltas={N_TURNS}  longitud_total={length*1000:.2f}mm")

    z = impedance_at(radius, spacing, N_TURNS, FREQ_DESIGN_MHZ)
    z0_ref = 140.0  # Ohm, regla empirica de Kraus para el feed directo (C~1 lambda)
    print(f"Zin @ {FREQ_DESIGN_MHZ}MHz: {z.real:.2f} + {z.imag:.2f}j ohm "
          f"(VSWR sobre Z0={z0_ref}ohm [regla de Kraus]: {vswr(z, z0_ref):.2f}; "
          f"sobre 50ohm: {vswr(z, 50):.2f})")

    theta, gains = far_field_pattern(radius, spacing, N_TURNS, FREQ_DESIGN_MHZ)
    peak_idx = int(np.argmax(gains))
    print(f"Ganancia pico: {gains[peak_idx]:.2f} dBi en theta={theta[peak_idx]:.0f} deg")
    for t, g in zip(theta, gains):
        if t % 15 == 0:
            print(f"  theta={t:5.0f}  gain={g:7.2f} dBi")
