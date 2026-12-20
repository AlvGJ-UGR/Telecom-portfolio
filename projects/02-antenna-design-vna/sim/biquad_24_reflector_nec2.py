"""
Biquad 2.4GHz WITH reflector -- proper NEC2 wire-grid mesh, built as a real
graph of grid nodes so every crossing shares an exact segment endpoint.

This is the follow-up to biquad_24.py (radiator-only), which explicitly
deferred the reflector because a naive "long crossing wires" mesh is
rejected by NEC2 (wires that cross without sharing a node are not
electrically connected -- see docstring/history in biquad_24.py). Fixed
here by building the mesh as short unit-cell edges between shared nodes,
not long wires that merely pass near each other.
"""
from PyNEC import *
import numpy as np
import json

C = 299792458.0
FREQ_DESIGN_MHZ = 2440.0
WAVELENGTH_M = C / (FREQ_DESIGN_MHZ * 1e6)
WIRE_RADIUS_M = 0.0005
SEGS_PER_SIDE = 5

SIDE_M = 33.07416713935226e-3   # tuned loop side from biquad_24.py
FEED_GAP_M = 3.0e-3


def add_loops(geo, side_m, feed_gap_m, start_tag):
    gap_half = feed_gap_m / 2
    L1 = [(0.0, 0.0, gap_half), (0.0, side_m, gap_half + side_m),
          (0.0, 0.0, gap_half + 2*side_m), (0.0, -side_m, gap_half + side_m),
          (0.0, 0.0, gap_half)]
    L2 = [(0.0, 0.0, -gap_half), (0.0, side_m, -gap_half - side_m),
          (0.0, 0.0, -gap_half - 2*side_m), (0.0, -side_m, -gap_half - side_m),
          (0.0, 0.0, -gap_half)]
    tag = start_tag
    for loop in (L1, L2):
        for i in range(len(loop) - 1):
            x1, y1, z1 = loop[i]
            x2, y2, z2 = loop[i + 1]
            geo.wire(tag, SEGS_PER_SIDE, x1, y1, z1, x2, y2, z2, WIRE_RADIUS_M, 1.0, 1.0)
            tag += 1
    feed_tag = tag
    geo.wire(feed_tag, 1, 0.0, 0.0, -gap_half, 0.0, 0.0, gap_half, WIRE_RADIUS_M, 1.0, 1.0)
    tag += 1
    return tag, feed_tag


def add_reflector_grid(geo, x_pos, width_m, height_m, pitch_m, start_tag, wire_radius_m):
    """Proper grid mesh: nodes on a regular (ny x nz) lattice, edges as
    short 1-segment wires between adjacent nodes only. Every crossing is
    therefore a shared node by construction, not a spatial coincidence."""
    n_y = max(2, int(round(width_m / pitch_m)))
    n_z = max(2, int(round(height_m / pitch_m)))
    ys = np.linspace(-width_m/2, width_m/2, n_y + 1)
    zs = np.linspace(-height_m/2, height_m/2, n_z + 1)

    tag = start_tag
    n_wires = 0
    # Horizontal edges (along Y), for each z row
    for z in zs:
        for i in range(n_y):
            geo.wire(tag, 1, x_pos, ys[i], z, x_pos, ys[i + 1], z, wire_radius_m, 1.0, 1.0)
            tag += 1
            n_wires += 1
    # Vertical edges (along Z), for each y column
    for y in ys:
        for j in range(n_z):
            geo.wire(tag, 1, x_pos, y, zs[j], x_pos, y, zs[j + 1], wire_radius_m, 1.0, 1.0)
            tag += 1
            n_wires += 1
    return tag, n_wires


def build_biquad_with_reflector(side_m, feed_gap_m, refl_dist_m, refl_w_m, refl_h_m, refl_pitch_m):
    nec = nec_context()
    geo = nec.get_geometry()
    next_tag, feed_tag = add_loops(geo, side_m, feed_gap_m, start_tag=1)
    next_tag, n_refl_wires = add_reflector_grid(
        geo, -refl_dist_m, refl_w_m, refl_h_m, refl_pitch_m, next_tag, WIRE_RADIUS_M
    )
    nec.geometry_complete(0)
    nec.gn_card(-1, 0, 0, 0, 0, 0, 0, 0)
    return nec, feed_tag, n_refl_wires


def impedance_and_pattern(side_m, feed_gap_m, refl_dist_m, refl_w_m, refl_h_m, refl_pitch_m, freq_mhz):
    nec, feed_tag, n_refl = build_biquad_with_reflector(
        side_m, feed_gap_m, refl_dist_m, refl_w_m, refl_h_m, refl_pitch_m
    )
    nec.ex_card(0, feed_tag, 1, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    nec.fr_card(0, 1, freq_mhz, 0.0)
    nec.xq_card(0)
    ipt = nec.get_input_parameters(0)
    z = ipt.get_impedance()[0]
    zc = complex(z.real, z.imag)

    nec2, feed_tag2, _ = build_biquad_with_reflector(
        side_m, feed_gap_m, refl_dist_m, refl_w_m, refl_h_m, refl_pitch_m
    )
    nec2.ex_card(0, feed_tag2, 1, 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    nec2.fr_card(0, 1, freq_mhz, 0.0)
    nec2.rp_card(0, 1, 73, 0, 5, 0, 0, 90.0, 0.0, 0.0, 5.0, 0.0, 0.0)
    rp = nec2.get_radiation_pattern(0)
    gains_db = np.array(rp.get_gain())[0]
    phi = np.arange(0, 365, 5.0)[: len(gains_db)]
    return zc, n_refl, phi, gains_db


def vswr(z, z0=50.0):
    gamma = abs((z - z0) / (z + z0))
    return np.inf if gamma >= 1 else (1 + gamma) / (1 - gamma)


if __name__ == "__main__":
    refl_dist = 0.22 * WAVELENGTH_M      # ~0.22 lambda, standard biquad starting point
    refl_w = 85e-3
    refl_h = 145e-3
    refl_pitch = 0.09 * WAVELENGTH_M     # ~11mm, < 0.1 lambda guideline

    print(f"Reflector: dist={refl_dist*1000:.1f}mm, size={refl_w*1000:.0f}x{refl_h*1000:.0f}mm, "
          f"pitch={refl_pitch*1000:.1f}mm")

    z, n_refl, phi, gains = impedance_and_pattern(
        SIDE_M, FEED_GAP_M, refl_dist, refl_w, refl_h, refl_pitch, FREQ_DESIGN_MHZ
    )
    print(f"Reflector mesh: {n_refl} wire segments")
    print(f"Zin with reflector @ {FREQ_DESIGN_MHZ}MHz: {z.real:.2f} + {z.imag:.2f}j ohm, VSWR50={vswr(z):.2f}")

    peak_idx = int(np.argmax(gains))
    peak_gain = gains[peak_idx]
    peak_phi = phi[peak_idx]
    back_idx = int(np.argmin(np.abs(phi - ((peak_phi + 180) % 360))))
    fb_db = peak_gain - gains[back_idx]
    print(f"Peak gain: {peak_gain:.2f} dBi at phi={peak_phi:.0f} deg, F/B={fb_db:.2f} dB")

    for p, g in zip(phi, gains):
        if p % 30 == 0:
            print(f"  phi={p:5.0f}  gain={g:6.2f} dBi")
