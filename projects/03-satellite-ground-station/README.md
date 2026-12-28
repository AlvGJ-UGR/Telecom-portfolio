# 03 — Estación terrena de satélites meteorológicos

**Estado:** 🟡 En progreso — software PC completo (GUI web local, logging, configuración, 173 tests en CI); rotor Az/El diseñado y probado en software; recepción real pendiente de hardware

## Objetivo

Recibir y decodificar imágenes en vivo de satélites meteorológicos (NOAA APT / Meteor-M2 LRPT, banda 137 MHz) usando una antena QFH diseñada e impresa en 3D, con **seguimiento motorizado de dos ejes** para mantener la antena apuntada durante todo el pase.

## Por qué importa

Combina diseño mecánico de antenas, RF, doppler tracking, cinemática de motores y procesamiento de señal/imagen en un único sistema automatizado — demuestra integración de sistemas completa, no solo un componente aislado.

## Arquitectura del sistema

```mermaid
flowchart LR
    A[Gpredict<br/>predicción TLE] -->|rotctld TCP| B[rotctld_bridge.py]
    B -->|serie| C[Firmware rotor<br/>Az/El]
    C --> D[Antena QFH<br/>motorizada]
    D --> E[RTL-SDR]
    E --> F[noaa-apt/SatDump<br/>decodificación]
    F --> G[Imagen de satélite]
```

## Subsistemas

### 1. Antena QFH (recepción)

Antena Quadrifilar Helicoidal para 137MHz — polarización circular, patrón hemisférico sin nulos, la topología de referencia de la comunidad para recepción de satélites meteorológicos en órbita baja.

- 📐 [`antenna/qfh_design.md`](antenna/qfh_design.md) — frecuencia de diseño, justificación de topología, metodología de cálculo (calculadora de referencia de la comunidad + parámetros exactos a introducir), alimentación y balun
- 🖨️ [`antenna/qfh_support.scad`](antenna/qfh_support.scad) — soporte paramétrico de impresión 3D (valores de ejemplo, a sustituir por la salida real de la calculadora antes de imprimir)

<img src="antenna/qfh_support_preview.png" width="500" alt="Render del soporte QFH (valores de ejemplo)">


### 2. Rotor de seguimiento automático Az/El

Motoriza el apuntamiento en dos ejes para seguir el paso del satélite en tiempo real en vez de apuntar fijo. Se apoya en el ecosistema estándar de radioafición (**Gpredict + protocolo `rotctld` de Hamlib**) en vez de reinventar la predicción orbital o el protocolo de control.

- 📐 [`rotor/rotor_design.md`](rotor/rotor_design.md) — arquitectura, elección de motor, cálculo de resolución angular (0.088°/paso, paso completo), limitaciones de par, homing/finales de carrera, y el cliente de seguimiento standalone
- 🖨️ [`rotor/rotor_mount.scad`](rotor/rotor_mount.scad) — modelo paramétrico del rotor de dos ejes (OpenSCAD), con soporte de finales de carrera, validado geométricamente pieza a pieza
- 🖨️ [`rotor/elevation_antenna_mount.scad`](rotor/elevation_antenna_mount.scad) — acoplador eje-mástil: monta la antena QFH sobre el eje de elevación y cierra el homing de ese eje (taco), validado geométricamente
- 💻 [`rotor/firmware/rotor_firmware.ino`](rotor/firmware/rotor_firmware.ino) — firmware Arduino/ESP32 (v2, con homing real), pendiente de compilación real (no ha sido posible en este entorno)
- 🌉 [`rotor/rotctld_bridge.py`](rotor/rotctld_bridge.py) — servidor que implementa el protocolo `rotctld` real, con homing automático al arrancar
- 🛰️ [`rotor/satellite_tracker.py`](rotor/satellite_tracker.py) — cliente `rotctld` standalone que calcula Az/El real (Skyfield) para un satélite concreto y lo sigue sin necesitar la GUI de Gpredict; probado de extremo a extremo contra `rotctld_bridge.py --demo` y con un TLE real de NOAA 19
- 🛰️ [`docs/tle_update.md`](docs/tle_update.md) — automatización de la actualización de TLE en Gpredict (fuentes CelesTrak, frecuencia recomendada), parte de la Fase B de integración/validación

<img src="rotor/rotor_preview.png" width="500" alt="Render del rotor de dos ejes">

El puente `rotctld_bridge.py` incluye un **modo `--demo`** verificado end-to-end con el mismo protocolo de red que usa Gpredict (probado con `nc` contra la especificación real de `rotctld`, no solo simulado internamente) — evidencia de que la integración funciona antes de tener el hardware conectado.

### 3. Software PC — GUI web local + preparación de recepción SDR

Operación completa de la estación desde un navegador en `127.0.0.1`, con arquitectura desacoplada (la UI no conoce el dominio):

- 🖥️ [`gui/web/`](gui/web/) — GUI web local tipo *mission control* (tema oscuro "ORBITAL CONSOLE"): backend Flask (REST + SSE) en `127.0.0.1:8037`, frontend estático sin build; KPIs de enlace, tabla de pases predichos, gráficos Az/El en canvas, skyplot polar y consola de logs en vivo. Entry points: `python3 gui/gui.py` y `python3 -m gui.web`
- 🎛️ [`gui/controller.py`](gui/controller.py) — único consumidor de los módulos de dominio (TLE, rotctld, Skyfield) con lock RLock, hilo de seguimiento daemon y reconexión no bloqueante del rotor
- ⚙️ [`gui/settings.py`](gui/settings.py) — configuración persistida con esquema tipado y validación que recoge todos los errores (precedencia CLI > archivo > defaults, guardado atómico, rutas XDG) + logging rotatorio a fichero
- 🛰️ [`gui/skyfield_tracker.py`](gui/skyfield_tracker.py) — motor orbital propio (SGP4 vía Skyfield): Az/El, predicción de pases y corrección Doppler
- 📡 [`sdr/frequency_table.py`](sdr/frequency_table.py) — tabla de perfiles de servicio 137 MHz con trazabilidad: estado verificado del servicio con fuente (APT ya no tiene satélites activos desde el desmantelamiento de NOAA-15 en 2025-08; LRPT Meteor-M2 3/4 es el único objetivo VHF operativo) y frecuencias comunitarias marcadas `community-unverified` hasta verificación primaria
- 🗓️ [`sdr/doppler_schedule.py`](sdr/doppler_schedule.py) — generador de horarios Doppler (CSV/JSON) que reutiliza el motor SGP4 del proyecto; dogfoodeado con TLEs reales de CelesTrak: 16-17 pases/48 h con shifts de ±3 kHz coherentes con LEO en 137 MHz
- 📄 [`sdr/reception_chain_design.md`](sdr/reception_chain_design.md) — diseño de la cadena de recepción LRPT/APT: parámetros de señal verificados contra fuente, comparativa de antenas, flowgraph GNU Radio, estrategia Doppler y procedimiento experimental (pendiente de hardware)

Suite headless completa: **173 tests** (`python3 -m pytest gui/test_*.py sdr/test_*.py -q`), ejercitada en CI.

## Material / BOM

| Elemento | Coste aprox. |
|---|---|
| RTL-SDR Blog v3 | pendiente de adquirir (compartido con el Proyecto 01) |
| LNA opcional para 137 MHz | ~10-15€ |
| Elementos de la antena QFH (varilla/cable de cobre) | ~5€ |
| Soporte de antena impreso en 3D | 0€ |
| Motores 28BYJ-48 + driver ULN2003 x2 (rotor) | ~6-8€ |
| Arduino/ESP32 para el rotor | ya disponible |
| Raspberry Pi para automatización (opcional) | ya disponible/reutilizable |

## Resultados

*(Pendiente con hardware real)*

### Checklist pendiente

- [x] Diseñar la antena QFH/turnstile para 137 MHz (metodología, parámetros de calculadora y soporte 3D paramétrico listos)
- [x] Software PC de operación (GUI web local mission-control, logging rotatorio, configuración tipada, 173 tests headless en CI) — ver sección "Software PC" arriba
- [x] Preparar la recepción SDR en software (Fase G): tabla de frecuencias con trazabilidad, generador de horarios Doppler dogfoodeado con TLEs reales de CelesTrak, diseño de la cadena de recepción documentado — ver `sdr/`
- [ ] Ejecutar la calculadora de John Coppens con el conductor real elegido y el radio de doblez de la pieza impresa, obtener H1/Dc1/H2/Dc2 finales
- [ ] Imprimir el soporte con los valores finales e imprimir/doblar los 4 conductores helicoidales
- [ ] Configurar RTL-SDR + software de recepción (SDR++/gqrx)
- [ ] Verificar empíricamente las frecuencias centrales por satélite (marcadas `community-unverified` en `sdr/frequency_table.py`; procedimiento en `sdr/reception_chain_design.md` §9)
- [ ] Decodificar señal APT/LRPT con `noaa-apt` o `SatDump`
- [x] Definir la metodología de actualización automática de TLE en Gpredict (fuentes CelesTrak, frecuencia) — ver `docs/tle_update.md`; configuración real en la instalación del usuario pendiente
- [x] Diseñar finales de carrera y homing del rotor — azimut y elevación completos (mecánica+firmware); elevación se calibra en campo (acoplador de eje independiente, ver `rotor/rotor_design.md`)
- [x] Construir un cliente de seguimiento standalone (sin depender de la GUI de Gpredict) — `rotor/satellite_tracker.py`, validado con TLE de referencia y con datos reales de NOAA 19
- [ ] Montar el rotor físico e integrar con `rotor_firmware.ino` (pendiente también de compilar el firmware con el IDE/`arduino-cli` real)
- [ ] Probar `rotctld_bridge.py` con Gpredict real (verificar formato exacto de respuesta `get_pos`, ver nota en `docs/rotctld_protocol_notes.md`)
- [ ] Comparar calidad de imagen con antena fija vs. antena con seguimiento activo — esta comparación es el resultado más interesante del proyecto
- [ ] Documentar SNR y calidad de imagen por pase (elevación máxima, duración, seguimiento fijo vs. motorizado)

## Habilidades demostradas

- Enlaces de comunicación satelital y corrección de efecto doppler
- Automatización de sistemas de recepción
- Procesamiento de señal a imagen
- Diseño mecánico (cinemática de dos ejes, selección de motor por cálculo, no por intuición)
- Integración con protocolos y ecosistemas de software estándar (Hamlib/rotctld) en vez de reinventar soluciones ya resueltas
- Firmware embebido de control de motores + puente de protocolo de red

## Media

*(Añadir aquí imágenes de satélite decodificadas, fotos de la antena QFH y el rotor, comparación de pases con/sin seguimiento)*
