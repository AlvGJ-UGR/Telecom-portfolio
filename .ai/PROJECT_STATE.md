# PROJECT STATE

> Este documento representa el estado actual del repositorio y debe mantenerse actualizado tras cada sesión de trabajo.

---

# Estado general

Proyecto:

Portfolio de Ingeniería RF & Telecomunicaciones

Versión:

v0.1.0 (Development)

Estado:

🟡 Desarrollo activo — buena parte del trabajo de diseño/software está por delante del trabajo de hardware real. Ningún proyecto tiene todavía datos experimentales.

---

# Proyecto prioritario

**03 - Satellite Ground Station**

Prioridad:

⭐⭐⭐⭐⭐

Motivo:

Es el proyecto con mayor valor técnico y el que mejor demuestra conocimientos de:

* SDR
* RF
* Satélites
* ESP32
* Control de motores
* Diseño mecánico
* Procesamiento de señal
* Automatización

---

# Última sesión (2026-12-28)

Trabajo realizado

* **Fix de CI preexistente**: el job `project-03-bridge-tests` fallaba en GitHub Actions desde hace varias runs (no por cambios recientes): no instalaba dependencias y `tests/test_satellite_map.py` importa `numpy`. Añadido paso `pip install numpy skyfield` en `.github/workflows/ci.yml`. Causa raíz confirmada reproduciendo el fallo con un venv limpio y verificando 62/62 OK tras el fix.

---

# Sesión 2026-12-27

Trabajo realizado

* Repo: **organización y presentación** — la CI ahora ejercita la suite completa del Proyecto 03 (nuevo job `project-03-gui-sdr-tests`: 173 tests gui+sdr con Python 3.11; antes solo corrían los del bridge rotctld). `.gitignore` ampli (`*.zip`, `.pytest_cache/`). README raíz (ES/EN) y README del Proyecto 03 documentan el subsistema de software PC (GUI web mission-control, `sdr/`); sitio GitHub Pages (`docs/index.html`) actualizado con la consola web y el dogfood del generador Doppler.
* Higiene: `projects/03-satellite-ground-station/gui.zip` (backup obsoleto de 82 MB con `.venv` dentro, no trackeado) movido a `/tmp/opencode/gui_backup_2026-12-23.zip` — preservado, no destruido.
* Verificado: 173 tests OK con el comando exacto de CI; HTML del sitio parsea sin errores.

---

# Sesión anterior (2026-12-26)

Trabajo realizado

* Proyecto 03: **Fase G — preparación de software para la cadena SDR (sin hardware, sin medidas inventadas)** — nuevo paquete `sdr/` desacoplado de `gui/`: `sdr/frequency_table.py` (7 perfiles de servicio 137 MHz con trazabilidad: estado verificado del servicio y frecuencias marcadas `community-unverified`), `sdr/doppler_schedule.py` (generador de horarios Doppler que reutiliza el motor SGP4 de `gui/skyfield_tracker.py`; CSV/JSON; CLI con códigos de salida 0/1/2; `--sat-name` sin `--tle` explica que la tabla no lleva TLE y da la URL de CelesTrak), `sdr/reception_chain_design.md` (documento de diseño: estado real del servicio 137 MHz — APT extinto desde 2025-08-19, LRPT Meteor-M2 3/4 único objetivo operativo —, parámetros de señal verificados contra fuentes primarias, comparativa de antenas V-dipolo/QFH/Yagi, flowgraph GNU Radio LRPT, estrategia Doppler A+C con B documentada, procedimiento experimental pendiente de hardware). 37 tests headless nuevos (total suite 173 OK).
* Proyecto 03: **bugfix en `gui/skyfield_tracker.py`** — `current_position(t)` crasheaba (`AttributeError: 'Angle' object has no attribute 'km'`) cuando el satélite estaba sobre el horizonte: `elevation_km` usaba `alt.km` siendo `alt` un ángulo skyfield. Corregido con aproximación esférica documentada (ley del coseno, R=6371 km) a partir del rango topocéntrico y la elevación aparente; test de regresión añadido que recorre 24 h muestreando cada 5 min.
* Dogfood real del generador: TLEs CelesTrak de Meteor-M2 3/4 (descargados 2026-12-26, ambos operativos) → 16-17 pases en 48 h desde Madrid, elevaciones máximas hasta ~34°, shifts Doppler −2996…+2995 Hz en 137.1 MHz (coherente con LEO mm≈14.2: Δf = f·v/c ≈ 3 kHz).
* `.ai/MASTER_PLAN.md` (Fase G: preparación de software marcada `[x]`, resto anotado con estado), `.ai/PROJECT_STATE.md`, `CHANGELOG.md`, `.ai/DECISIONS.md` (estructura del paquete `sdr/` y duplicación deliberada de `validate_freq`) actualizados.

---

# Sesión anterior (2026-12-25)

* Proyecto 03: **Redesign visual de la GUI web — dirección de arte "ORBITAL CONSOLE"** — reescrito `gui/web/static/css/style.css` con identidad propia inspirada en consolas de misión aeroespaciales industriales: fondo de vacío espacial con starfield CSS (`body::before` radial-gradients) + rejilla/viñeta (`body::after`), acento ámbar de instrumentos `#f2a33c` para marca y acciones primarias, teal de telemetría `#38d1cc`, tipografía mono-forward (micro-labels en mayúsculas con letter-spacing, numerales tabulares), paneles angulosos (radius 3-4px) con brackets HUD via `::before/::after`, scanlines sobre canvas y consola de log, LEDs de estado en badges, bloqueo `prefers-reduced-motion`, nuevo breakpoint 640px (KPIs 2 columnas, topbar envolvente). Paleta de los canvas actualizada en `app.js` (series AZ/EL, trail del skyplot, punto de posición). `index.html`: meta `color-scheme: dark`, favicon SVG inline data-URI, `role="log"` en la consola. Verificado con capturas headless (Chrome/Firefox) en 1440×900 y 620×900, API ejercitada end-to-end (demo TLEs, select, tracking, history, doppler, logs) y 135 tests OK.
* Proyecto 03: **Fase F completada — logs y configuración** — nuevo módulo `gui/settings.py` (esquema tipado con validación que recoge todos los errores, coerción de tipos, guardado atómico, rutas XDG, `resolve()` con precedencia CLI > archivo > defaults) + logging rotatorio a fichero integrado con el controlador vía `log_sink` (fuera del lock, aislado con try/except). 31 tests nuevos (`gui/test_settings.py`), total 135 OK. Smoke tests de ambos entry points verificados con XDG aislados.
* Proyecto 03: `gui/gui.py` y `python3 -m gui.web` comparten ahora exactamente la misma resolución de settings y logging; flags nuevos `--config`, `--log-file`, `--no-log-file`, `--save-settings`.
* `.ai/MASTER_PLAN.md`, `.ai/PROJECT_STATE.md`, `CHANGELOG.md` actualizados tras el milestone.

---

# Sesión anterior (2026-12-24)

Trabajo realizado

* Proyecto 03: **GUI web local con arquitectura desacoplada (Opción A)** — backend Flask (REST + SSE) en 127.0.0.1:8037 y frontend estático sin build; `gui/controller.py` como único consumidor de los módulos de dominio (TLE, rotctld, skyfield) con hilo de seguimiento daemon, reconexión no bloqueante y `snapshot()` JSON-safe; frontend dark "mission control" con KPIs, tabla de pases, gráficos Az/El canvas, skyplot polar y consola de logs. 104 tests OK (61 legacy intactos). Entry points: `python3 gui/gui.py` y `python3 -m gui.web`.
* Proyecto 03: `gui/gui.py` reescrito como launcher retrocompatible; GUI Tkinter original preservada en `gui/legacy_tk_gui.py`.
* `.ai/MASTER_PLAN.md`, `.ai/PROJECT_STATE.md`, `CHANGELOG.md` actualizados tras el milestone.

---

# Sesión anterior (2026-12-23)

Trabajo realizado

* Proyecto 03: **Mejoras visuales GUI** — tema oscuro completo (COLOR_BG, COLOR_ACCENT, etc.), widget StatusIndicator para feedback visual, TrackingPlot con fondo oscuro y mejor styling, InfoLabel con mejor tipografía, emojis en títulos de paneles, botones con colores de acento (primarias vs destructivas), mejora layout del panel central (grid para posición actual), panel estado con indicadores visuales, log con fuente Consolas y fondo oscuro, ventana ampliada a 1280x850. 61 tests OK.
* Proyecto 03: **GUI completa implementada** (Fase F) — aplicación Tkinter + matplotlib con gestión TLE, predicción de pases, seguimiento Az/El en tiempo real, corrección Doppler, control de rotor (demo/real). 61 tests OK.
* Proyecto 03: corregidos bugs de parseo TLE (epoch, mean_motion, semi-major axis), compatibilidad skyfield 1.55 (Time.utc CalendarTuple, EarthSatellite sin line1/line2), imports en tests, y lazy exports PEP 562 en `gui/__init__.py`.
* Proyecto 01: documentación completa — memoria técnica (`docs/technical_memo.md`) con fundamentos teóricos (SDR, ADS-B, Welch, Haversine, ground-plane), arquitectura, análisis de resultados, conclusiones y trabajo futuro. README actualizado con enlace a la memoria.
* Proyecto 01: código completo validado con 100 tests (spectrum_analyzer 11, waterfall 13, adsb_logger 9, adsb_map 14, adsb_stats 15).
* Proyecto 03: `kinematics.py` (25 tests), `satellite_map.py` (23 tests) — cálculo orbital y visualización sin hardware.
* MASTER_PLAN.md, PROJECT_STATE.md, CHANGELOG.md actualizados tras cada módulo.
* Sin mediciones reales: todo sigue siendo diseño/simulación/demo.

README raíz y `docs/README.md` ya alineados con la realidad del repo.

---

# Sesión anterior (2026-07-03)


Trabajo realizado

* Detectado que el Proyecto 03 no tenía ninguna tarea de software pura pendiente (todo lo restante depende de hardware/decisiones de materiales), así que se ha avanzado el Proyecto 02 (siguiente prioridad de `MASTER_PLAN.md` con trabajo ejecutable en software).
* Instalado y validado PyNEC (wrapper Python de `nec2++`, motor NEC2 real) contra un caso de referencia conocido (dipolo de media onda) antes de confiar en resultados de geometrías más complejas.
* Diseñada, simulada y documentada una **Yagi-Uda de 3 elementos para 868 MHz** (banda ISM EU, misma banda que el Proyecto 04): ajuste de resonancia por simulación (no cálculo cerrado), barrido paramétrico de separación entre elementos con datos reales de trade-off ganancia/impedancia/F-B, y diseño final elegido con justificación explícita y limitaciones documentadas.
* Diseñado el **soporte 3D paramétrico** de esa Yagi (boom + 3 soportes de elemento en una sola pieza) y **validado geométricamente antes de darlo por bueno**: instalado OpenSCAD, renderizado a STL, y comprobada la conectividad real de la malla con `trimesh`. Se detectó y corrigió un fallo real (la primera versión generaba 15 volúmenes desconectados — los soportes no estaban fundidos con el boom, se habrían caído al imprimir); tras la corrección, un único componente de volumen positivo (pieza imprimible completa). El montaje al mástil se dejó fuera deliberadamente tras detectar que un primer intento de integrarlo arriesgaba seccionar el boom estructuralmente.
* Todos los resultados numéricos, gráficas y comprobaciones geométricas provienen de herramientas realmente ejecutadas en esta sesión (scripts, JSON, render STL incluidos), no de valores inventados.

---

Archivos modificados

* `projects/02-antenna-design-vna/README.md` (de "no iniciado" a Yagi simulada + soporte 3D validado)
* `projects/02-antenna-design-vna/antenna/yagi_design.md` (sección de soporte 3D añadida)
* `MASTER_PLAN.md` (Proyecto 02: investigación, diseño de la Yagi, y avance de fabricación marcados)
* `PROJECT_STATE.md`
* `CHANGELOG.md`

Archivos nuevos

* `projects/02-antenna-design-vna/antenna/yagi_design.md`
* `projects/02-antenna-design-vna/antenna/yagi_support.scad`
* `projects/02-antenna-design-vna/sim/yagi_868_nec2.py`
* `projects/02-antenna-design-vna/sim/yagi_868_final_results.json`
* `projects/02-antenna-design-vna/sim/spacing_sweep_results.json`
* `projects/02-antenna-design-vna/assets/yagi_868_vswr.png`
* `projects/02-antenna-design-vna/assets/yagi_868_pattern.png`
* `projects/02-antenna-design-vna/assets/yagi_868_spacing_tradeoff.png`
* `projects/02-antenna-design-vna/assets/yagi_support_preview.png`

---

Decisiones tomadas

* Ninguna decisión de arquitectura de las que requieren entrada en `DECISIONS.md` (son decisiones de herramienta/diseño de bajo nivel — PyNEC en vez de 4nec2, alcance limitado del soporte 3D sin montaje al mástil —, justificadas inline en `yagi_design.md` y en los comentarios del propio `.scad`, no decisiones de arquitectura del sistema).

---

# Estado de proyectos

## Proyecto 01 — SDR Fundamentals

Estado:

🟡 En progreso — pipeline de software completo y validado en modo demo; falta hardware real.

Último avance:

* Antena ground-plane λ/4 para 1090 MHz diseñada y justificada (`antenna/antenna_design.md`), con modelo 3D paramétrico (`antenna/mount.scad`).
* Cuatro scripts completos con modo `--demo`: `spectrum_analyzer.py` (Welch, PSD, 11 tests), `waterfall.py` (tiempo-frecuencia con PSD de Welch, colormap configurable, 13 tests), `adsb_logger.py` (CSV con Haversine+bearing, 9 tests), `adsb_map.py` (matplotlib + folium, aviones coloreados por altitud, 14 tests).
* **estadísticas ADS-B — nuevo**: `adsb_stats.py` (15 tests OK) — analisis de logs con 3 modos de salida (consola texto, HTML interactivo con jinja2, PNG con 6 graficos matplotlib). Incluye: distribucion por altitud (9 bandas), rango (6 bandas), cuadrante (8 sectores), top 10 aeronaves, estadisticas descriptivas (min/max/mediana/media/desv). Demo con 500 aviones sinteticos (distribucion lognormal de altitud).
* Hay un CSV demo real (`data/adsb_log_demo.csv`, 30 detecciones sintéticas) que demuestra el pipeline end-to-end.
* Guía de instalación completa (`docs/setup_guide.md`).
* **Memoria técnica completa** (`docs/technical_memo.md`, 2026-12-21) — fundamentos teóricos (SDR, ADS-B, Welch, Haversine, ground-plane λ/4), arquitectura del sistema, diseño de hardware (antena RTL-SDR, dump1090), especificaciones de cada módulo de software (spectrum_analyzer, waterfall, adsb_logger, adsb_map, adsb_stats), resultados de validación demo, conclusiones (logros, limitaciones, lecciones), trabajo futuro y referencias bibliográficas.

Pendiente:

* Estadísticas — análisis y visualización de datos de logging (distribuciones, métricas de cobertura, etc.).
* Imprimir y soldar la antena.
* Captura real de espectro y logging ADS-B con coordenadas reales.
* Gráfico de cobertura real y comparación antena casera vs. stock del dongle.

---

## Proyecto 02 — Antenna Design + NanoVNA

Estado:

🟡 En progreso — las 3 antenas previstas (Yagi 868MHz, biquad 2.4GHz, helicoidal 2.4GHz) tienen diseño + simulación NEC2 + soporte 3D validado geométricamente. Ninguna fabricada ni medida todavía.

Último avance:

* **Yagi 868MHz**: diseño y soporte completos (ver sesión anterior); montaje al mástil resuelto como pieza separada y validada (`yagi_mast_mount.scad`), tras detectar que integrarlo fundido con el boom arriesgaba seccionarlo estructuralmente.
* **Biquad 2.4GHz**: radiador de doble lazo simulado (lado 33.07mm, gap 3mm, hilo 1mm) — Zin 53.68+0.08j Ω @ 2440MHz, VSWR₅₀=1.07 sin adaptación. Patrón bidireccional confirmado con datos reales (4.94dBi en ambos lóbulos, simetría exacta 0°/180°). Soporte de postes diseñado y validado como pieza única en el primer intento.
* **Reflector de la biquad — resuelto (simulación + mecánica)**: primer intento con hilos largos cruzados rechazado por NEC2 (geometría inválida, cruces sin nodo compartido); corregido construyendo la malla como grafo real de nodos. Barrido de distancia lazos-reflector (6 puntos) + comprobación de convergencia de malla (3 densidades). Diseño final: 0.28λ (34.4mm), reflector 85×145mm, Zin 39.26+13.10j Ω, VSWR₅₀=1.46, ganancia 8.07dBi. **Hallazgo documentado con honestidad**: F/B simulado de solo ~4dB, notablemente más bajo que la fama informal de la topología en la comunidad — confirmado que no es artefacto de malla (converge igual con 229, 512 y 1067 hilos). Marco físico diseñado (`biquad_reflector_frame.scad`), validado geométricamente.
* **Helicoidal axial 2.4GHz — nueva esta sesión**: 10 vueltas, radio 20.53mm, espaciado 28.60mm, C/λ=1.05 (verificado por barrido propio dentro del rango de Kraus, no solo citado). **Contratiempo real resuelto**: la primitiva nativa `geo.helix()` de PyNEC resultó tener un bug conocido y documentado en el repositorio de `necpp` (confirmado antes de descartarla); reconstruida a mano como poli-línea de segmentos rectos. Ganancia pico simulada 12.46dBi en eje. **Hallazgo documentado con honestidad**: la reactancia simulada (~-155Ω) no coincide con la regla simplificada de Kraus (~140Ω resistivo puro), y no se elimina barriendo C/λ — no se ha identificado la causa exacta ni se ha forzado una explicación. Soporte de varillas guía diseñado y validado geométricamente (1 único componente en el primer intento).
* Elegida 2.4GHz para biquad y helicoidal (no 868MHz) por tamaño práctico de fabricación y por ser la banda de referencia real para ambas topologías, no solo por comodidad.

Pendiente:

* Yagi: montaje del footprint SMA por verificar, fabricar, medir con NanoVNA.
* Biquad: elegir material real de la lámina del reflector, fabricar (lazos+soporte+reflector+coaxial), medir (incluye resolver la pregunta abierta del F/B real).
* Helicoidal: diseñar matching/ahusado del primer cuarto de vuelta, diseñar el plano de tierra metálico real, fabricar, medir (incluye resolver la pregunta abierta de la reactancia).
* **Las 3 antenas están en el mismo punto: diseño y simulación agotados razonablemente, fabricación y medición son el único camino que queda.**

---

## Proyecto 03 — Satellite Ground Station

Estado:

🟡 En progreso — subsistemas de software/diseño completos y probados en modo demo; sin fabricar ni montar.

Último avance:

* **Antena QFH**: metodología y justificación de topología completas (`antenna/qfh_design.md`); modelo 3D paramétrico con valores de ejemplo (`antenna/qfh_support.scad`), a la espera de las salidas reales de la calculadora de John Coppens.
* **Rotor Az/El — mejorado esta sesión (homing real)**: la revisión anterior asumía arranque en AZ=0°/EL=0°, una asunción falsa tras cualquier apagado. Añadidos finales de carrera y una secuencia de homing real: firmware v2 (`rotor_firmware.ino`) con comando `HOME`, y `rotctld_bridge.py` que lo dispara automáticamente al conectar con hardware real y bloquea el arranque del servidor hasta calibrar. **Validación geométrica de las 4 piezas mecánicas con OpenSCAD+trimesh encontró y corrigió un fallo real preexistente** (la horquilla de elevación eran en realidad 2 piezas sueltas sin conexión entre sí, nunca detectado antes de esta sesión). Lógica de homing del puente probada con mocks (éxito, timeout, parseo). Firmware revisado a mano pero **no se ha podido compilar** en este entorno (toolchain de Arduino requiere un dominio no permitido por la red del entorno — se intentó honestamente antes de descartarlo). Homing de azimut resuelto por completo (mecánica + firmware); homing de elevación resuelto a medias (falta el taco, que depende de una pieza — soporte de antena sobre el eje de elevación — que no existe todavía en el repositorio).
* **Cliente de seguimiento standalone**: `rotor/satellite_tracker.py`, que calcula Az/El real de un satélite concreto (Skyfield, no reimplementa SGP4) y lo manda al rotor por el mismo protocolo `rotctld` que usaría Gpredict, sin necesitar su GUI. Incluye predicción de próximo pase (`--predict-next-pass`) y modo `--dry-run`. **Validado en tres niveles**: (1) cálculo orbital contra el TLE de referencia oficial de Skyfield, comprobando continuidad física de la trayectoria; (2) integración end-to-end real lanzando `rotctld_bridge.py --demo` como servidor de verdad y conectando el tracker como cliente TCP real; (3) prueba con TLE real de NOAA 19 (algo desactualizado, detectado correctamente por el propio aviso de antigüedad del script) dando predicciones de pase físicamente coherentes. No sustituye la prueba con hardware real (rotor físico, latencia serie real).
* **Acoplador eje-mástil de elevación — nuevo esta sesión**: `rotor/elevation_antenna_mount.scad`, la pieza que faltaba para montar la antena QFH sobre el eje de elevación y cerrar el homing de ese eje (taco de homing incluido). Diseñada deliberadamente como pieza independiente (no fundida a coordenadas fijas del resto del rotor), porque su posición axial exacta depende de cuánto sobresale el eje real del motor — dato no verificado — así que se calibra en campo (montaje a presión + tornillo prisionero + ajuste angular manual), igual que un acoplador de eje comercial. **Validación geométrica encontró un segundo fallo real esta sesión**: el hub del eje y el zócalo del mástil resultaron ambos huecos justo en el punto de cruce de sus ejes (los taladros respectivos coinciden ahí), así que un primer diseño con solape de cajas delimitadoras no tocaba ningún material sólido de verdad; y un primer intento de pieza de unión tampoco alcanzaba la pared real del tubo del mástil (se quedaba dentro de su hueco). Corregido y reverificado: 1 único componente de volumen positivo. Con esto, el homing de elevación queda resuelto igual que el de azimut (mecánica completa en ambos ejes).
* **Fase B (integración Gpredict)**: metodología de actualización automática de TLE documentada (`docs/tle_update.md`) — fuentes CelesTrak, frecuencia recomendada. Primer punto de Fase B resuelto a nivel de diseño/documentación; configuración real en la instalación de Gpredict del usuario queda como tarea de un solo uso, no bloqueante.
* **Cinemática del rotor — nuevo**: `rotor/kinematics.py` (25 tests, todos OK) — cálculo de pasos entre posiciones Az/El, duración estimada, estrategia de camino más corto en azimut (evita girar 359° cuando basta con 1° en sentido contrario), validación de rangos con `ValueError`, warnings de movimientos problemáticos. CLI demo integrada. **No requiere hardware**: todo es cálculo matemático puro.
* **Visualización de satélite sobre mapa — nuevo**: `rotor/satellite_map.py` (23 tests OK) — ground track matplotlib/folium, circulo de cobertura, detección de pases. Soporta TLE real (skyfield) o demo LEO (ISS-like, 408 km). **No requiere hardware**: todo es cálculo orbital + visualización.

Pendiente inmediato:

* Elegir el conductor real (hilo vs. tubo de cobre) para poder ejecutar la calculadora QFH de John Coppens y obtener H1/Dc1/H2/Dc2 finales — **requiere una decisión del usuario, no es una tarea de software**.
* Configurar en la instalación real de Gpredict las fuentes TLE y la frecuencia de actualización según `docs/tle_update.md` (tarea de usuario, minutos, no bloquea el resto).
* Compilar `rotor_firmware.ino` con el IDE/`arduino-cli` real (no fue posible en este entorno, ver `rotor_design.md`) antes de flashear.
* Calibrar en campo el acoplador de elevación (`elevation_antenna_mount.scad`) contra el motor y el microswitch reales una vez montado el hardware.
* Probar `rotctld_bridge.py` contra Gpredict real (no solo el modo demo).
* Imprimir, montar y fabricar (antena QFH, rotor, soportes).

Bloqueadores:

* Los tres puntos restantes de Fase B (validar `rotctld_bridge.py` contra Gpredict real, error angular de seguimiento, compensación Doppler) y el resto de tareas del proyecto requieren hardware físico (impresora 3D, motores, microswitches, VNA/NanoVNA, RTL-SDR) y decisiones de materiales del usuario (elección de conductor QFH). No hay más avance de software puro posible en este proyecto sin eso — salvo diseñar la pieza de soporte de antena mencionada arriba, que sí es abordable en software.

---

## Proyecto 04 — LoRa Mesh (Alpine Tracking)

Estado:

🔵 Planeado — diseño y BOM cerrados, con asunciones explícitas pendientes de verificar.

Último avance:

README completo con arquitectura, diseño por fases (A/B/C), BOM y tabla explícita de asunciones activas (banda de antenas existentes, tipo de conector, viabilidad de hackear el GPS USB).

Pendiente:

Verificar cada asunción de la tabla (requiere inspección física de hardware que ya posee el usuario), luego comprar componentes y fabricar.

---

# Próxima tarea

Claude debe comenzar siempre por esta tarea salvo que el usuario indique otra.

> Las 3 antenas del Proyecto 02 (Yagi, biquad, helicoidal) y el rotor del Proyecto 03 tienen ya diseño + simulación + soporte 3D validado geométricamente. **No queda diseño de software razonable pendiente en ninguno de los dos proyectos** — lo que queda (matching de la helicoidal, plano de tierra metálico, footprint de conectores reales) son afinados menores, no nuevas piezas de ingeniería sustancial.
> **Recomendación explícita y ya repetida varias veces en sesiones anteriores**: el siguiente paso de valor real es hardware — impresora 3D, NanoVNA, Arduino/ESP32 + microswitches, dongle SDR RTL-SDR + antena 137 MHz — no más diseño. La preparación de software de la Fase G (SDR) ya está completa (2026-12-26: `sdr/` — tabla de frecuencias, generador Doppler dogfoodeado con TLEs reales, diseño de cadena documentado); todo lo restante de las Fases G–J depende de recepción real. Si se pide continuar en software de todos modos, las opciones que quedan son: (1) el matching de la helicoidal (ahusado de Kraus) y el plano de tierra metálico, (2) revisar/mejorar la calidad de la documentación existente (menos valioso a estas alturas que hardware, pero mejor que generar una cuarta antena sin necesidad clara), o (3) intentar de nuevo compilar el firmware del rotor por otra vía (p.ej. buscar un espejo de arduino-cli en un dominio permitido).

---

# Nota de contexto (no es una decisión de arquitectura tomada)

El usuario preguntó, a título informativo y sin restricción de presupuesto, qué antena sería la mejor opción para el Proyecto 03 si se pudiera elegir sin más criterio que el rendimiento. Respuesta dada: un **Yagi cruzado de polarización circular**, no la QFH actualmente elegida — razonamiento: la ventaja principal de la QFH (patrón hemisférico sin nulos, no necesita seguimiento) deja de pesar tanto una vez que el proyecto ya tiene un rotor Az/El de seguimiento activo funcional; con seguimiento real disponible, un Yagi cruzado de más elementos daría más ganancia (mejor SNR en pases bajos) a cambio de más carga mecánica/viento.

El usuario preguntó después, explícitamente, si al ser el rotor parte del proyecto (para calibrar con precisión el seguimiento) haría falta cambiar la antena. Respuesta dada: **no, se recomienda seguir con la QFH**, porque el rotor ya construido (motores 28BYJ-48, ~34mN·m de par) está dimensionado explícitamente para una antena ligera (100-200g, ver `rotor_design.md`); un Yagi cruzado es más pesado y con más carga de viento, y cambiarlo no es "solo cambiar la antena" — arrastra rediseñar la selección de motores (NEMA17+driver), la mecánica del rotor y el cálculo de par, es decir, una decisión de arquitectura nueva, no un ajuste. **Esto no cambia la decisión ya documentada en `qfh_design.md`.** Si el usuario decide en algún momento sí hacer ese cambio, debe registrarse en `DECISIONS.md` antes de tocar el diseño mecánico existente, precisamente porque invalidaría el dimensionado de motor ya justificado por cálculo.

---

# Riesgos conocidos

* Ningún proyecto tiene todavía datos experimentales reales (todo lo mostrado en READMEs como "resultados" es modo demo, correctamente etiquetado como tal). Riesgo de que el portfolio parezca menos avanzado de lo que la documentación sugiere si un revisor no lee las etiquetas de "demo" con atención.
* `qfh_support.scad` usa valores placeholder (H1/Dc1/H2/Dc2) explícitamente marcados como no válidos para imprimir — riesgo bajo porque está bien documentado, pero a vigilar para que no se imprima por error antes de ejecutar la calculadora real.
* `CHANGELOG.md` está referenciado en `CLAUDE.md` y en este mismo documento como parte del flujo de mantenimiento — existe y está actualizado, pero su formato es libre (no estricto Keep a Changelog).

---

# Deuda técnica

* `docs/roadmap.md` marca su tabla de presupuesto como no reconciliada con los BOM detallados por proyecto — pendiente de una pasada de reconciliación cuando los BOM estén más cerrados (especialmente Proyecto 04, que depende de asunciones aún sin verificar).

---

# Ideas futuras

* (Sin cambios en esta sesión — pendiente de completar por el usuario/Claude en sesiones futuras conforme avancen los proyectos.)

---

# Calidad

Checklist general

* [x] Documentación actualizada (esta sesión)
* [x] README actualizado (ya estaban al día, se ha verificado en esta sesión)
* [x] CHANGELOG actualizado (existe y se mantiene)
* [x] MASTER_PLAN actualizado (Fase A del Proyecto 03 completa; Fase B reescrita conforme a la decisión de mantener Gpredict como motor de predicción)
* [x] Código consistente (no se ha modificado código en esta sesión)
* [x] Arquitectura consistente (conflicto Fase B resuelto — ver Notas y `DECISIONS.md`)

---

# Notas

* Decisión de arquitectura del Proyecto 03 (rotor): usar Gpredict + protocolo `rotctld` de Hamlib en vez de reimplementar predicción orbital/protocolo de control — documentado y justificado en `rotor/rotor_design.md`.
* Decisión de arquitectura del Proyecto 03 (antena QFH): usar la calculadora de referencia de la comunidad (John Coppens) en vez de derivar a mano la corrección geométrica del doblez — documentado en `antenna/qfh_design.md`.
* Decisión de pivote del Proyecto 04: de "red IoT genérica" a "red Meshtastic para alta montaña", justificada en `docs/roadmap.md` (Fase 4) por ser un caso de uso real del autor.
