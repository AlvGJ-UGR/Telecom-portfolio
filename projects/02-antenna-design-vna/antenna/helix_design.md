# Diseño de antena: Helicoidal de modo axial para 2.4 GHz (ISM)

## Elección de topología y frecuencia

Tercera y última antena prevista del Proyecto 02. Se elige **helicoidal de modo axial** a **2.4 GHz** (no 868/915MHz): a esta frecuencia el tamaño resultante (~29cm de longitud, ~4cm de radio) es perfectamente manejable para impresión 3D en una sola pieza, mientras que una helicoidal a 868MHz sería varias veces más grande (circunferencia ≈ 1λ ≈ 345mm de longitud de vuelta, con una decena de vueltas dando más de 80cm de largo) — la misma lógica de "elegir la banda que hace la fabricación práctica" ya aplicada al elegir 2.4GHz para la biquad. Repetir banda con la biquad no es un problema aquí: la helicoidal es, además, la topología de referencia real para antenas de alta ganancia y polarización circular en 2.4GHz (drones, telemetría, enlaces WiFi direccionales), así que tiene sentido propio, no es solo "la banda que sobra".

## Un contratiempo real de desarrollo (documentado, no ocultado)

PyNEC expone una primitiva nativa de hélice (`geo.helix()`, la tarjeta `GH` de NEC2), y se intentó usar primero — pero produce el error `Geometry has no wires or patches`. Antes de asumir un error propio, se buscó y confirmó que es un **bug conocido y ya reportado en el repositorio oficial de necpp** ("PyNec helix geometry produces no wires", issue #48 de `tmolteno/necpp`), reproducido aquí de forma independiente antes de descartar esa vía. En vez de depurar el binding C++/SWIG de una librería de terceros (fuera de alcance de este proyecto), se aplicó la solución estándar cuando una primitiva de geometría falla: **construir la hélice como una poli-línea de segmentos de hilo recto** que aproximan la curva helicoidal — 24 puntos por vuelta, longitud de segmento ≈0.044λ, bien por debajo de la guía habitual de 0.1λ para precisión NEC2. No es un apaño: es una técnica de modelado NEC2 legítima y muy usada en la práctica, independientemente de si la tarjeta `GH` funciona o no.

## Cálculo de dimensiones (reglas clásicas de Kraus)

Frecuencia de diseño: **f = 2440 MHz** → λ = 122.87 mm

Reglas de diseño de hélice de modo axial citadas de forma consistente en la literatura de ingeniería de antenas (Kraus & Marhefka, *Antennas*):

- Circunferencia **C ≈ 1.0-1.1 λ** (región de modo axial: C/λ en [0.75, 1.33])
- Ángulo de paso **α ≈ 12.5°** (óptimo clásico)
- Espaciado entre vueltas: $S = C \tan(\alpha)$

Con C/λ=1.05 (dentro de la región óptima) y α=12.5°:

| Parámetro | Valor |
|---|---|
| Radio | 20.53 mm |
| Espaciado por vuelta | 28.60 mm |
| Número de vueltas | 10 |
| Longitud total | 286.01 mm |
| Diámetro de hilo | 1.0 mm |

## Barrido de C/λ (verificación por simulación, no solo cita de la regla clásica)

Se simula el rango completo recomendado por Kraus para confirmar con datos propios, no solo citar la literatura:

| C/λ | Radio (mm) | Z (Ω) | VSWR (ref. 140Ω) | Ganancia pico (dBi) |
|---|---|---|---|---|
| 0.90 | 17.6 | 166.1 −123.6j | 2.24 | 11.36 |
| 0.95 | 18.6 | 164.4 −141.6j | 2.50 | 11.59 |
| 1.00 | 19.6 | 160.6 −144.6j | 2.56 | 12.01 |
| **1.05** | **20.5** | **173.4 −155.3j** | **2.66** | **12.46** |
| 1.10 | 21.5 | 160.5 −173.1j | 3.02 | 12.87 |
| 1.15 | 22.5 | 167.0 −154.3j | 2.68 | 13.30 |
| 1.20 | 23.5 | 177.9 −202.4j | 3.41 | 13.67 |

(Datos completos: [`sim/helix_c_over_lambda_sweep.json`](../sim/helix_c_over_lambda_sweep.json))

La ganancia crece de forma monótona con C/λ en este rango (más grande, más ganancia, comportamiento esperado), así que el criterio de elección no es "maximizar ganancia" sino mantenerse en el punto clásico bien documentado (C/λ=1.05) en vez de ir al extremo del rango sin más literatura de respaldo que esta única simulación propia.

## Honestidad técnica: la reactancia simulada no coincide con la regla simplificada de Kraus

La regla empírica de Kraus para el feed directo de una hélice (~140Ω, mayormente resistivo) es una aproximación de línea de transmisión de onda lenta, no una impedancia exacta para cualquier geometría concreta. **La simulación de esta geometría concreta da una reactancia grande y negativa (entre -120 y -200Ω) en todo el barrido de C/λ probado, y estable en frecuencia** (ver barrido de banda más abajo) — no es un efecto de resonancia que se pueda eliminar ajustando C/λ dentro de la región probada.

No se ha identificado con certeza la causa exacta (posibles candidatas: la alimentación en un único primer segmento recto junto al plano de tierra no capta bien el comportamiento de onda lenta distribuido que asume el modelo de Kraus; la aproximación poligonal de 24 puntos/vuelta, aunque fina, podría no ser suficiente justo en la zona de alimentación; o simplemente la regla de Kraus es menos precisa de lo que su cita extendida en la comunidad sugiere para geometrías fuera de su rango de validación original). **No se inventa una explicación definitiva ni se fuerza el resultado a parecer mejor de lo que es.**

Técnica real de adaptación para hélices (Kraus; probada después, ver "Segundo intento"): ahusar el radio de la primera media vuelta cerca del punto de alimentación, transformando gradualmente la impedancia hacia 50Ω. Queda como trabajo futuro, junto con la verificación definitiva: **medir con el NanoVNA real** — puede que la impedancia física medida ni siquiera coincida con esta simulación simplificada (alimentación de un solo segmento, plano de tierra idealizado infinito en vez del disco finito real).

## Intento de adaptación de impedancia (resultado negativo, documentado igualmente)

La literatura especializada (Kraus, *"A 50-ohm input impedance for helical beam antennas"*, IEEE Trans. Antennas Propag., 1977; Mardani et al., *"Impedance Matching of Axial Mode Helical Antennas"*) describe técnicas reales de adaptación: una tira de cobre plana en el primer cuarto de vuelta (Kraus, forma un "condensador" con el plano de tierra), una sección de línea de transmisión de cuarto de onda con impedancia característica controlada (~84Ω, media geométrica de 50 y 140Ω), o el ajuste conjunto de diámetro de hilo y separación hélice-plano de tierra (Mardani et al.).

De estas, la única abordable directamente con el modelo de hilo redondo ya construido (sin añadir geometría de parches/tiras planas) es **barrer la separación hélice-plano de tierra**. Se hace, con datos reales:

| Separación (mm) | Z (Ω) | VSWR₅₀ |
|---|---|---|
| 0 | 173.4 −155.3j | 6.38 |
| 3 | 187.8 −594.2j | 41.61 |
| 5 | 235.4 −692.4j | 45.62 |
| 10 | 298.7 −605.5j | 30.66 |
| 20 | 335.1 −406.5j | 16.65 |
| 30 | 352.5 −246.1j | 10.53 |
| 40 | 373.5 −110.0j | 8.13 |

(Datos completos: [`sim/helix_gap_sweep.json`](../sim/helix_gap_sweep.json))

**Resultado honesto: no funciona.** Separar la hélice del plano de tierra empeora drásticamente la adaptación a corto rango (salto a VSWR>40 con solo 3-5mm) y solo mejora lentamente a partir de ahí, sin acercarse a un VSWR razonable ni siquiera a 40mm (0.33λ, ya un tramo mecánicamente significativo). No se ha encontrado, dentro de este barrido, un punto de buena adaptación. Esto no se maquilla como un éxito parcial: es un intento real que no dio el resultado buscado.

**Conclusión**: las técnicas de la literatura que sí funcionan de forma fiable (tira plana de Kraus, sección de cuarto de onda con impedancia característica controlada) requieren geometría de parches/tiras planas en NEC2 (más allá del modelo de hilo redondo usado aquí) o, más realista para este portfolio, **ajuste empírico con el NanoVNA real** una vez construida la antena — recortando/doblando el primer cuarto de vuelta y midiendo, en vez de seguir iterando a ciegas en simulación con una técnica que ya se ha comprobado que no es la vía. Se deja como pendiente explícito, no resuelto.

## Patrón de radiación

Lóbulo principal en el eje de la hélice (θ=0°, la dirección física esperada), con caída rápida fuera de eje — patrón de haz estrecho característico de una hélice de varias vueltas, coherente con la teoría:

| θ (grados) | Ganancia (dBi) |
|---|---|
| 0 | 12.46 |
| 15 | 11.21 |
| 30 | 4.77 |
| 45 | 1.22 |
| 90 | −7.22 |

Ganancia pico de referencia cruzada: la fórmula empírica de Kraus, $G \approx 15 \cdot (C/\lambda)^2 \cdot n \cdot (S/\lambda)$, da para esta geometría (C/λ=1.05, n=10, S/λ=0.233) un valor de referencia de ~16dBi — más alto que los 12.46dBi simulados aquí, pero del mismo orden de magnitud; la diferencia es esperable dado que la fórmula de Kraus es una aproximación empírica de rango limitado y esta simulación usa un plano de tierra idealizado infinito con una geometría de alimentación concreta, no el modelo abstracto de la fórmula.

## Plano de tierra: limitación explícita del modelo

Se modela como un **plano de tierra infinito perfectamente conductor** (tarjeta de tierra de NEC2), la forma estándar de simular antenas respaldadas por reflector en NEC2 — distinta a la técnica de malla de hilos usada para el reflector de la biquad (elegida aquí a propósito, para no repetir siempre la misma técnica y porque el plano infinito es más estándar para este tipo concreto de antena). El reflector físico real será un disco metálico finito (~85-100mm), no infinito — la ganancia y el patrón reales diferirán algo de este modelo idealizado, más notablemente en el lóbulo trasero/patrón fuera de eje que en la ganancia de pico en el eje.

## Soporte mecánico

Ver [`antenna/helix_support.scad`](helix_support.scad): base + 3 varillas guía a 120° con un agujero pasante por cada vuelta, para enhebrar el hilo de cobre a mano — técnica de construcción real de hélices caseras (más ligera y sencilla que intentar imprimir la propia forma helicoidal). El plano de tierra metálico real se atornilla por debajo, no es parte de la pieza impresa.

<img src="../assets/helix_support_preview.png" width="350" alt="Render del soporte de varillas guía de la hélice">

**Validado geométricamente** con el mismo procedimiento que el resto del portfolio (render STL + `trimesh`): 1 único componente de volumen positivo, correcto en el primer intento.

**Limitación explícita**: la altura total de la pieza (~296mm) puede exceder el volumen de impresión de impresoras 3D domésticas más pequeñas — si es el caso, cada varilla necesitará partirse en tramos con empalme (no modelado en esta pasada).

## Segundo intento: primera vuelta ahusada (resultado inconcluyente por convergencia)

Script: `sim/helix_24_tapered_nec2.py` → `sim/helix_24_tapered_final.json`. El paso de las primeras 0.5–1 vueltas crece linealmente desde `f·S` hasta `S` (el conductor discurre casi paralelo al plano de tierra), técnica clásica de transición de impedancia en hélices.

| Mallado (puntos/vuelta) | Zin hélice ahusada (T=0.5, f=0.25) | VSWR₅₀ |
|---|---|---|
| 16 | 73.8 + 2.1j Ω | 1.48 |
| 24 | 47.4 + 11.8j Ω | 1.28 |
| 36 | 28.4 + 4.0j Ω | 1.78 |
| 48 | 18.8 − 3.9j Ω | 2.68 |

**Hallazgo:** la Zin simulada **no converge** con el mallado (la alimentación en el primer segmento, junto al plano de tierra, es sensible a la longitud de segmento; probar una alimentación vertical de longitud fija tampoco estabiliza la reactancia). El "VSWR 1.28" del mejor punto de rejilla es un artefacto de discretización y **no se cita como adaptación lograda**. Esto además relativiza el valor 173−155j Ω de la hélice uniforme: tampoco es una cifra fiable.

**Lo que sí converge:** la ganancia pico (≈0.2 dB entre 24 y 48 puntos/vuelta): uniforme 12.46–12.68 dBi, ahusada 14.01–14.23 dBi (+1.5 dB, consistente entre mallados; pendiente de contrastar con medición y plano finito).

**Conclusión:** la adaptación se decide con NanoVNA sobre la antena construida (recortar/ahusar la primera vuelta y medir). La simulación sirve aquí para ganancia y patrón, no para Zin absoluta.

## Qué queda pendiente

- [x] Simular la hélice en NEC2 (con la geometría reconstruida a mano tras el bug de `geo.helix()`) — `sim/helix_24_nec2.py`
- [x] Verificar por simulación propia el rango C/λ recomendado por Kraus, no solo citarlo
- [x] Diseñar y validar geométricamente el soporte de varillas guía
- [x] Intentar adaptar la impedancia por simulación (barrido de separación hélice-plano de tierra) — resultado negativo, documentado con honestidad, no oculto
- [ ] Adaptación real: tira plana de Kraus o sección de cuarto de onda (requieren geometría de parches, fuera de alcance de esta pasada) o ajuste empírico con NanoVNA
- [ ] Diseñar el plano de tierra metálico real (disco, ~85-100mm) y su conector SMA
- [ ] Fabricar (soporte + hilo + plano de tierra) y medir Zin/VSWR reales con NanoVNA — la comparación contra esta simulación es especialmente interesante dado que ni el valor base ni el intento de adaptación por hueco coinciden con la regla simplificada de Kraus
- [ ] Medir ganancia/patrón real y comparar contra el patrón simulado con plano de tierra infinito

## Estado

🟡 Simulación NEC2 completa (con un contratiempo real de biblioteca resuelto y documentado) y soporte mecánico validado geométricamente. Intento de adaptación de impedancia por simulación (barrido de separación al plano de tierra) con **resultado negativo real**, documentado sin maquillar. Matching por técnicas de parches (tira de Kraus, cuarto de onda) y plano de tierra real pendientes de diseñar; fabricación y medición pendientes de hardware — la propia inconsistencia con la regla de Kraus hace que la medición real sea más necesaria que en las otras dos antenas del proyecto, no menos.
