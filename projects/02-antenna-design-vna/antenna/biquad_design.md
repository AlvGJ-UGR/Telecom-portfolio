# Diseño de antena: Biquad de doble lazo para 2.4 GHz (ISM)

## Elección de topología y frecuencia

Segunda antena del proyecto, tras la Yagi de 868MHz. Se elige **biquad** a **2.4 GHz** (ISM, 2400-2483.5 MHz) en vez de repetir 868MHz por tercera vez en el portfolio:

- La biquad es la topología casera de referencia en la comunidad WiFi/2.4GHz precisamente por su fama de adaptarse cerca de 50Ω sin balun ni red de adaptación — una propiedad que además se confirma con datos propios de simulación en este documento, no solo se cita de oídas.
- Diversifica el rango de frecuencias demostrado en el portfolio (1090MHz, 137MHz, 868MHz, y ahora 2.4GHz), lo que pesa más de cara a un revisor técnico que repetir banda.

## Alcance de esta simulación (léase antes que las cifras)

Una biquad real casi siempre lleva un **reflector plano** detrás de los lazos para convertir el patrón, naturalmente bidireccional, en direccional. NEC2 no tiene una primitiva de "plano conductor" nativa — la técnica estándar es aproximar el plano con una malla de hilos, pero una malla NEC2 **correcta** exige que los hilos horizontales y verticales compartan nodo exacto en cada cruce; si no, NEC2 los trata como no conectados eléctricamente (y de hecho los rechaza como geometría inválida, error real encontrado durante el desarrollo de este script — ver `sim/biquad_24_nec2.py`, docstring). Construir esa malla bien es una tarea de modelado mayor que se deja para una revisión futura.

**Lo que sí se simula aquí, correctamente conectado y sin atajos**: el radiador de doble lazo solo, en espacio libre, sin reflector. El patrón resultante es bidireccional — como cabe esperar físicamente sin reflector — y así se confirma con los propios datos simulados (ver más abajo), no se asume sin comprobar.

## Cálculo de dimensiones (regla clásica de la biquad)

Frecuencia de diseño: **f = 2440 MHz** (centro de banda) → λ = 122.87 mm

Regla de diseño citada de forma consistente en la literatura de biquads caseras: **lado del lazo = λ/4**.

$$L_{lado} = \lambda/4 = 30.72 \text{ mm (punto de partida)}$$

Diámetro de hilo: **1 mm** (más fino que el de la Yagi — estructura más pequeña a esta frecuencia, hilo de cobre sólido tipo AWG12-14, calibre habitual en biquads reales).

## Metodología: mismo procedimiento que la Yagi (motor ya validado, ajustar por simulación)

El motor NEC2 (PyNEC) ya se validó contra un dipolo de referencia al diseñar la Yagi (`yagi_design.md`) — no se repite esa validación aquí, se reutiliza la misma instancia de motor ya probada.

Con el lado de partida (30.72mm) y un gap de alimentación de 3mm (separación física real para poder soldar el coaxial, no los 1.23mm que salían de aplicar 0.01λ literalmente — ese valor inicial resultó, de hecho, demasiado próximo al diámetro del hilo y provocó un error real de geometría en NEC2 por solape, documentado en el script), la impedancia simulada en 2440MHz es:

**Zin (lado de partida) = 50.68 − 91.51j Ω, VSWR₅₀ = 5.11**

Reactancia alta — se ajusta el lado del lazo por el mismo método de bisección sobre la reactancia simulada usado en la Yagi:

**Lado ajustado: 33.07 mm → Zin = 53.68 + 0.08j Ω, VSWR₅₀ = 1.07**

Este resultado — una resistencia muy cercana a 50Ω real sin ninguna red de adaptación — coincide con la reputación práctica de la biquad citada en la comunidad, pero aquí no se da por buena esa reputación sin más: es lo que ha salido de la propia simulación NEC2 de este diseño concreto, con este calibre de hilo y este gap de alimentación.

## Patrón de radiación: bidireccional, confirmado con datos

| φ (grados, plano azimutal) | Ganancia (dBi) |
|---|---|
| 0 (boresight +X) | 4.94 |
| 90 | −12.54 |
| 180 (boresight −X) | 4.94 |
| 270 | −12.54 |

Simetría exacta entre 0° y 180° confirmada en los datos completos (`sim/biquad_24_results.json`) — el radiador de doble lazo sin reflector es, en efecto, bidireccional, con nulos hacia los lados (90°/270°), tal como predice la teoría para dos lazos coplanares. Con el reflector físico añadido (ver más abajo), la energía del lóbulo trasero (180°) se redirigiría hacia adelante, subiendo la ganancia direccional neta por encima de estos 4.94 dBi — pero esa cifra final **no se da aquí sin simularla**, queda como trabajo futuro (ver "Qué queda pendiente").

VSWR en banda: `assets/biquad_24_vswr.png` · Patrón bidireccional: `assets/biquad_24_pattern.png` · JSON completo: [`sim/biquad_24_results.json`](../sim/biquad_24_results.json)

### Dimensiones finales del radiador

| Parámetro | Valor |
|---|---|
| Frecuencia de diseño | 2440 MHz |
| Lado de cada lazo (diamante) | 33.07 mm |
| Gap de alimentación | 3.0 mm |
| Diámetro de hilo | 1.0 mm |
| Zin simulada @ 2440MHz | 53.68 + 0.08j Ω |
| VSWR₅₀ simulada | 1.07 |
| Ganancia pico simulada (sin reflector) | 4.94 dBi (bidireccional) |

## Reflector: modelado con malla NEC2 correcta (nodos compartidos)

El primer intento de esta sesión (ver `sim/biquad_24_nec2.py`) modeló el reflector con hilos largos que simplemente cruzan en el espacio — **NEC2 lo rechazó**: dos hilos que se cruzan sin compartir un nodo de segmento exacto no están eléctricamente conectados, y NEC2 lo trata como geometría inválida. Corregido en [`sim/biquad_24_reflector_nec2.py`](../sim/biquad_24_reflector_nec2.py): la malla se construye como un grafo real de nodos en una retícula regular, con cada arista (horizontal o vertical) como un hilo corto de 1 segmento entre dos nodos adyacentes — así cada cruce es, por construcción, un nodo compartido, no una coincidencia espacial.

### Barrido de distancia al reflector

Con el tamaño de reflector fijo (85×145mm, aprox. 0.7λ×1.2λ) y malla a 0.09λ de paso, se barre la distancia lazos-reflector:

| Distancia (λ) | Z (Ω) | VSWR₅₀ | Ganancia pico (dBi) | F/B (dB) |
|---|---|---|---|---|
| 0.12 | 13.25+17.48j | 4.27 | 7.23 | 2.70 |
| 0.15 | 18.35+15.77j | 3.03 | 7.58 | 3.00 |
| 0.18 | 23.38+15.15j | 2.38 | 7.84 | 3.28 |
| 0.22 | 29.87+15.09j | 1.90 | 8.07 | 3.61 |
| **0.28** | **39.01+14.95j** | **1.52** | **8.17** | **3.96** |
| 0.35 | 48.08+12.63j | 1.30 | 7.82 | 3.86 |

(Datos completos: [`sim/biquad_reflector_distance_sweep.json`](../sim/biquad_reflector_distance_sweep.json); gráfica: `assets/biquad_reflector_dist_sweep.png`)

**Comprobación de convergencia de malla** (para descartar que el F/B modesto sea un artefacto de simulación, no una propiedad real del diseño): se repitió el punto de 0.28λ con mallas más finas (0.09λ → 0.06λ → 0.04λ de paso, hasta 1067 hilos). El F/B se mantiene estable en 3.96-4.06 dB en los tres casos — **no es un artefacto de fuga RF por una malla demasiado gruesa, es una propiedad real de esta geometría concreta** (este tamaño y distancia de reflector, con esta configuración de doble lazo).

### Honestidad técnica: este F/B es más modesto que la fama de la topología

La biquad con reflector tiene fama, en foros y construcciones caseras, de dar relaciones delante-atrás altas (a menudo citadas de forma informal, sin medición rigurosa). **Los datos de esta simulación no confirman esa fama para esta geometría concreta**: ~4dB de F/B es bastante modesto. No se oculta ni se suaviza este resultado — se documenta tal cual, con la comprobación de convergencia de malla ya hecha para descartar la causa más probable de error propio. Posibles causas reales a investigar (no confirmadas, quedan como trabajo futuro): el tamaño de reflector (85×145mm) puede ser insuficiente para esta separación entre lazos; la interacción entre los dos lazos (a diferencia de un único dipolo con reflector, caso mejor caracterizado en la literatura) puede comportarse de forma distinta; o la cifra "alta" que circula en la comunidad simplemente no está bien caracterizada y el F/B real de una biquad casera siempre ha sido más modesto de lo que se cree. **La medición real con NanoVNA/antena de referencia, no esta simulación, es lo que resolverá cuál de estas explicaciones es la correcta.**

### Diseño final (con reflector)

| Parámetro | Valor |
|---|---|
| Distancia lazos-reflector | 34.40 mm (0.28λ) |
| Tamaño del reflector | 85 × 145 mm |
| Paso de malla (verificación, no construcción) | 7.37 mm (0.06λ) |
| Zin simulada @ 2440MHz | 39.26 + 13.10j Ω |
| VSWR₅₀ @ 2440MHz | 1.46 |
| Ganancia pico simulada | 8.07 dBi, malla fina de 512 hilos (mejora de ~3.1dB sobre el radiador solo, coherente: la energía del lóbulo trasero se redirige hacia adelante) |
| F/B simulado | 4.01 dB (malla fina; 3.96 dB con la malla gruesa de 229 hilos) |

VSWR en banda: `assets/biquad_reflector_vswr.png` (VSWR<2 aproximadamente entre 2365-2475MHz — cubre la mayor parte de la banda ISM 2400-2483.5MHz, con el extremo superior de la banda ligeramente por encima de VSWR=2; un pequeño reajuste del lado del lazo recentraría la resonancia). Patrón: `assets/biquad_reflector_pattern.png`. JSON completo: [`sim/biquad_reflector_final.json`](../sim/biquad_reflector_final.json).

⚠️ **El paso de malla (7.37mm) es un parámetro de la simulación, no de la lámina física real** — el reflector se construye con una lámina continua de cobre/aluminio o una placa de cobre-clad sin grabar (ver más abajo), no con una rejilla de hilos.

## Soporte impreso en 3D

Ver [`antenna/biquad_support.scad`](biquad_support.scad): placa base + postes en cada vértice de ambos lazos + bloque central de alimentación, pieza única. Enfoque distinto al de la Yagi (boom con canales) porque la geometría de la biquad es radicalmente distinta (dos lazos romboidales en un plano, no elementos rectos en línea) — aquí se usa el mismo principio que la construcción casera clásica de una biquad sobre tablero con clavos, parametrizado.

<img src="../assets/biquad_support_preview.png" width="450" alt="Render del soporte de postes de la biquad">

**Validado con el mismo procedimiento que el resto del portfolio** (render STL + comprobación de conectividad real con `trimesh`, no solo "compila sin error"): 1 único componente de volumen positivo, manifold, confirmado en el primer intento (a diferencia del soporte de la Yagi, donde el primer intento sí falló — lección de esa iteración ya aplicada aquí desde el principio: los postes se modelan solapando directamente con la placa base, no con huecos de inserción).

**Limitaciones explícitas de esta pieza**:
- No incluye el reflector (ver arriba — pendiente de diseñar como pieza separada una vez decidido el material real de la lámina).
- El bloque central de alimentación asume soldadura directa del coaxial (sin conector SMA modelado) — es la práctica más común en biquads caseras, pero si se prefiere un conector, el bloque necesita rediseñarse.
- Sujeción al mástil resuelta con agujeros para brida de plástico (enfoque simple y seguro), no con abrazadera impresa fundida — mismo criterio de seguridad estructural aprendido en el soporte de la Yagi.

## Marco físico del reflector

Ver [`antenna/biquad_reflector_frame.scad`](biquad_reflector_frame.scad): 4 patas separadoras (a la distancia simulada, 34.4mm) + marco con rebaje (lip) para sujetar la lámina metálica real, sin pegamento — la lámina se desliza en el rebaje y queda retenida por un labio de 3mm en todo el perímetro.

<img src="../assets/biquad_reflector_frame_preview.png" width="450" alt="Render del marco del reflector">

**Validado geométricamente** con el mismo procedimiento que el resto del portfolio (render STL + comprobación de conectividad con `trimesh`): las 4 patas y el marco forman un único componente de volumen positivo en el primer intento (se atornillan, por separado, a la placa del radiador — no van fundidas con `biquad_support.scad`, son piezas distintas unidas por tornillos M3, igual que el montaje al mástil de la Yagi).

**Limitaciones explícitas**:
- El grosor de lámina asumido (1.6mm, cobre-clad de PCB sin grabar) debe verificarse contra el material real elegido; si es distinto, ajustar `lip_depth`.
- La conexión eléctrica de la lámina a la malla del coaxial (referencia de tierra, práctica estándar en biquads con reflector) no está modelada aquí — es una conexión eléctrica, no una pieza mecánica, pendiente de documentar antes de fabricar.
- Los parámetros `side_len`, `feed_gap` y `plate_margin` están duplicados de `biquad_support.scad` (no hay un `include` compartido todavía) — si cambia uno, hay que actualizar el otro a mano.

## Qué queda pendiente

- [x] Simular el radiador de doble lazo en NEC2 (script reproducible) — `sim/biquad_24_nec2.py`
- [x] Ajustar la resonancia por simulación y confirmar impedancia cercana a 50Ω sin adaptación
- [x] Confirmar el patrón bidireccional con datos reales (no asumido)
- [x] Diseñar y validar geométricamente el soporte de postes — `biquad_support.scad`
- [x] Modelar el reflector como malla de hilos NEC2 correctamente construida (nodos compartidos en cada cruce) y simular la ganancia/F-B direccional reales — `sim/biquad_24_reflector_nec2.py`, con barrido de distancia y comprobación de convergencia de malla
- [x] Diseñar el reflector físico (marco + lámina) como pieza separada — `biquad_reflector_frame.scad`, validado geométricamente
- [ ] Fabricar (lazos + soporte + reflector) y soldar el coaxial en el bloque de alimentación
- [ ] Medir S11/ROE reales con NanoVNA y comparar contra `assets/biquad_reflector_vswr.png`
- [ ] Medir el patrón/ganancia real con reflector montado y contrastar contra el F/B simulado (4.0dB) — clave para saber si el F/B modesto es real o un límite del modelo NEC2 empleado

## Estado

🟡 Radiador, reflector (simulación NEC2) y ambas piezas mecánicas (soporte de lazos + marco del reflector) diseñados y validados geométricamente. Hallazgo honesto pendiente de confirmar con medición real: el F/B simulado (~4dB) es más modesto que la fama informal de la topología — no se ha suavizado ni ocultado, se documenta como está y se señala como la pregunta que la medición real con NanoVNA/antena de referencia debe responder. Pendiente: elegir material real de la lámina, fabricación completa y medición.
