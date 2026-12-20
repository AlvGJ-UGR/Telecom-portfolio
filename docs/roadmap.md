# Hoja de ruta de hardware y validación

Este documento ordena **qué comprar, en qué orden y qué se valida en cada fase**. No contiene mediciones: hasta que el hardware exista, todo resultado del repositorio es simulación o diseño, y así está etiquetado.

> Los precios son orientativos y deben verificarse en el proveedor antes de comprar. No se fija presupuesto cerrado.

## Kit por proyecto

| Proyecto | Hardware mínimo | Para qué sirve |
|---|---|---|
| 01 SDR / ADS-B | RTL-SDR (R820T2/R828D), antena 1090 MHz (plano de tierra λ/4 del repo), cable coaxial corto | Espectro y registro ADS-B reales |
| 02 Antenas | NanoVNA, kit de calibración SOL, conectores SMA, hilo de cobre/varilla, impresora 3D (PETG) | Medir S11/VSWR y contrastar con NEC2 |
| 03 Estación terrena | Antena QFH 137 MHz, LNA/filtro 137 MHz, rotor Az/El (stepper + finales de carrera), microcontrolador | Recepción satelital con seguimiento |
| 04 LoRa / Meshtastic | 2+ nodos LoRa 868 MHz (ESP32 + SX126x), baterías, antena 868 MHz | Enlace alpino y alcance real |

## Fases

### Fase 1 — Instrumentación y Proyecto 01
1. Comprar RTL-SDR y NanoVNA.
2. Seguir `projects/01-sdr-fundamentals/docs/setup_guide.md`; empezar con `--demo` y pasar a captura real.
3. Registrar ADS-B real y regenerar `coverage_plot.py` con datos propios.

**Validación:** el CSV real sustituye al de demo; la cobertura se compara con la esperada por línea de vista.

### Fase 2 — Proyecto 02: simulación vs medición
1. Construir Yagi 868 MHz y biquad 2.4 GHz con las dimensiones de `sim/`.
2. Medir S11 con NanoVNA (calibrado en el plano del conector).
3. Comparar frecuencia de resonancia y VSWR con NEC2; documentar la desviación.

**Pendiente de diseño:** adaptación de la hélice 2.4 GHz (ver `helix_gap_sweep.json`) y verificación del F/B del biquad (~4 dB simulado).

### Fase 3 — Proyecto 03: estación terrena
1. Compilar y revisar el firmware del rotor en el IDE de Arduino (no compilado hasta ahora).
2. Homing, calibración de pasos/° y prueba con `rotctld_bridge.py --demo`.
3. Integrar con Gpredict vía `rotctld` (ver `docs/rotctld_protocol_notes.md`).
4. Construir QFH, medir adaptación y recibir un pase NOAA/Meteor.

**Validación:** error angular de seguimiento frente a Gpredict; comparación antena fija vs motorizada.

### Fase 4 — Proyecto 04: red LoRa alpina
1. Configurar nodos Meshtastic en banda EU 868 (ETSI EN 300 220).
2. Prueba de alcance en campo con log de RSSI/SNR.
3. Contrastar con el presupuesto de enlace del README.

## Extras opcionales
- Analizador de espectro portátil o segundo SDR para comparar.
- Medidor de potencia / atenuadores para calibrar la cadena.
- GPS para etiquetar medidas de campo.

## Limitaciones declaradas
- Sin mediciones reales a fecha de este documento.
- Firmware del rotor sin compilar.
- Los modelos NEC2 son espacio libre; mástil, soportes y entorno no están modelados.
