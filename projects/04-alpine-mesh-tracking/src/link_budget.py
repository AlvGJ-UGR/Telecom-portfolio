#!/usr/bin/env python3
"""
Presupuesto de enlace LoRa 868 MHz (Proyecto 04) -- calculo TEORICO, no medicion.

Modelo (todo estandar, sin parametros inventados; las asunciones se imprimen):
  * Sensibilidad  S = -174 + 10log10(BW) + NF + SNR_lim   [dBm]
    (SNR_lim por SF: tabla del datasheet Semtech SX1276/78).
  * Espacio libre FSPL = 32.44 + 20log10(d_km) + 20log10(f_MHz)  [dB]
  * Perdida por un obstaculo (filo de cuchillo, aprox. ITU-R P.526):
        J(v) = 6.9 + 20log10( sqrt((v-0.1)^2+1) + v - 0.1 ),  v > -0.78
  * Radio de la 1.a zona de Fresnel en el punto medio: r1 = 0.5*sqrt(lambda*d)
  * Tiempo en aire de un paquete (formula del datasheet SX127x) y
    comprobacion de duty cycle.
Uso:
  python3 link_budget.py --tx-dbm 14 --tx-gain 2 --rx-gain 2 --sf 11 --bw 125
  python3 link_budget.py --plot assets/link_budget.png
Limites: no modela terreno real, multitrayecto ni lluvia/vegetacion. El alcance
real en montaña debe medirse (ver README, seccion Resultados).
Regulacion (ETSI EN 300 220 / Decision UE 2018/1538; VERIFICAR vigente):
  863-870 MHz general: 25 mW ERP; 868.0-868.6: 1 % duty; 869.4-869.65: 10 % duty, 500 mW ERP.
"""
import argparse
import math

F_MHZ = 868.0
SNR_LIMIT = {7: -7.5, 8: -10.0, 9: -12.5, 10: -15.0, 11: -17.5, 12: -20.0}
C = 299792458.0


def sensitivity_dbm(sf, bw_khz, nf_db=6.0):
    return -174 + 10 * math.log10(bw_khz * 1e3) + nf_db + SNR_LIMIT[sf]


def fspl_db(d_km, f_mhz=F_MHZ):
    return 32.44 + 20 * math.log10(d_km) + 20 * math.log10(f_mhz)


def knife_edge_db(v):
    if v <= -0.78:
        return 0.0
    return 6.9 + 20 * math.log10(math.sqrt((v - 0.1) ** 2 + 1) + v - 0.1)


def diffraction_v(h_m, d1_km, d2_km, f_mhz=F_MHZ):
    """h: altura del obstaculo sobre la linea de vista (m, negativa si la deja libre)."""
    lam = C / (f_mhz * 1e6)
    return h_m * math.sqrt(2 * (d1_km + d2_km) * 1e3 / (lam * d1_km * 1e3 * d2_km * 1e3))


def fresnel_r1_m(d_km, f_mhz=F_MHZ):
    lam = C / (f_mhz * 1e6)
    return 0.5 * math.sqrt(lam * d_km * 1e3)


def max_range_km(eirp_dbm, rx_gain_dbi, sens_dbm, margin_db=10.0, extra_loss_db=0.0):
    allowed = eirp_dbm + rx_gain_dbi - sens_dbm - margin_db - extra_loss_db
    return 10 ** ((allowed - 32.44 - 20 * math.log10(F_MHZ)) / 20)


def horizon_km(h_tx_m, h_rx_m, k=4 / 3):
    """Horizonte radio con tierra equivalente k=4/3: d = 4.12*(sqrt(h1)+sqrt(h2)) km (k=4/3)."""
    return 4.12 * math.sqrt(k / (4 / 3)) * (math.sqrt(h_tx_m) + math.sqrt(h_rx_m))


def airtime_s(payload_bytes, sf, bw_khz, cr=1, preamble=8, header=True, crc=True):
    bw = bw_khz * 1e3
    tsym = (2 ** sf) / bw
    de = 1 if tsym > 0.016 else 0
    ih = 0 if header else 1
    n = math.ceil((8 * payload_bytes - 4 * sf + 28 + 16 * int(crc) - 20 * ih) / (4 * (sf - 2 * de)))
    n_payload = 8 + max(n * (cr + 4), 0)
    return (preamble + 4.25) * tsym + n_payload * tsym


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tx-dbm", type=float, default=14.0, help="potencia conducida del modulo")
    p.add_argument("--tx-gain", type=float, default=2.0, help="ganancia antena TX (dBi)")
    p.add_argument("--rx-gain", type=float, default=2.0, help="ganancia antena RX (dBi)")
    p.add_argument("--cable-db", type=float, default=0.5, help="perdidas de cable/conectores por extremo")
    p.add_argument("--bw", type=float, default=125.0)
    p.add_argument("--sf", type=int, default=11)
    p.add_argument("--nf", type=float, default=6.0, help="figura de ruido del receptor (ASUNCION)")
    p.add_argument("--margin", type=float, default=10.0, help="margen de desvanecimiento")
    p.add_argument("--h-tx", type=float, default=2.0, help="altura antena TX sobre el terreno local (m)")
    p.add_argument("--h-rx", type=float, default=100.0, help="altura antena RX sobre el terreno local (m)")
    p.add_argument("--payload", type=int, default=30)
    p.add_argument("--plot", type=str, default="")
    a = p.parse_args()

    eirp = a.tx_dbm + a.tx_gain - a.cable_db
    erp_mw = 10 ** ((eirp - 2.15) / 10)
    print(f"EIRP = {eirp:.1f} dBm  (ERP = {erp_mw:.1f} mW; limite general 25 mW ERP = 14 dBm ERP)")
    if erp_mw > 25:
        print("[AVISO] ERP > 25 mW: reducir potencia o usar sub-banda 869.4-869.65 MHz (verificar normativa).")
    print(f"Asunciones: NF={a.nf} dB, margen={a.margin} dB, f={F_MHZ} MHz, espacio libre.\n")
    hz = horizon_km(a.h_tx, a.h_rx)
    print(f"Horizonte radio (h_tx={a.h_tx:g} m, h_rx={a.h_rx:g} m, k=4/3): {hz:.1f} km")
    print(f"{'SF':>3} {'Sens(dBm)':>10} {'Esp.libre(km)':>14} {'Efectivo(km)':>13} {'Airtime(ms)':>12} {'Msgs/h @1%':>11}")
    for sf in range(7, 13):
        s = sensitivity_dbm(sf, a.bw, a.nf)
        r = max_range_km(eirp, a.rx_gain - a.cable_db, s, a.margin)
        t = airtime_s(a.payload, sf, a.bw)
        print(f"{sf:>3} {s:>10.1f} {r:>14.1f} {min(r, hz):>13.1f} {t*1e3:>12.0f} {int(36/t):>11}")
    print("\nEfectivo = min(espacio libre, horizonte radio): el balance de potencia por si solo")
    print("sobreestima el alcance; el limite real lo ponen horizonte y terreno.")
    print(f"Fresnel r1 a 5 km: {fresnel_r1_m(5):.1f} m | a 10 km: {fresnel_r1_m(10):.1f} m")
    print(f"Ejemplo: cresta 30 m sobre la LOS a mitad de 6 km -> v={diffraction_v(30,3,3):.2f}, "
          f"perdida extra {knife_edge_db(diffraction_v(30,3,3)):.1f} dB")

    if a.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        d = np.logspace(0, 2.2, 200)
        prx = [eirp + a.rx_gain - a.cable_db - fspl_db(x) for x in d]
        fig, ax = plt.subplots(figsize=(7.5, 4.2))
        ax.plot(d, prx, color="#76b900", lw=2.2, label="Potencia recibida (espacio libre)")
        for sf in (7, 9, 11, 12):
            ax.axhline(sensitivity_dbm(sf, a.bw, a.nf), color="#555", lw=1, ls="--")
            ax.text(1.05, sensitivity_dbm(sf, a.bw, a.nf) + 0.8, f"sensibilidad SF{sf}", fontsize=8, color="#333")
        ax.axvline(hz, color="#b33", lw=1.2)
        ax.text(hz * 1.04, -85, f"horizonte radio\n{hz:.0f} km", fontsize=8, color="#b33")
        ax.set_xscale("log")
        ax.set_xlabel("Distancia (km)")
        ax.set_ylabel("Potencia (dBm)")
        ax.set_title(f"LoRa 868 MHz, BW {a.bw:g} kHz, EIRP {eirp:.0f} dBm: modelo, no medicion", fontsize=10)
        ax.legend(loc="upper right", fontsize=8)
        ax.grid(alpha=0.25)
        fig.tight_layout()
        fig.savefig(a.plot, dpi=150)
        print("Grafica:", a.plot)


if __name__ == "__main__":
    main()
