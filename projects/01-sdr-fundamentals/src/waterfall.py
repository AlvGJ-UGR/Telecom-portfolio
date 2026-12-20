#!/usr/bin/env python3
"""
waterfall.py
Visualización waterfall (tiempo-frecuencia) para el analizador de espectro.

Muestra cómo evoluciona el espectro en el tiempo: frecuencia en el eje Y,
tiempo en el eje X, intensidad de señal como color. Es la visualización
estándar en SDR (SDR#, GQRX, etc.) y permite detectar señales débiles
que se pierden en un espectro estático.

Proyecto 01 - Fundamentos SDR
Portfolio de Ingeniería de Telecomunicaciones

Requiere: numpy, scipy, matplotlib
(--demo funciona sin pyrtlsdr ni hardware conectado)

Uso:
    python3 waterfall.py --demo --duration 10 --output waterfall_demo.png
    python3 waterfall.py --demo --duration 10 --dynamic-range 60 --colormap plasma
    python3 waterfall.py --freq 1090e6 --rate 2.4e6 --duration 30 --output real.png
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.signal import welch


# --- Parámetros por defecto ---

DEFAULT_NPERSEG = 1024
DEFAULT_DYNAMIC_RANGE_DB = 60
DEFAULT_MIN_DB = -100
DEFAULT_COLORMAP = "viridis"
DEFAULT_FPS = 5  # frames por segundo en modo demo


def parse_args():
    p = argparse.ArgumentParser(
        description="Waterfall (tiempo-frecuencia) para SDR",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Colores por defecto: viridis (azul→verde→amarillo).
Alternativas: plasma (oscuro→rojo→amarillo), inferno, hot, jet (clásico SDR),
             gray, coolwarm, RdBu_r (simétrico).

El waterfall muestra la evolución del espectro en el tiempo. A diferencia del
analizador de espectro (spectrum_analyzer.py) que muestra un snapshot, el
waterfall revela señales débiles que aparecen y desaparecen, y permite
observar la evolución temporal de las portadoras.
""",
    )
    p.add_argument("--freq", type=float, default=1090e6,
                   help="Frecuencia central en Hz (default: 1090 MHz, ADS-B)")
    p.add_argument("--rate", type=float, default=2.4e6,
                   help="Sample rate en Hz (default: 2.4 MSps)")
    p.add_argument("--nfft", type=int, default=DEFAULT_NPERSEG,
                   help="Tamaño de FFT por frame (default: 1024)")
    p.add_argument("--demo", action="store_true",
                   help="Modo demo: IQ sintético sin hardware")
    p.add_argument("--duration", type=float, default=10.0,
                   help="Duración en segundos (demo: genera frames sintéticos)")
    p.add_argument("--dynamic-range", type=float, default=DEFAULT_DYNAMIC_RANGE_DB,
                   help="Rango dinámico en dB (default: 60 dB)")
    p.add_argument("--min-db", type=float, default=DEFAULT_MIN_DB,
                   help="Nivel mínimo de color en dB (default: -100 dB)")
    p.add_argument("--colormap", type=str, default=DEFAULT_COLORMAP,
                   help=f"Colormap matplotlib (default: {DEFAULT_COLORMAP})")
    p.add_argument("--output", type=str, default=None,
                   help="Ruta de salida PNG (si no se indica, muestra en ventana)")
    p.add_argument("--fps", type=int, default=DEFAULT_FPS,
                   help="Frames por segundo en demo (default: 5)")
    return p.parse_args()


def generate_demo_iq(n_samples, sample_rate, rng):
    """Genera IQ sintético con múltiples tonos y ruido para demo del waterfall."""
    t = np.arange(n_samples) / sample_rate
    noise = (rng.normal(0, 1, n_samples) + 1j * rng.normal(0, 1, n_samples)) * 0.03

    # Múltiples tonos simulados (como si hubiera varias señales)
    tones = [
        0.5 * np.exp(2j * np.pi *  50e3 * t),   # +50 kHz
        0.3 * np.exp(2j * np.pi * 150e3 * t),   # +150 kHz
        0.4 * np.exp(2j * np.pi * -200e3 * t),  # -200 kHz
        0.2 * np.exp(2j * np.pi * -400e3 * t),  # -400 kHz
    ]
    # Un tono que se mueve (simula un satélite pasando)
    t_mid = n_samples // 2
    chirp_phase = 2 * np.pi * 100e3 * (t - t_mid / sample_rate) ** 2 / (n_samples / sample_rate)
    chirp = 0.35 * np.exp(1j * chirp_phase)

    return (noise + sum(tones) + chirp).astype(np.complex64)


def compute_psd_frame(iq, sample_rate, nfft):
    """Calcula un frame de PSD (Welch) y lo devuelve en dB."""
    nperseg = min(nfft, len(iq))
    freqs, psd = welch(iq, fs=sample_rate, nperseg=nperseg, window="hann",
                       return_onesided=False, scaling="density")
    freqs = np.fft.fftshift(freqs)
    psd = np.fft.fftshift(psd)
    psd_db = 10 * np.log10(psd + 1e-20)
    return freqs, psd_db


def capture_iq(args, rng):
    """Captura un frame de IQ, real o demo."""
    if args.demo:
        # En demo, generamos un bloque de samples por frame
        samples_per_frame = int(args.rate / args.fps)
        return generate_demo_iq(samples_per_frame, args.rate, rng)
    else:
        try:
            from rtlsdr import RtlSdr
            sdr = RtlSdr()
            sdr.sample_rate = args.rate
            sdr.center_freq = args.freq
            sdr.gain = "auto"
            samples_per_frame = int(args.rate / args.fps)
            iq = sdr.read_samples(samples_per_frame)
            sdr.close()
            return iq
        except ImportError:
            print("[AVISO] pyrtlsdr no disponible. Usando modo demo.")
            samples_per_frame = int(args.rate / args.fps)
            return generate_demo_iq(samples_per_frame, args.rate, rng)


def build_waterfall(args, rng):
    """Construye la matriz waterfall (freq × time) desde IQ samples."""
    n_frames = max(1, int(args.duration * args.fps))
    samples_per_frame = int(args.rate / args.fps)

    # Capturamos todos los frames primero
    all_iq = []
    for i in range(n_frames):
        iq = capture_iq(args, rng)
        all_iq.append(iq)

    # Calculamos PSD para cada frame
    psd_frames = []
    freqs = None
    for iq in all_iq:
        f, psd_db = compute_psd_frame(iq, args.rate, args.nfft)
        if freqs is None:
            freqs = f
        psd_frames.append(psd_db)

    # Stack: shape (n_freq, n_frames)
    waterfall = np.column_stack(psd_frames)
    return freqs, waterfall


def display_waterfall(freqs, waterfall, args):
    """Visualiza el waterfall como imagen con matplotlib."""
    import matplotlib.pyplot as plt
    import matplotlib.colors as mcolors

    # Frecuencias en MHz relativas al centro
    freq_mhz = freqs / 1e6

    # Rango dinámico: recortamos al rango especificado
    vmin = args.min_db
    vmax = args.min_db + args.dynamic_range

    fig, ax = plt.subplots(figsize=(12, 6))

    # imshow: origin='lower' para que la frecuencia crezca de abajo a arriba
    # extent: (left, right, bottom, top) = (freq_min, freq_max, time_0, time_end)
    extent = [freq_mhz[0], freq_mhz[-1], 0, args.duration]

    cmap = plt.get_cmap(args.colormap)
    norm = mcolors.Normalize(vmin=vmin, vmax=vmax)

    img = ax.imshow(
        waterfall,
        extent=extent,
        aspect="auto",
        cmap=cmap,
        norm=norm,
        interpolation="bilinear",
    )

    ax.set_xlabel("Frecuencia (MHz)")
    ax.set_ylabel("Tiempo (s)")
    ax.set_title("Waterfall — Espectro en el tiempo")

    cbar = fig.colorbar(img, ax=ax, label="Potencia (dB)")
    cbar.set_ticks([vmin, vmin + args.dynamic_range / 2, vmax])
    cbar.set_ticklabels([f"{vmin:.0f}", f"{vmin + args.dynamic_range / 2:.0f}", f"{vmax:.0f}"])

    ax.invert_yaxis()  # tiempo crece de arriba a abajo (como SDR#)

    return fig


def main():
    args = parse_args()
    rng = np.random.default_rng(42)

    print(f"Waterfall: fc={args.freq / 1e6:.3f} MHz, rate={args.rate / 1e6:.1f} MSps")
    print(f"  nfft={args.nfft}, dynamic_range={args.dynamic_range} dB, "
          f"fps={args.fps}, duration={args.duration}s")
    print(f"  colormap={args.colormap}")

    freqs, waterfall = build_waterfall(args, rng)

    print(f"  Matriz: {waterfall.shape[0]} freq × {waterfall.shape[1]} frames")
    print(f"  Rango de potencia: [{waterfall.min():.1f}, {waterfall.max():.1f}] dB")

    fig = display_waterfall(freqs, waterfall, args)

    if args.output:
        fig.savefig(args.output, dpi=150, bbox_inches="tight")
        print(f"Waterfall guardado en {args.output}")
    else:
        fig.savefig("/tmp/waterfall_demo.png", dpi=150, bbox_inches="tight")
        print("Waterfall guardado en /tmp/waterfall_demo.png (sin display)")

    import matplotlib.pyplot as plt
    plt.close(fig)


if __name__ == "__main__":
    main()
