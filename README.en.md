# 📡 RF & Telecommunications Engineering Portfolio

[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)
[![GitHub Pages](https://img.shields.io/github/deployments/AlvGJ-UGR/Telecom-portfolio/github-pages?label=pages)](https://alvgj-ugr.github.io/Telecom-portfolio/)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](projects/01-sdr-fundamentals/requirements.txt)
[![Build](https://img.shields.io/github/actions/workflow/status/AlvGJ-UGR/Telecom-portfolio/ci.yml?label=build)](https://github.com/AlvGJ-UGR/Telecom-portfolio/actions)

🇬🇧 English | 🇪🇸 [Versión en español](README.md)

> RF, antenna, SDR and satellite ground-station systems — designed, simulated, fabricated (in progress) and measured (pending hardware), end to end.

**🌐 [Portfolio site](https://alvgj-ugr.github.io/Telecom-portfolio/)** · 📋 [Project status](.ai/PROJECT_STATE.md) · 🗺️ [Roadmap](docs/roadmap.md)

---

## Throughline

The four projects share the same underlying theoretical chain of telecommunications engineering, from radiation to control:

```
┌─────────────────┐   ┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐
│  RF & ANTENNAS  │-->│ NETWORK ANALYSIS │-->│ SYSTEMS THEORY   │-->│ POSITIONER       │
│  radiation, Z0, │   │ matching,        │   │ (background only)│   │ homing, steps,   │
│  VSWR, coupling │   │ S-params         │   │ not implemented  │   │ rotctld          │
└─────────────────┘   └──────────────────┘   └──────────────────┘   └──────────────────┘
  Projects 01 · 02       Project 02             (theory only)         Project 03
```

The antenna (radiation, impedance) feeds into the network problem (matching to $Z_0$ = 50 Ω), whose frequency-domain analysis (Bode, LTI) is background theory, not yet implemented in the repo, and which in the tracking rotor becomes a real positioner (homing via limit switches).

---

## Featured projects

| # | Project | Approach | Key technical aspects | Stack |
|---|---|---|---|---|
| 01 | [SDR Fundamentals: Spectrum + ADS-B](projects/01-sdr-fundamentals/) | Full RF chain: antenna → SDR → decoding → geolocation | $\lambda/4$ ground-plane antenna, impedance matching toward $Z_0$ = 50 Ω via radial angle, PSD (Welch) | Python, RTL-SDR, dump1090, NumPy/SciPy |
| 02 | [Antenna Design + NanoVNA](projects/02-antenna-design-vna/) | Yagi, biquad, and helix: NEC2 simulation before fabrication | VSWR, $Z_0$, mutual coupling between parasitic elements, gain, F/B ratio, simulation-driven impedance tuning | PyNEC (NEC2), OpenSCAD, Python |
| 03 | [Satellite Ground Station](projects/03-satellite-ground-station/) | QFH antenna + Az/El rotor with real orbital tracking and a local web mission-control console | Control and feedback (limit-switch homing, homing and stepper positioning), 2-axis kinematics, `rotctld` integration, decoupled web GUI, Doppler pass scheduling from live TLEs | Arduino/ESP32, Python (Skyfield, Flask), OpenSCAD |
| 04 | [LoRa/Meshtastic Alpine Network](projects/04-alpine-mesh-tracking/) | Off-grid messaging and GPS over an LPWAN mesh | Band-specific antenna coupling, link budget, mesh network topology | ESP32, SX1276/78 modules, Meshtastic |

---

## Skills matrix

| Domain | Tools | Theoretical concepts |
|---|---|---|
| RF & antennas | PyNEC/NEC2, NanoVNA, 4nec2 | $Z_0$, VSWR, gain, radiation pattern, mutual coupling |
| Networks & circuits | NanoVNA, KiCad | S-parameters, impedance matching, transmission lines |
| LTI systems (theory) | — | Background for matching/filtering; **no own implementation yet** |
| Control & feedback | Arduino/ESP32, custom firmware | Limit-switch homing, state machine, stepper positioning (open loop with a physical reference; no continuous feedback loop) |
| SDR & signal processing | GNU Radio, RTL-SDR, dump1090 | PSD (Welch), demodulation, protocol decoding |
| Orbital mechanics | Python (Skyfield), Gpredict/Hamlib | SGP4 propagation, Az/El coordinates, pass geometry |
| Digital fabrication | OpenSCAD, 3D printing | Parametric design, mesh validation (manifold/connectivity) |

---

## Standard project layout

Every folder under `projects/NN-name/` follows the same internal structure:

```
projects/NN-name/
├── README.md          # objective, methodology, results, reproducibility guide
├── docs/               # design notes, protocol, setup guides
├── src/ | rotor/        # application code (scripts, firmware)
├── sim/ | antenna/      # NEC2/OpenSCAD models, results (JSON) and designs
└── assets/             # plots, CAD renders, screenshots — script-generated, not hand-made
```

---

## Explore further

The [portfolio site](https://alvgj-ugr.github.io/Telecom-portfolio/) offers interactive per-project navigation, simulation plots (VSWR, radiation patterns, Smith charts), and the full mathematical derivations behind each antenna design. Exhaustive technical detail — equations, parametric sweeps, and raw data — lives in each project folder's own `README.md` and design documents.
