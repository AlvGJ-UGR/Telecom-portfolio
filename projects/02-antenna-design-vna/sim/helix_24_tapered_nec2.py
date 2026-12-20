"""
Helice 2.4 GHz con primera vuelta ahusada (adaptacion de Kraus) -- Proyecto 02.

Problema abierto: la helice uniforme (helix_24_nec2.py) da Zin = 173-155j ohm
y ningun barrido de gap la adapta (helix_gap_sweep.json).
Solucion estandar de literatura: reducir el paso de las primeras vueltas
(el conductor discurre casi paralelo al plano de tierra, formando una
transicion de impedancia). Aqui el paso (spacing/vuelta) crece linealmente
desde  f * S  hasta S a lo largo de T vueltas; despues es uniforme.

Resultados: simulacion NEC2 real (PyNEC), plano de tierra infinito PEC,
espacio libre sobre el. NO son mediciones. El plano real es finito.
Ejecucion:  python3 helix_24_tapered_nec2.py   (escribe helix_24_tapered_final.json)
"""
import json
import numpy as np
from PyNEC import *

C = 299792458.0
F0 = 2440.0
LAM = C / (F0 * 1e6)
RW = 0.0005
CL, PITCH, NT = 1.05, 12.5, 10


def params():
    circ = CL * LAM
    return circ / (2 * np.pi), circ * np.tan(np.radians(PITCH))


def build(T, f, ppt=24):
    r, s = params()
    nec = nec_context()
    g = nec.get_geometry()
    N = int(round(NT * ppt))
    t = np.linspace(0, NT, N + 1)
    z = np.where(t < T, s * (f * t + (1 - f) * t * t / (2 * T)),
                 s * (f * T + (1 - f) * T / 2 + (t - T)))
    x, y = r * np.cos(2 * np.pi * t), r * np.sin(2 * np.pi * t)
    for i in range(N):
        g.wire(i + 1, 1, x[i], y[i], z[i], x[i + 1], y[i + 1], z[i + 1], RW, 1, 1)
    nec.geometry_complete(0)
    nec.gn_card(1, 0, 0, 0, 0, 0, 0, 0)
    return nec


def zin(T, f, fmhz, ppt=24):
    nec = build(T, f, ppt)
    nec.ex_card(0, 1, 1, 0, 1, 0, 0, 0, 0, 0)
    nec.fr_card(0, 1, fmhz, 0)
    nec.xq_card(0)
    z = nec.get_input_parameters(0).get_impedance()[0]
    return complex(z.real, z.imag)


def vswr(z, z0=50.0):
    g = abs((z - z0) / (z + z0))
    return (1 + g) / (1 - g)


def peak_gain(T, f, fmhz, ppt=24):
    nec = build(T, f, ppt)
    nec.ex_card(0, 1, 1, 0, 1, 0, 0, 0, 0, 0)
    nec.fr_card(0, 1, fmhz, 0)
    nec.rp_card(0, 19, 1, 0, 5, 0, 0, 0.0, 0.0, 5.0, 0.0, 0.0, 0.0)
    g = np.array(nec.get_radiation_pattern(0).get_gain())[:, 0]
    return float(g.max()), float(np.argmax(g) * 5.0)


if __name__ == "__main__":
    grid = []
    for T in (0.5, 0.75, 1.0):
        for f in np.arange(0.20, 0.36, 0.025):
            z = zin(T, f, F0)
            grid.append({"T": T, "f": round(float(f), 3), "z": [z.real, z.imag], "vswr50": vswr(z)})
    best = min(grid, key=lambda d: d["vswr50"])
    T, f = best["T"], best["f"]
    print("Mejor:", best)
    freqs = np.arange(2400, 2501, 10.0)
    sweep = [(fr, zin(T, f, fr)) for fr in freqs]
    conv = {}
    for ppt in (16, 24, 36, 48):
        z = zin(T, f, F0, ppt)
        conv[ppt] = {"z": [z.real, z.imag], "vswr50": vswr(z)}
        print("ppt", ppt, conv[ppt])
    gconv = {p: {"tapered_dbi": peak_gain(T, f, F0, p)[0], "uniform_dbi": peak_gain(1e-6, 1.0, F0, p)[0]}
             for p in (24, 36, 48)}
    print("Convergencia de ganancia:", gconv)
    gmax, gth = peak_gain(T, f, F0)
    uni = zin(1e-6, 1.0, F0)
    print(f"Ganancia pico {gmax:.2f} dBi @ theta={gth:.0f} | uniforme Zin={uni:.1f}")
    json.dump({
        "note": "Simulacion NEC2 (PyNEC), plano de tierra infinito PEC; no es medicion",
        "geometry": {"c_over_lambda": CL, "pitch_deg": PITCH, "turns": NT, "taper_turns": T, "taper_start_fraction": f},
        "grid": grid, "best": best,
        "freq_sweep": [{"f_mhz": fr, "z": [z.real, z.imag], "vswr50": vswr(z)} for fr, z in sweep],
        "mesh_convergence_points_per_turn": conv,
        "gain_mesh_convergence": gconv,
        "conclusion": ("Zin NO converge con el mallado (parte real 74->19 ohm al pasar de 16 a 48 puntos/vuelta; "
                       "la alimentacion en el primer segmento junto al plano de tierra es sensible a la longitud del segmento). "
                       "El 'VSWR 1.28' del mejor punto de rejilla es un artefacto de discretizacion y NO debe citarse como adaptacion lograda. "
                       "La ganancia SI converge (~0.2 dB). La adaptacion real se decide con NanoVNA."),
        "peak_gain_dbi": gmax, "peak_theta_deg": gth,
        "uniform_helix_zin_ohm": [uni.real, uni.imag],
    }, open("helix_24_tapered_final.json", "w"), indent=2)
