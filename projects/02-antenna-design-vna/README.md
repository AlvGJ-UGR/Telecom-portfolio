# 02 — Diseño y medición de antenas con NanoVNA

**Estado:** 🟡 En progreso — primera antena (Yagi) simulada en NEC2 real; pendiente fabricación y medición

## Objetivo

Diseñar, simular, fabricar y caracterizar eléctricamente (no solo "construir") 2-3 antenas para banda ISM, comparando el diseño teórico con la medición real.

## Por qué importa

Medir con VNA es la diferencia entre "hice una antena" y "sé diseñar antenas". Es una de las habilidades más valoradas y menos demostradas por candidatos junior en RF/telecom.

## Enfoque

1. Simular antenas (Yagi, biquad, helicoidal) en NEC2 para 868/915 MHz o 2.4 GHz.
2. Fabricar los elementos y soportes (impresos en 3D) según el diseño simulado.
3. Medir S11, ROE (VSWR) y ancho de banda real con NanoVNA.
4. Ajustar el diseño (longitud de elementos, separación) según los datos medidos y volver a medir.
5. Documentar la comparación simulación vs. medición.

**Nota de herramienta**: el enfoque original mencionaba 4nec2 (interfaz gráfica de Windows). En su lugar se usa **PyNEC**, un wrapper Python del mismo motor de cálculo NEC2 (vía `nec2++`), que permite scriptar simulaciones, barridos paramétricos y guardar el proceso de diseño de forma reproducible en el repositorio en vez de depender de una GUI no disponible en este entorno. Ver justificación completa en [`antenna/yagi_design.md`](antenna/yagi_design.md).

## Antena 1: Yagi-Uda de 3 elementos, 868 MHz (ISM EU)

Primera antena del proyecto. Elegida por ser la topología con modelo teórico más maduro (ideal para validar la metodología de simulación) y porque 868 MHz es la misma banda que usan los módulos LoRa del Proyecto 04 — la antena es directamente reutilizable allí como antena direccional de gateway.

- 📐 [`antenna/yagi_design.md`](antenna/yagi_design.md) — metodología completa: validación del motor NEC2 contra un dipolo de referencia, ajuste de resonancia por simulación, barrido de separación entre elementos con datos de trade-off ganancia/impedancia/F-B, diseño final elegido y su justificación (incluyendo limitaciones conocidas)
- 💻 [`sim/yagi_868_nec2.py`](sim/yagi_868_nec2.py) — script de simulación reproducible (geometría, ajuste de resonancia, patrón de radiación, barrido de VSWR)
- 📊 [`sim/yagi_868_final_results.json`](sim/yagi_868_final_results.json) — resultados numéricos completos del diseño elegido
- 📊 [`sim/spacing_sweep_results.json`](sim/spacing_sweep_results.json) — datos del barrido paramétrico de separación
- 🖨️ [`antenna/yagi_support.scad`](antenna/yagi_support.scad) — soporte 3D paramétrico (boom + soportes de elemento en una sola pieza), validado como geometría manifold y de una sola pieza imprimible (no solo "compila sin error" — ver `yagi_design.md`)

<img src="assets/yagi_868_vswr.png" width="500" alt="VSWR simulado del Yagi 868MHz en banda">
<img src="assets/yagi_868_pattern.png" width="400" alt="Patrón de radiación azimutal simulado">
<img src="assets/yagi_support_preview.png" width="500" alt="Render del soporte 3D de la Yagi">

**Resumen del diseño elegido**: reflector 171.53mm / driven 149.20mm / director 155.20mm, separación 86.35mm entre elementos, hilo de cobre 2mm. Zin simulada 28.26 − 0.47j Ω @ 868MHz (VSWR₅₀ = 1.77 sin adaptación), ganancia pico simulada 8.32 dBi, F/B simulado 5.34 dB — compromiso elegido explícitamente para poder alimentar y medir la antena de forma simple, no el punto de máxima ganancia del barrido (ver `yagi_design.md` para el trade-off completo y sus limitaciones).

⚠️ Estos son resultados de **simulación**, no medidos. La comparación contra el ROE real medido con el NanoVNA es el resultado pendiente más importante del proyecto.

## Antenas 2 y 3 (biquad, helicoidal)

**Biquad 2.4GHz — radiador y reflector simulados, soporte de lazos validado.**

- 📐 [`antenna/biquad_design.md`](antenna/biquad_design.md) — metodología completa: radiador ajustado por simulación, reflector modelado como malla NEC2 con nodos compartidos (tras un primer intento rechazado por geometría inválida), barrido de distancia al reflector, comprobación de convergencia de malla, y un hallazgo documentado con honestidad: el F/B simulado (~4dB) es más modesto que la fama informal de la topología — pendiente de resolver con medición real
- 💻 [`sim/biquad_24_nec2.py`](sim/biquad_24_nec2.py) — radiador solo · [`sim/biquad_24_reflector_nec2.py`](sim/biquad_24_reflector_nec2.py) — con reflector (malla de nodos compartidos)
- 📊 [`sim/biquad_reflector_final.json`](sim/biquad_reflector_final.json), [`sim/biquad_reflector_distance_sweep.json`](sim/biquad_reflector_distance_sweep.json) — resultados numéricos completos
- 🖨️ [`antenna/biquad_support.scad`](antenna/biquad_support.scad) — soporte de postes para los lazos, validado como pieza única manifold
- 🖨️ [`antenna/biquad_reflector_frame.scad`](antenna/biquad_reflector_frame.scad) — marco físico del reflector (patas separadoras + rebaje para lámina metálica), validado geométricamente

<img src="assets/biquad_reflector_vswr.png" width="420" alt="VSWR simulado de la biquad con reflector">
<img src="assets/biquad_reflector_pattern.png" width="360" alt="Patrón direccional simulado con reflector">
<img src="assets/biquad_reflector_dist_sweep.png" width="420" alt="Barrido de distancia al reflector">

**Resumen**: lazos a 33.07mm de lado (gap 3mm, hilo 1mm), reflector de malla verificada a 34.4mm (0.28λ) de los lazos, 85×145mm. Zin simulada 39.26+13.10j Ω @ 2440MHz (VSWR₅₀=1.46), ganancia pico 8.07dBi, F/B 4.01dB (malla fina de 512 hilos) — este último dato, más bajo de lo que suele citarse informalmente para esta topología, se documenta tal cual (con comprobación de convergencia de malla que descarta que sea un artefacto de simulación) y queda pendiente de contrastar con medición real.

Helicoidal axial 2.4GHz — **simulada en PyNEC** (ganancia 12.46dBi, Zin 173.4−155.3j Ω, pregunta abierta de reactancia).

## Antena 3: Helicoidal axial, 2.4GHz

Última antena prevista del proyecto. Durante el desarrollo, la primitiva nativa de hélice de PyNEC (`geo.helix()`) resultó tener un bug real y documentado en el repositorio de `necpp` (produce "Geometry has no wires or patches") — confirmado antes de descartarla, no asumido como error propio. Reconstruida a mano como poli-línea de segmentos rectos (técnica NEC2 estándar), con el motor ya validado en el desarrollo de la Yagi.

- 📐 [`antenna/helix_design.md`](antenna/helix_design.md) — metodología completa: el contratiempo de PyNEC y su solución, reglas de Kraus verificadas por barrido propio, y un hallazgo honesto (la reactancia simulada no coincide con la regla simplificada de Kraus, documentado sin forzar una explicación)
- 💻 [`sim/helix_24_nec2.py`](sim/helix_24_nec2.py) — script de simulación (geometría reconstruida a mano, plano de tierra idealizado)
- 📊 [`sim/helix_24_final.json`](sim/helix_24_final.json), [`sim/helix_c_over_lambda_sweep.json`](sim/helix_c_over_lambda_sweep.json)
- 🖨️ [`antenna/helix_support.scad`](antenna/helix_support.scad) — soporte de varillas guía (base + 3 varillas a 120° con agujeros por vuelta), validado geométricamente

<img src="assets/helix_24_vswr.png" width="420" alt="VSWR simulado de la hélice">
<img src="assets/helix_24_pattern.png" width="340" alt="Patrón simulado de la hélice">
<img src="assets/helix_support_preview.png" width="260" alt="Soporte de varillas guía">

**Resumen**: 10 vueltas, radio 20.53mm, espaciado 28.60mm, hilo 1mm, C/λ=1.05 (verificado por barrido propio dentro del rango de Kraus). Ganancia pico simulada 12.46dBi en el eje (patrón de haz estrecho, coherente con la teoría). Zin simulada 173.4−155.3j Ω — resistencia del orden esperado (~140Ω de Kraus) pero con una reactancia grande no explicada, documentada honestamente como pregunta abierta para la medición real, no forzada a parecer un resultado más limpio.

## Cierre de la fase de diseño de antenas

Con esto, las 3 antenas previstas del proyecto (Yagi, biquad, helicoidal) tienen diseño + simulación NEC2 + soporte 3D validado geométricamente. **Ninguna se ha fabricado ni medido todavía.** El siguiente paso del proyecto no es diseñar una cuarta antena — es conseguir hardware (impresora 3D + NanoVNA) y empezar el ciclo de fabricación/medición que es, en última instancia, el resultado que más valor aporta a este proyecto.

## Material / BOM

- NanoVNA
- Hilo/varilla de cobre 2mm para los elementos del Yagi
- Conector SMA panel-mount (footprint del soporte 3D pendiente de verificar contra el conector físico real)
- Balun de choque (vueltas de coaxial, sin componentes adicionales — mismo enfoque que el balun de la QFH del Proyecto 03)
- Mástil/tubo de montaje (diámetro a decidir; el montaje al mástil es una pieza pendiente de diseñar, ver `antenna/yagi_design.md`)

## Resultados

*(Pendiente — completar con gráficas de S11/VSWR medidas con el NanoVNA real, y comparación directa contra `assets/yagi_868_vswr.png`)*

### Checklist

- [x] Definir metodología de simulación (NEC2 real vía PyNEC, validado contra un dipolo de referencia)
- [x] Diseñar y simular la Yagi de 868 MHz, con barrido paramétrico documentado y diseño final justificado
- [x] Diseñar el soporte impreso en 3D (OpenSCAD) para la Yagi, validado como pieza única manifold
- [x] Diseñar el montaje al mástil de la Yagi (pieza independiente, validada geométricamente) — `antenna/yagi_mast_mount.scad`
- [ ] Verificar el footprint del conector SMA contra el conector físico real
- [ ] Fabricar la Yagi (elementos + soporte + balun de choque)
- [ ] Medir S11/ROE/ancho de banda reales con NanoVNA (Yagi)
- [ ] Comparar simulación vs. medición y documentar la discrepancia (si la hay) y su causa probable
- [x] Diseñar y simular la biquad (radiador de doble lazo, sin reflector aún)
- [x] Diseñar y validar el soporte 3D de la biquad
- [x] Modelar el reflector de la biquad en NEC2 (malla de hilos con nodos compartidos) y simular la ganancia direccional real
- [x] Diseñar el reflector físico de la biquad (marco + lámina) como pieza separada
- [ ] Fabricar y medir la biquad (incluye contrastar el F/B simulado, más bajo de lo esperado, contra la realidad)
- [ ] Diseñar y simular la helicoidal
- [ ] Fabricar y medir la helicoidal

## Habilidades demostradas

- Simulación electromagnética de antenas con NEC2 (scripted, no solo GUI)
- Metodología de validación de herramienta antes de confiar en resultados (caso de referencia conocido)
- Diseño iterativo basado en datos: barrido paramétrico, trade-offs explícitos, elección de diseño justificada (no solo "el de mejor número")
- Medición RF profesional (VNA) — pendiente de ejecutar
- Adaptación de impedancia (balun, folded dipole como vía de mejora identificada)

## Media

*(Añadir aquí fotos de la Yagi fabricada, capturas del NanoVNA, y la gráfica de comparación simulación vs. medición)*
