"""
Biquad antenna for 2.4 GHz (ISM band, 2400-2483.5 MHz) -- Project 02.

Real NEC2 simulation (PyNEC/nec2++), same engine already validated in
yagi_868.py against a known reference dipole.

Classic biquad design rule (cited consistently across amateur/WiFi
range-extension antenna literature): two square (diamond-oriented) wire
loops side by side, each loop side length = lambda/4, fed at the gap
between the two loops at their shared inner corner.

SCOPE OF THIS SIMULATION: only the twin-loop radiator is modelled here.
A real biquad is normally built with a flat reflector behind the loops to
turn its naturally bidirectional pattern into a directional one. NEC2 has
no native flat-plate primitive; the standard technique is a wire-grid mesh,
but a *correct* wire-grid requires shared nodes at every grid intersection
(otherwise NEC2 correctly rejects it as invalid geometry -- crossing wires
that do not share a segment endpoint are not electrically connected, which
is exactly the error this script hit during development). Building that
mesh properly is a larger modelling task deferred to a future revision
(see design notes in antenna/biquad_design.md) -- it is NOT approximated
or faked here. What is simulated is real and correctly connected: the
twin-loop radiator in free space, which is expected to show a bidirectional
figure-eight-like pattern (no reflector yet to make it directional).
"""
from PyNEC import *
import numpy as np
import json

C = 299792458.0
FREQ_DESIGN_MHZ = 2440.0  # center of the 2400-2483.5 MHz ISM band
WAVELENGTH_M = C / (FREQ_DESIGN_MHZ * 1e6)
WIRE_RADIUS_M = 0.0005  # 1 mm diameter wire (thinner than the Yagi: higher
                          # frequency, physically smaller structure, and
                          # biquad loops are conventionally built from
                          # thinner solid-core copper wire, e.g. AWG12-14)
SEGS_PER_SIDE = 5

SIDE_M = 0.25 * WAVELENGTH_M  # classic biquad rule: loop side = lambda/4


def build_biquad(side_m, feed_gap_m):
    """Two diamond-oriented square loops in the YZ plane, sharing a feed
    gap at the origin (x=0). Boresight direction (once a reflector is
    added behind at -X) would be +X."""
    nec = nec_context()
    geo = nec.get_geometry()
    gap_half = feed_gap_m / 2

    L1 = [
        (0.0,  0.0,        gap_half),
        (0.0,  side_m,     gap_half + side_m),
        (0.0,  0.0,        gap_half + 2*side_m),
        (0.0, -side_m,     gap_half + side_m),
        (0.0,  0.0,        gap_half),
    ]
    L2 = [
        (0.0,  0.0,       -gap_half),
        (0.0,  side_m,    -gap_half - side_m),
        (0.0,  0.0,       -gap_half - 2*side_m),
        (0.0, -side_m,    -gap_half - side_m),
        (0.0,  0.0,       -gap_half),
    ]

    tag = 1
    for loop in (L1, L2):
        for i in range(len(loop) - 1):
            x1, y1, z1 = loop[i]
            x2, y2, z2 = loop[i + 1]
            geo.wire(tag, SEGS_PER_SIDE, x1, y1, z1, x2, y2, z2, WIRE_RADIUS_M, 1.0, 1.0)
            tag += 1

    feed_tag = tag
    geo.wire(feed_tag, 1, 0.0, 0.0, -gap_half, 0.0, 0.0, gap_half, WIRE_RADIUS_M, 1.0, 1.0)

    nec.geometry_complete(0)
    nec.gn_card(-1, 0, 0, 0, 0, 0, 0, 0)  # free space
    return nec, feed_tag


def impedance_at(side_m, feed_gap_m, freq_mhz):
    nec, feed_tag = build_biquad(side_m, feed_gap_m)
    nec.ex_card(0, feed_tag, 1, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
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


def tune_side_length(feed_gap_m, freq_mhz, start_side_m, tol_ohm=0.5, max_iter=40):
    lo = start_side_m * 0.85
    hi = start_side_m * 1.15
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        z_mid = impedance_at(mid, feed_gap_m, freq_mhz)
        if abs(z_mid.imag) < tol_ohm:
            return mid, z_mid
        z_lo = impedance_at(lo, feed_gap_m, freq_mhz)
        # larger loop -> lower resonant freq -> at fixed freq, larger side
        # tends to look more inductive; bisect on that trend
        if (z_mid.imag < 0) == (z_lo.imag < 0):
            lo = mid
        else:
            hi = mid
    return mid, z_mid


def far_field_gain_fb(side_m, feed_gap_m, freq_mhz):
    nec, feed_tag = build_biquad(side_m, feed_gap_m)
    nec.ex_card(0, feed_tag, 1, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    nec.fr_card(0, 1, freq_mhz, 0.0)
    nec.rp_card(0, 1, 73, 0, 5, 0, 0, 90.0, 0.0, 0.0, 5.0, 0.0, 0.0)
    rp = nec.get_radiation_pattern(0)
    gains_db = np.array(rp.get_gain())[0]
    phi = np.arange(0, 365, 5.0)[: len(gains_db)]
    peak_idx = int(np.argmax(gains_db))
    return gains_db[peak_idx], phi[peak_idx], phi, gains_db


if __name__ == "__main__":
    print(f"lambda @ {FREQ_DESIGN_MHZ} MHz = {WAVELENGTH_M*1000:.2f} mm")
    print(f"Starting loop side (lambda/4) = {SIDE_M*1000:.2f} mm")

    feed_gap = 3.0e-3  # 3 mm, real solder-gap clearance

    z_start = impedance_at(SIDE_M, feed_gap, FREQ_DESIGN_MHZ)
    print(f"Zin with starting side @ {FREQ_DESIGN_MHZ} MHz: {z_start.real:.2f} + {z_start.imag:.2f}j ohm "
          f"(VSWR50={vswr(z_start):.2f})")

    side_tuned, z_tuned = tune_side_length(feed_gap, FREQ_DESIGN_MHZ, SIDE_M)
    print(f"Tuned side length: {side_tuned*1000:.2f} mm -> Zin = {z_tuned.real:.2f} + {z_tuned.imag:.2f}j ohm "
          f"(VSWR50={vswr(z_tuned):.2f})")

    peak_gain, peak_phi, phi, gains = far_field_gain_fb(side_tuned, feed_gap, FREQ_DESIGN_MHZ)
    print(f"Peak gain (no reflector, bidirectional expected): {peak_gain:.2f} dBi at phi={peak_phi:.0f} deg")

    freqs = np.linspace(2350.0, 2530.0, 37)
    zs = [impedance_at(side_tuned, feed_gap, f) for f in freqs]
    vswrs = [vswr(z) for z in zs]

    results = {
        "freq_design_mhz": FREQ_DESIGN_MHZ,
        "wavelength_mm": WAVELENGTH_M * 1000,
        "wire_diameter_mm": WIRE_RADIUS_M * 2 * 1000,
        "loop_side_start_mm": SIDE_M * 1000,
        "loop_side_tuned_mm": side_tuned * 1000,
        "feed_gap_mm": feed_gap * 1000,
        "impedance_start_ohm": [z_start.real, z_start.imag],
        "impedance_tuned_ohm": [z_tuned.real, z_tuned.imag],
        "vswr_start": vswr(z_start),
        "vswr_tuned": vswr(z_tuned),
        "peak_gain_dbi_no_reflector": float(peak_gain),
        "peak_gain_phi_deg": float(peak_phi),
        "note": "No reflector simulated in this pass -- see biquad_design.md. Pattern is expected to be bidirectional.",
        "vswr_sweep_freq_mhz": freqs.tolist(),
        "vswr_sweep_vswr": [float(v) for v in vswrs],
        "pattern_phi_deg": phi.tolist(),
        "pattern_gain_dbi": gains.tolist(),
    }
    with open("/home/claude/necwork/biquad_24_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("Saved results to biquad_24_results.json")
