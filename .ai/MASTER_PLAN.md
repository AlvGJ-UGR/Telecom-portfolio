# MASTER PLAN

## Objetivo general

Construir uno de los mejores portfolios personales de Ingeniería de Telecomunicaciones enfocado en RF, SDR, antenas, sistemas embebidos y comunicaciones por satélite.

Cada proyecto debe ser suficiente para demostrar competencias reales ante empresas del sector.

---

# Prioridad de proyectos

| Prioridad | Proyecto                      | Estado        |
| --------- | ----------------------------- | ------------- |
| ⭐⭐⭐⭐⭐     | 03 - Satellite Ground Station | En desarrollo |
| ⭐⭐⭐⭐      | 02 - Antenna Design + NanoVNA | Planificado   |
| ⭐⭐⭐       | 01 - SDR Fundamentals         | En desarrollo |
| ⭐⭐        | 04 - LoRa Mesh                | Planificado   |

---

# Reglas generales

Antes de comenzar cualquier tarea:

* comprobar dependencias
* revisar documentación existente
* evitar duplicación
* mantener consistencia

---

# Proyecto 03 (PRIORIDAD ABSOLUTA)

## Fase A

* [x] Arquitectura general — ver `projects/03-satellite-ground-station/README.md` (diagrama de bloques del sistema completo) y `rotor/rotor_design.md` (arquitectura del subsistema de rotor)
* [x] Diagrama de bloques — `README.md` (mermaid, sistema completo) y `rotor/rotor_design.md` (mermaid, cadena Gpredict → rotctld_bridge → firmware → motores)
* [x] Selección de hardware — motores 28BYJ-48 + ULN2003 justificados por cálculo en `rotor/rotor_design.md`; RTL-SDR ya seleccionado en Proyecto 01
* [x] BOM — tabla "Material / BOM" en `README.md`
* [x] Presupuesto — incluido en la misma tabla de BOM

> Nota (sesión 2026-07-02): Fase A estaba de hecho completa antes de esta sesión; el checklist no reflejaba el trabajo ya hecho. Se marca ahora para que `MASTER_PLAN.md` sea una fuente de verdad fiable.

---

## Fase B

Integración y validación de seguimiento orbital (Gpredict)

> Decisión de arquitectura (confirmada por el usuario, 2026-07-02): Gpredict es el motor de predicción orbital. No se reimplementa TLE, Azimuth, Elevation ni Doppler propios salvo que surja una razón técnica de peso — ver `DECISIONS.md`. Esta fase es de **integración y validación**, no de desarrollo de un sistema de predicción propio.

* [x] Automatizar la actualización de TLE en Gpredict (fuente y frecuencia de actualización, sin reimplementar el parseo/propagación TLE) — metodología documentada en `projects/03-satellite-ground-station/docs/tle_update.md` (fuentes CelesTrak por catálogo NORAD, frecuencia semanal recomendada + refresco manual antes de pases de referencia). Pendiente solo la configuración de un solo uso en la instalación real de Gpredict del usuario — no bloquea el resto de la fase.
* [ ] Validar `rotctld_bridge.py` contra Gpredict real (no solo el modo `--demo`): confirmar formato exacto de `get_pos`/`set_pos` en la versión de Hamlib usada (ver nota en `docs/rotctld_protocol_notes.md`)
* [ ] Verificar seguimiento Azimuth/Elevation real durante un pase: error angular entre posición comandada por Gpredict y posición reportada por el firmware
* [ ] Verificar compensación Doppler: confirmar que Gpredict la calcula y, si se usa control de frecuencia por `rigctld`, validar que el SDR/receptor la aplica correctamente (no reimplementar el cálculo, solo verificar la integración)

---

## Fase C

Control mecánico

* [x] diseño del rotor
* [ ] selección de reductoras
* [x] selección de motores
* [x] drivers
* [x] finales de carrera — azimut y elevación resueltos por completo (soporte+taco en ambos ejes; elevación vía pieza independiente calibrada en campo) — ver `rotor/rotor_design.md`
* [x] homing — implementado en firmware v2 para ambos ejes, revisado a mano y con la lógica del puente probada con mocks; pendiente de compilación real y prueba con hardware
* [x] cinemática — módulo `kinematics.py` con cálculo de pasos, duración, camino más corto en AZ, validación (25 tests)

---

## Fase D

Diseño CAD

* [x] soporte principal — `rotor/rotor_mount.scad` (base azimut + horquilla elevación), validado geométricamente
* [ ] eje azimut — cubierto por `rotor_mount.scad` (turntable + base), sin pieza adicional pendiente
* [x] eje elevación — `rotor/elevation_antenna_mount.scad` (acoplador eje-mástil), validado geométricamente
* [ ] alojamiento electrónica
* [ ] protección lluvia
* [ ] paso de cables

---

## Fase E

Firmware

* [ ] ESP32
* [ ] control motores
* [ ] comunicación serie
* [ ] WiFi
* [ ] OTA
* [ ] watchdog

---

## Fase F

Software PC

* [x] GUI — aplicación Tkinter + matplotlib (`gui/gui.py`), 61 tests OK, incluye: gestión TLE, predicción de pases, seguimiento Az/El, corrección Doppler, control rotor (demo/real)
* [x] GUI web local — arquitectura desacoplada (Opción A): backend Flask (REST + SSE) en 127.0.0.1, frontend estático sin build, controlador único (`gui/controller.py`) como único consumidor de los módulos de dominio; tema oscuro "mission control", 104 tests OK (2026-12-24)
* [x] redesign visual GUI web — dirección de arte "ORBITAL CONSOLE": starfield CSS + rejilla/viñeta, acento ámbar de instrumentos + teal de telemetría, tipografía mono-forward, paneles angulosos con brackets HUD, scanlines, LEDs de estado, `prefers-reduced-motion`, breakpoint 640px; capturas headless verificadas desktop y móvil (2026-12-25)
* [x] logs — sistema de logging estructurado con rotación (`gui/settings.py::install_file_logging`): archivo XDG-state, deduplicación de handlers, integración con el controlador vía `log_sink` (2026-12-25)
* [x] configuración — persistencia de ajustes con esquema tipado y validación (`gui/settings.py`): `Settings`/`resolve`, precedence CLI > archivo > defaults, guardado atómico, rutas XDG-config, validación estricta de parámetros (lat/lon/frecuencia/elevación), 31 tests OK (2026-12-25)
* [x] seguimiento automático — cliente `rotctld` standalone (`rotor/satellite_tracker.py`), con predicción de próximo pase, validado end-to-end contra el bridge en modo demo y con datos reales de NOAA 19
* [x] visualización satélite — `rotor/satellite_map.py` (ground track matplotlib/folium, cobertura, deteccion pases, 23 tests OK; tests en `rotor/tests/test_satellite_map.py`)

---

## Fase G

SDR

* [x] preparación de software (2026-12-26) — nuevo paquete `sdr/`: tabla de perfiles de servicio (`sdr/frequency_table.py`: 7 perfiles, frecuencias marcadas `community-unverified`), generador de horarios Doppler (`sdr/doppler_schedule.py`: reutiliza el motor SGP4 de `gui/skyfield_tracker.py`, salida CSV/JSON, CLI con códigos de salida; dogfood con TLEs reales CelesTrak de Meteor-M2 3/4 → 16-17 pases en 48 h, shifts ±3 kHz coherentes con LEO a 137 MHz) + documento de diseño de la cadena de recepción (`sdr/reception_chain_design.md`: parámetros APT/LRPT verificados con fuente, comparativa de antenas, diseño de flowgraph GNU Radio, estrategia Doppler A+C, procedimiento experimental pendiente de hardware); 37 tests headless nuevos (total 173 OK)
* [ ] GNU Radio — flowgraph diseñado (documento `sdr/reception_chain_design.md` §7); implementación real pendiente de hardware
* [ ] NOAA — estado del servicio verificado 2026-12-26: ya no hay ningún satélite con APT activo (NOAA-15 desmantelado 2025-08-19, NOAA OSPO); cadena APT conservada como diseño histórico de contingencia
* [ ] Meteor — Meteor-M2 3 (57166) y Meteor-M2 4 (59051) confirmados operativos (TLE CelesTrak 2026-12-26); único objetivo VHF operativo actual; recepción real pendiente de hardware
* [ ] SDR++ — previsto para verificación empírica de frecuencias por satélite (documento §9.1); pendiente de hardware
* [ ] sincronización — pendiente de hardware (NTP/chrony para pre-compensación Doppler, opción B del documento §8)

---

## Fase H

Recepción

* [ ] QFH
* [ ] Helicoidal
* [ ] pruebas
* [ ] comparativa

---

## Fase I

Procesamiento

* [ ] decodificación NOAA
* [ ] decodificación Meteor
* [ ] corrección Doppler
* [ ] generación imágenes

---

## Fase J

Validación

* [ ] precisión seguimiento
* [ ] error angular
* [ ] rendimiento
* [ ] estabilidad
* [ ] consumo

---

## Fase K

Documentación

* [ ] fotografías
* [ ] diagramas
* [ ] resultados
* [ ] conclusiones
* [ ] futuras mejoras

---

# Proyecto 02

## Investigación

* [x] teoría — proporciones clásicas de Yagi-Uda como punto de partida, ver `antenna/yagi_design.md`
* [x] NEC2 — motor validado (PyNEC/nec2++) contra un dipolo de referencia antes de confiar en resultados de geometrías más complejas
* [x] simulaciones — Yagi 868MHz simulada, con barrido paramétrico de separación entre elementos (5 puntos, datos completos en `sim/spacing_sweep_results.json`)

## Diseño

* [x] Yagi — 3 elementos, 868MHz, diseño final justificado con trade-offs documentados (`antenna/yagi_design.md`); montaje al mástil resuelto como pieza separada validada (`antenna/yagi_mast_mount.scad`)
* [x] Biquad — radiador de doble lazo, 2.4GHz, simulado y con soporte 3D validado (`antenna/biquad_design.md`); reflector modelado como malla NEC2 con nodos compartidos y simulado (F/B más modesto de lo esperado, documentado con honestidad, pendiente de contrastar con medición real); reflector físico (marco+lámina) diseñado y validado geométricamente (`antenna/biquad_reflector_frame.scad`)
* [x] Helicoidal — axial, 2.4GHz, 10 vueltas, simulada en NEC2 (geometría reconstruida a mano tras un bug real de PyNEC) y con soporte de varillas guía validado geométricamente (`antenna/helix_design.md`); reactancia simulada no coincide con la regla simplificada de Kraus, documentado con honestidad como pregunta abierta

**Con esto, las 3 antenas previstas del Proyecto 02 tienen diseño+simulación+soporte 3D completos. Ninguna fabricada ni medida — ver `PROJECT_STATE.md`.**

## Fabricación

* [ ] impresión 3D — modelo del soporte de la Yagi diseñado y validado geométricamente en software (pieza única manifold, ver `antenna/yagi_support.scad`), listo para imprimir; la impresión física en sí requiere la impresora 3D (hardware), sigue pendiente. Montaje al mástil queda además como pieza aparte por diseñar.
* [ ] montaje

## Medición

* [ ] NanoVNA
* [ ] S11
* [ ] VSWR
* [ ] ancho de banda

## Comparativa

* [ ] simulación vs medida

---

# Proyecto 01

* [x] analizador espectral — `spectrum_analyzer.py` (Welch, demo IQ sintético, 11 tests OK)
* [x] waterfall — `waterfall.py` (tiempo-frecuencia con PSD de Welch, colormap configurable, 13 tests OK)
* [x] ADS-B — `adsb_logger.py` (CSV con Haversine + bearing, demo sintético, 9 tests OK)
* [x] mapas — `adsb_map.py` (matplotlib + folium, aviones coloreados por altitud, 14 tests OK)
* [x] estadísticas — `adsb_stats.py` (distribuciones alt/rango/cuadrante, top aeronaves, HTML/PNG, 15 tests OK)
* [x] documentación — memoria técnica con fundamentos teóricos (SDR, ADS-B, Welch, Haversine), arquitectura, análisis de resultados y trabajo futuro

---

# Proyecto 04

* [ ] arquitectura
* [ ] Meshtastic
* [ ] gateway
* [ ] GPS
* [ ] MQTT
* [ ] pruebas en montaña
* [ ] consumo
* [ ] cobertura

---

# Calidad

Antes de marcar una tarea como terminada comprobar:

* código limpio
* documentación
* arquitectura
* reproducibilidad
* validación
* estilo consistente

---

# Definición de terminado (Definition of Done)

Una tarea solo podrá marcarse como completada cuando:

* esté implementada
* esté documentada
* compile correctamente (si aplica)
* no introduzca regresiones conocidas
* siga las convenciones del proyecto
* tenga una justificación técnica suficiente

---

# Mantenimiento continuo

Después de cada sesión de trabajo:

* actualizar CHANGELOG.md
* actualizar PROJECT_STATE.md
* actualizar este documento
* revisar la siguiente prioridad
* proponer mejoras si aportan valor al portfolio

---

# Objetivo final

Construir un portfolio que pueda competir con proyectos realizados durante un Trabajo Fin de Grado o en un entorno profesional, demostrando dominio de RF, SDR, antenas, comunicaciones por satélite, sistemas embebidos, diseño mecánico y metodología de ingeniería.

