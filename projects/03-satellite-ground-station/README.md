# 03 — Estación terrena de satélites meteorológicos

**Estado:** 🟡 En progreso — subsistema de rotor Az/El diseñado y probado en software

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
- [ ] Ejecutar la calculadora de John Coppens con el conductor real elegido y el radio de doblez de la pieza impresa, obtener H1/Dc1/H2/Dc2 finales
- [ ] Imprimir el soporte con los valores finales e imprimir/doblar los 4 conductores helicoidales
- [ ] Configurar RTL-SDR + software de recepción (SDR++/gqrx)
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
