"""
3-element Yagi-Uda antenna for 868 MHz (EU ISM band, 863-870 MHz),
modelled and simulated in NEC2 (via PyNEC / necpp) -- Project 02.

Real NEC2 simulation, not fabricated numbers. Starting dimensions come from
classic Yagi design ratios (reflector ~1.05x driven, director ~0.95x driven,
~0.2 lambda element spacing -- standard starting point cited across ham radio
antenna design literature, e.g. ARRL Antenna Book style heuristics). Final
dimensions here are NOT taken from that heuristic blindly: the driven element
is re-tuned against the actual NEC2-simulated reactance until resonance
(Xin ~ 0) at 868 MHz, which is the simulate-and-iterate methodology this
portfolio uses throughout (see antenna_design.md in Project 01 for the same
philosophy applied by hand instead of by simulation).
"""
from PyNEC import *
import numpy as np
import json

C = 299792458.0
FREQ_DESIGN_MHZ = 868.0
WAVELENGTH_M = C / (FREQ_DESIGN_MHZ * 1e6)
WIRE_RADIUS_M = 0.001  # 2 mm diameter copper rod/wire, consistent with the
                        # wire gauge already used elsewhere in the portfolio
                        # (Project 01 ground-plane: 1-1.5mm; slightly thicker
                        # here for a longer, self-supporting boom element)
SEGS_PER_ELEMENT = 21   # odd -> exact center segment exists for the feed


def build_yagi(refl_len_m, driven_len_m, dir_len_m, refl_sp_m, dir_sp_m):
    """Boom along X. Elements along Y, centered on the boom axis (Z=0).
    Free-space model: boom/mast structure and dielectric supports are not
    modelled (standard simplification at this design stage, same assumption
    used for the QFH design in Project 03)."""
    nec = nec_context()
    geo = nec.get_geometry()
    x_refl = 0.0
    x_driven = refl_sp_m
    x_dir = refl_sp_m + dir_sp_m

    geo.wire(1, SEGS_PER_ELEMENT, x_refl, -refl_len_m / 2, 0.0,
             x_refl, refl_len_m / 2, 0.0, WIRE_RADIUS_M, 1.0, 1.0)
    geo.wire(2, SEGS_PER_ELEMENT, x_driven, -driven_len_m / 2, 0.0,
             x_driven, driven_len_m / 2, 0.0, WIRE_RADIUS_M, 1.0, 1.0)
    geo.wire(3, SEGS_PER_ELEMENT, x_dir, -dir_len_m / 2, 0.0,
             x_dir, dir_len_m / 2, 0.0, WIRE_RADIUS_M, 1.0, 1.0)
    nec.geometry_complete(0)
    nec.gn_card(-1, 0, 0, 0, 0, 0, 0, 0)  # free space
    return nec


def feed_segment():
    return (SEGS_PER_ELEMENT + 1) // 2  # center segment, e.g. 11 for 21 segs


def impedance_at(refl_len_m, driven_len_m, dir_len_m, refl_sp_m, dir_sp_m, freq_mhz):
    nec = build_yagi(refl_len_m, driven_len_m, dir_len_m, refl_sp_m, dir_sp_m)
    nec.ex_card(0, 2, feed_segment(), 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    nec.fr_card(0, 1, freq_mhz, 0.0)
    nec.xq_card(0)
    ipt = nec.get_input_parameters(0)
    z = ipt.get_impedance()[0]
    return complex(z.real, z.imag)


def reflection_coeff(z, z0=50.0):
    return (z - z0) / (z + z0)


def vswr(z, z0=50.0):
    gamma = abs(reflection_coeff(z, z0))
    if gamma >= 1.0:
        return np.inf
    return (1 + gamma) / (1 - gamma)


def tune_driven_length(refl_len_m, dir_len_m, refl_sp_m, dir_sp_m, freq_mhz,
                        start_len_m, tol_ohm=0.5, max_iter=40):
    """Bisection-style search on driven element length to bring the
    NEC2-simulated reactance Xin to ~0 at the design frequency (resonance)."""
    lo = start_len_m * 0.85
    hi = start_len_m * 1.15
    z_lo = impedance_at(refl_len_m, lo, dir_len_m, refl_sp_m, dir_sp_m, freq_mhz)
    z_hi = impedance_at(refl_len_m, hi, dir_len_m, refl_sp_m, dir_sp_m, freq_mhz)
    # Longer element -> more inductive (higher X). Expect z_lo.imag < z_hi.imag
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        z_mid = impedance_at(refl_len_m, mid, dir_len_m, refl_sp_m, dir_sp_m, freq_mhz)
        if abs(z_mid.imag) < tol_ohm:
            return mid, z_mid
        if z_mid.imag < 0:
            lo = mid
        else:
            hi = mid
    return mid, z_mid


def far_field_gain_fb(refl_len_m, driven_len_m, dir_len_m, refl_sp_m, dir_sp_m, freq_mhz):
    """Azimuth-plane (XY, theta=90) radiation pattern -> peak gain and
    front-to-back ratio. Boom points along +X, so forward = phi=0, back = phi=180."""
    nec = build_yagi(refl_len_m, driven_len_m, dir_len_m, refl_sp_m, dir_sp_m)
    nec.ex_card(0, 2, feed_segment(), 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    nec.fr_card(0, 1, freq_mhz, 0.0)
    # rp_card: theta fixed at 90 (horizontal plane), phi swept 0..360 in 5 deg steps
    nec.rp_card(0, 1, 73, 0, 5, 0, 0, 90.0, 0.0, 0.0, 5.0, 0.0, 0.0)
    rp = nec.get_radiation_pattern(0)
    gains_db = np.array(rp.get_gain())[0]  # shape (n_theta=1, n_phi) -> take the theta=90 row
    phi = np.arange(0, 365, 5.0)[: len(gains_db)]
    peak_idx = int(np.argmax(gains_db))
    peak_gain = gains_db[peak_idx]
    peak_phi = phi[peak_idx]
    back_idx = int(np.argmin(np.abs(phi - ((peak_phi + 180) % 360))))
    fb_ratio_db = peak_gain - gains_db[back_idx]
    return peak_gain, peak_phi, fb_ratio_db, phi, gains_db


if __name__ == "__main__":
    # --- Starting dimensions from classic Yagi ratios (see module docstring) ---
    driven_start = 0.473 * WAVELENGTH_M
    refl_len = 1.05 * driven_start
    dir_len = 0.95 * driven_start
    refl_sp = 0.20 * WAVELENGTH_M
    dir_sp = 0.20 * WAVELENGTH_M

    print(f"lambda @ {FREQ_DESIGN_MHZ} MHz = {WAVELENGTH_M*1000:.2f} mm")
    print(f"Starting dims (mm): refl={refl_len*1000:.2f} driven={driven_start*1000:.2f} "
          f"dir={dir_len*1000:.2f} refl_sp={refl_sp*1000:.2f} dir_sp={dir_sp*1000:.2f}")

    z_start = impedance_at(refl_len, driven_start, dir_len, refl_sp, dir_sp, FREQ_DESIGN_MHZ)
    print(f"Zin with starting dims @ {FREQ_DESIGN_MHZ} MHz: {z_start.real:.2f} + {z_start.imag:.2f}j ohm "
          f"(VSWR50 = {vswr(z_start):.2f})")

    driven_tuned, z_tuned = tune_driven_length(
        refl_len, dir_len, refl_sp, dir_sp, FREQ_DESIGN_MHZ, driven_start
    )
    print(f"Tuned driven length: {driven_tuned*1000:.2f} mm "
          f"-> Zin = {z_tuned.real:.2f} + {z_tuned.imag:.2f}j ohm "
          f"(VSWR50 = {vswr(z_tuned):.2f})")

    peak_gain, peak_phi, fb_db, phi, gains = far_field_gain_fb(
        refl_len, driven_tuned, dir_len, refl_sp, dir_sp, FREQ_DESIGN_MHZ
    )
    print(f"Peak gain: {peak_gain:.2f} dBi at phi={peak_phi:.0f} deg, "
          f"front-to-back ratio: {fb_db:.2f} dB")

    # --- VSWR sweep across the EU 868 MHz ISM band (863-870 MHz) + margin ---
    freqs = np.linspace(850.0, 890.0, 41)
    zs = [impedance_at(refl_len, driven_tuned, dir_len, refl_sp, dir_sp, f) for f in freqs]
    vswrs = [vswr(z) for z in zs]

    results = {
        "freq_design_mhz": FREQ_DESIGN_MHZ,
        "wavelength_mm": WAVELENGTH_M * 1000,
        "wire_diameter_mm": WIRE_RADIUS_M * 2 * 1000,
        "elements_mm": {
            "reflector": refl_len * 1000,
            "driven_start": driven_start * 1000,
            "driven_tuned": driven_tuned * 1000,
            "director": dir_len * 1000,
        },
        "spacing_mm": {
            "reflector_to_driven": refl_sp * 1000,
            "driven_to_director": dir_sp * 1000,
        },
        "impedance_start_ohm": [z_start.real, z_start.imag],
        "impedance_tuned_ohm": [z_tuned.real, z_tuned.imag],
        "vswr_start": vswr(z_start),
        "vswr_tuned": vswr(z_tuned),
        "peak_gain_dbi": peak_gain,
        "peak_gain_phi_deg": peak_phi,
        "front_to_back_db": fb_db,
        "vswr_sweep_freq_mhz": freqs.tolist(),
        "vswr_sweep_vswr": [float(v) for v in vswrs],
        "pattern_phi_deg": phi.tolist(),
        "pattern_gain_dbi": gains.tolist(),
    }
    with open("/home/claude/necwork/yagi_868_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("Saved results to yagi_868_results.json")
