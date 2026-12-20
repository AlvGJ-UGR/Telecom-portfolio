# Diseño de antena: Yagi-Uda de 3 elementos para 868 MHz (banda ISM EU)

## Elección de topología y frecuencia

De las tres topologías previstas en el enfoque del proyecto (Yagi, biquad, helicoidal), se empieza por la **Yagi-Uda de 3 elementos** porque:

- Es la topología con el modelo teórico más maduro y más simulado en la literatura (código de referencia disponible, comportamiento bien caracterizado), lo que la hace ideal como primera antena simulada del proyecto — sirve para validar la metodología de simulación antes de aplicarla a diseños más específicos (biquad, helicoidal).
- La banda elegida, **868 MHz (ISM EU, 863-870 MHz)**, es la misma banda que usan los módulos LoRa SX1276/78 del Proyecto 04 — la antena diseñada y caracterizada aquí es directamente reutilizable como antena direccional de banda LoRa para ese proyecto (p. ej. como antena de un nodo de grupo con mejor alcance direccional que un látigo omnidireccional), en vez de quedar como un ejercicio aislado.

## Herramienta de simulación: NEC2 real, no 4nec2

El enfoque original del proyecto (`README.md`) menciona 4nec2, que es una interfaz gráfica de Windows sobre el motor de cálculo NEC2. En este entorno de trabajo no hay acceso a esa GUI, así que se usa **PyNEC** (wrapper Python de `nec2++`, la reimplementación en C++ del mismo motor NEC2 que usa 4nec2 por debajo). Es una decisión de ingeniería explícita, no un atajo: mismo motor de cálculo, pero con interfaz programática, lo que permite:

- Barridos paramétricos automatizados (separación entre elementos, ajuste de resonancia) en vez de tanteo manual campo a campo en una GUI.
- Resultados versionables (script + JSON de resultados en el repositorio), reproducibles por cualquiera que clone el repo y ejecute el script.
- Guardar el propio proceso de diseño (qué se probó, qué se descartó y por qué), no solo el resultado final.

Antes de fiarse de ningún resultado del Yagi, se validó el motor con un caso de referencia conocido: un dipolo de media onda en espacio libre debe dar una impedancia de entrada cercana a los ~65-75 Ω resistivos citados universalmente en la teoría de antenas. La simulación de control dio **79.5 + 20.9j Ω** para un dipolo ligeramente más corto que λ/2 (0.48λ total, coherente con tener aún algo de reactancia inductiva positiva antes de alcanzar la longitud de resonancia exacta) — del orden de magnitud correcto, lo que da confianza en la configuración del motor antes de pasar a una geometría más compleja.

## Parámetros de partida (heurística clásica, punto de arranque, no resultado final)

Frecuencia de diseño: **f = 868 MHz** → λ = 345.38 mm

Se parte de las proporciones clásicas citadas de forma consistente en la literatura de antenas de radioafición para un Yagi de 3 elementos (punto de arranque razonable, **no** una tabla optimizada tipo NBS/ARRL verificada para este caso concreto — eso queda como posible refinamiento futuro):

| Elemento | Longitud de partida |
|---|---|
| Reflector | 1.05 × driven ≈ 171.53 mm |
| Driven (dipolo) | 0.473 λ ≈ 163.37 mm |
| Director | 0.95 × driven ≈ 155.20 mm |
| Separación (ambas, inicial) | 0.20 λ ≈ 69.08 mm |

Diámetro de conductor: **2 mm** (hilo/varilla de cobre rígido), coherente con el calibre ya usado en el resto del portfolio (Proyecto 01: 1-1.5 mm; aquí ligeramente más grueso por ser un elemento más largo y por buscar un boom autoportante).

## Metodología: simular y ajustar, no calcular a mano y confiar

Con las dimensiones de partida, la simulación en 868 MHz da una impedancia muy alejada de 50 Ω resistivos y con reactancia significativa (Zin ≈ 15.6 + 41.8j Ω, VSWR₅₀ ≈ 5.6) — es esperable: las proporciones de partida son solo un punto de arranque, no un diseño ya resonante para esta separación y calibre concretos.

**Paso 1 — Resonancia**: se ajusta la longitud del driven element (búsqueda por bisección sobre la reactancia simulada, no un cálculo cerrado) hasta que la parte reactiva de Zin se anula en 868 MHz, con reflector/director y separación fijos. Esto es exactamente el mismo principio de "simular → medir → ajustar" que se usará después con el NanoVNA sobre la antena física — aquí se aplica primero en simulación.

**Paso 2 — Trade-off de separación entre elementos**: la separación entre elementos afecta simultáneamente a la ganancia, la relación delante-atrás (F/B) y la resistencia de radiación (que determina cuánto se aleja la impedancia de los 50 Ω del cable coaxial). Se barre la separación (igual para reflector-driven y driven-director, por simplicidad — refinamiento futuro: optimizar cada separación de forma independiente) entre 0.10λ y 0.30λ, retunando el driven element en cada punto:

| Separación (λ) | Driven ajustado (mm) | Zin (Ω) | VSWR₅₀ | Ganancia pico (dBi) | F/B (dB) |
|---|---|---|---|---|---|
| 0.10 | 165.28 | 13.24 − 0.41j | 3.78 | 7.51 | **18.60** |
| 0.15 | 159.92 | 9.83 + 0.34j | 5.09 | 8.80 | 13.27 |
| 0.20 | 154.56 | 12.92 + 0.43j | 3.87 | **9.35** | 7.87 |
| **0.25** | **149.20** | **28.26 − 0.47j** | **1.77** | 8.32 | 5.34 |
| 0.30 | 147.67 | 66.30 − 0.50j | 1.33 | 6.57 | 3.91 |

(Datos completos en [`sim/spacing_sweep_results.json`](../sim/spacing_sweep_results.json); gráfica: `assets/yagi_868_spacing_tradeoff.png`)

El resultado confirma el comportamiento esperado de un Yagi parasitario: separaciones muy cerradas (0.10-0.20λ) dan más ganancia pero una resistencia de radiación muy baja (≪50Ω, típico de este tipo de acoplamiento fuerte) — inviable para alimentar directamente con coaxial de 50Ω sin una red de adaptación. Separaciones más amplias suben la resistencia hacia 50Ω pero sacrifican ganancia y F/B.

## Diseño elegido: separación 0.25λ

Se elige **0.25λ (86.35 mm)** como compromiso: es el primer punto del barrido con **VSWR₅₀ < 2 sin ninguna red de adaptación** (1.77), manteniendo una ganancia todavía respetable (8.32 dBi) — se prioriza la posibilidad de alimentar y caracterizar la antena de forma simple y medible con el NanoVNA (objetivo explícito de este proyecto) sobre exprimir el último dB de ganancia, siguiendo el mismo criterio de "facilidad de construcción/medición sobre rendimiento pico" ya aplicado en el Proyecto 01 al elegir ground-plane sobre colineal.

**Limitación conocida de esta elección**: la relación delante-atrás cae a 5.34 dB, notablemente peor que en las separaciones más cerradas. Es una antena bidireccionalmente menos limpia de lo ideal para uso en un gateway LoRa (Proyecto 04) donde interesa rechazar señal de la parte trasera. Queda como refinamiento futuro optimizar longitudes de reflector/director de forma independiente (en vez de las proporciones fijas 1.05×/0.95× usadas aquí) para intentar recuperar F/B sin perder la resistencia de radiación practicable — no se ha hecho en esta sesión porque añade una dimensión más al espacio de búsqueda y el resultado actual ya es suficiente para pasar a fabricación y medición real, que es lo que va a dar el dato definitivo (ver "Qué queda pendiente").

### Dimensiones finales (a NEC2, pendientes de contrastar con NanoVNA real)

| Parámetro | Valor |
|---|---|
| Frecuencia de diseño | 868 MHz |
| Reflector | 171.53 mm |
| Driven (dipolo recto) | 149.20 mm |
| Director | 155.20 mm |
| Separación reflector–driven | 86.35 mm |
| Separación driven–director | 86.35 mm |
| Longitud de boom | 172.69 mm |
| Diámetro de conductor | 2 mm |
| Zin simulada @ 868 MHz | 28.26 − 0.47j Ω |
| VSWR₅₀ simulada @ 868 MHz | 1.77 |
| Ganancia pico simulada | 8.32 dBi |
| F/B simulado | 5.34 dB |

VSWR simulado en banda: `assets/yagi_868_vswr.png` · Patrón de radiación azimutal simulado: `assets/yagi_868_pattern.png` · JSON completo: [`sim/yagi_868_final_results.json`](../sim/yagi_868_final_results.json)

## Alimentación: por qué previsiblemente hará falta un balun, y el driven recto es solo el punto de partida

El driven element modelado es un **dipolo recto simulado con fuente de tensión ideal en el centro**, no un dipolo doblado (folded dipole). Es una simplificación deliberada para esta primera pasada de simulación (más simple de definir en NEC2 y de interpretar). Dos consecuencias reales a tener en cuenta antes de fabricar:

1. **Balun**: alimentar un dipolo (elemento simétrico) con cable coaxial (línea no simétrica) sin balun introduce corrientes de modo común en la malla del coaxial, que distorsionan el patrón de radiación real respecto al simulado (el patrón simulado asume una fuente ideal sin este efecto). Igual que en la QFH del Proyecto 03, la solución más simple y estándar es un balun de choque (vueltas del propio coaxial cerca del punto de alimentación) — no se ha simulado su efecto, se documenta como paso de fabricación pendiente.
2. **Adaptación fina**: 28.26 Ω simulados sobre 50 Ω dan VSWR 1.77 — usable sin adaptación para pruebas, pero mejorable. Si tras medir con el NanoVNA real se confirma una resistencia similar, un dipolo doblado (folded dipole) en vez de recto es la vía estándar más simple para subir la impedancia (factor ~4× teórico), lo que llevaría la resistencia simulada hacia ~110 Ω — probablemente demasiado, así que la primera comprobación práctica debe ser con el driven recto tal cual, y solo si el ROE medido lo justifica pasar a un dipolo doblado o a un match en L. No se da por buena esta cifra del 4× sin verificarla con su propia simulación — se apunta aquí como la dirección de diseño más probable, no como un resultado ya calculado.

## Qué queda pendiente

- [x] Simular el diseño Yagi en NEC2 (script reproducible, no valores sueltos) — `sim/yagi_868_nec2.py`
- [x] Barrer al menos un parámetro de diseño (separación) y documentar el trade-off con datos reales de simulación
- [x] Elegir un diseño final con justificación explícita, incluyendo sus limitaciones conocidas (F/B)
- [x] Diseñar el soporte 3D (boom + soportes de elemento como pieza única) y validar su geometría (manifold + conectividad real, no solo "compila sin error") — `yagi_support.scad`
- [x] Diseñar el montaje al mástil como pieza independiente, sin comprometer la integridad estructural del boom — `yagi_mast_mount.scad`, validado geométricamente
- [ ] Verificar el footprint del conector SMA panel-mount contra el conector físico real antes de imprimir
- [ ] Fabricar los elementos (varilla/hilo de cobre 2 mm) e imprimir el soporte
- [ ] Añadir balun de choque en el punto de alimentación
- [ ] Medir S11/ROE reales con el NanoVNA y comparar contra la curva simulada de `assets/yagi_868_vswr.png` — **esta comparación simulación-vs-medición es el resultado más valioso del proyecto, y de todo el portfolio en cuanto a rigor de medición**
- [ ] Si el ROE medido lo justifica, iterar hacia un dipolo doblado o un match en L, re-simulando antes de re-fabricar
- [ ] Diseñar y simular la biquad y la helicoidal (siguientes antenas del proyecto), reutilizando la misma metodología y el mismo script de validación de motor (dipolo de referencia) como punto de partida

## Soporte impreso en 3D

Ver [`antenna/yagi_support.scad`](yagi_support.scad): boom + los tres soportes de elemento, modelados como **una sola pieza fundida** (no piezas sueltas a ensamblar), con las dimensiones tomadas directamente de este diseño (no son valores de ejemplo).

<img src="../assets/yagi_support_preview.png" width="500" alt="Render del soporte de la Yagi 868MHz">

El modelo se ha **validado geométricamente antes de darlo por bueno**, no solo escrito y asumido correcto:

1. Renderizado a STL con OpenSCAD (`openscad -o yagi_support_test.stl yagi_support.scad`) — confirma que la geometría es manifold ("Simple: yes").
2. Comprobación de conectividad real de la malla con `trimesh` (`m.split()`): un primer intento de la pieza salió con **15 volúmenes desconectados** — los soportes de elemento no estaban realmente fundidos con el boom, solo "tocando" sin solape real, un fallo de fabricación real (se habría impreso como piezas sueltas cayéndose del boom). Corregido pasando de un enfoque de "hueco de inserción a presión" (pensado para piezas sueltas, como en `mount.scad`/`qfh_support.scad`) a bloques que se solapan directamente con el volumen del boom. Tras la corrección: **un único componente de volumen positivo** (la pieza imprimible completa) más las cavidades internas esperables (hueco interior del boom para ahorrar material, canales de hilo) — confirmado que imprime como una sola pieza.

**Alcance deliberadamente limitado en esta pasada**: el montaje al mástil se ha dejado fuera. Un primer diseño de abrazadera con corte de apriete a presión resultó, al revisar la geometría, en riesgo real de seccionar el boom por completo en ese punto — un fallo estructural, no cosmético. Se prefiere entregar un modelo más limitado pero correcto que uno más completo sin validar; el montaje al mástil queda pendiente como pieza independiente (mismo enfoque que `rotor_mount.scad` del Proyecto 03: abrazadera atornillada, no fundida con un corte que atraviese la sección estructural del boom).

**Montaje al mástil — resuelto como pieza separada**: ver [`antenna/yagi_mast_mount.scad`](yagi_mast_mount.scad). Abrazadera con corte de apriete a presión + placa de fijación de 4 tornillos M3, pensada para atornillarse a la cara inferior del boom **sin cortar ninguna sección estructural del boom** (a diferencia del primer intento descartado). Validada con el mismo procedimiento (render STL + comprobación de conectividad con `trimesh`): 1 único componente, manifold.

<img src="../assets/yagi_mast_mount_preview.png" width="400" alt="Render del montaje al mástil (pieza separada)">

**Otra limitación conocida, documentada en el propio fichero**: el footprint del conector SMA panel-mount es una aproximación (cilindro con el diámetro de taladro habitual) — no se ha verificado contra las medidas de un conector real. Confirmar antes de imprimir la pieza final.

Todo el diseño está en código, no en valores sueltos copiados a mano:

- [`sim/yagi_868_nec2.py`](../sim/yagi_868_nec2.py) — geometría, ajuste de resonancia por bisección sobre la reactancia simulada, cálculo de patrón de radiación y barrido de VSWR en banda. Ejecutable con `pip install PyNEC` + `python3 yagi_868_nec2.py`.
- [`sim/yagi_868_final_results.json`](../sim/yagi_868_final_results.json) — resultados numéricos completos del diseño elegido (impedancia, VSWR en banda, patrón de radiación).
- [`sim/spacing_sweep_results.json`](../sim/spacing_sweep_results.json) — datos completos del barrido de separación que motivó la elección de diseño.
- [`yagi_support.scad`](yagi_support.scad) — modelo paramétrico del soporte 3D, validado como pieza única manifold (ver sección anterior).

## Estado

🟡 Simulación NEC2 y soporte 3D completos y validados (geometría manifold + conectividad real comprobada, no solo "compila") para la topología Yagi (primera de las tres previstas en el proyecto). Pendiente: montaje al mástil, verificación del footprint del conector, fabricación, balun, y medición real con NanoVNA — que es, en última instancia, la validación que de verdad importa para este proyecto (ver README del Proyecto 02: "medir con VNA es la diferencia entre 'hice una antena' y 'sé diseñar antenas'").
