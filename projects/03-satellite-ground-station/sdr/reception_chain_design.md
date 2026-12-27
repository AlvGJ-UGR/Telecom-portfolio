# Cadena de recepción SDR — Proyecto 03 (Fase G)

**Documento de diseño de la cadena de recepción de satélites meteorológicos
en la banda de 137 MHz.** Estado: preparación de software completada; la
validación experimental requiere hardware (dongle SDR + antena) y está
pendiente. Ninguna medida de este documento es experimental: los valores
verificados citan fuente; los no verificados están marcados.

- Fecha de elaboración: 2026-12-26
- Autor: responsable técnico del proyecto (ver `.ai/CLAUDE.md`)
- Alcance: banda 137 MHz (servicios APT histórico y LRPT operativo)

---

## 1. Objetivo

Diseñar y dejar preparada (software + documentación reproducible) la cadena
completa de recepción de imágenes de satélites meteorológicos polares en
LCB/VHF (≈137 MHz):

```
Antena 137 MHz → SDR (RTL-SDR) → GNU Radio (demod + sync + decod)
       → imágenes (APT histórico / LRPT Meteor-M)
```

con tres componentes ya implementados y headless-testables:

| Componente | Archivo | Estado |
|---|---|---|
| Tabla de perfiles de servicio (trazabilidad de datos) | `sdr/frequency_table.py` | implementado, 15 tests |
| Generador de horarios Doppler (motor SGP4 del proyecto) | `sdr/doppler_schedule.py` | implementado, 22 tests |
| Diseño de cadena (este documento) | `sdr/reception_chain_design.md` | este documento |

La recepción real (Fase G/H del MASTER_PLAN) queda pendiente de hardware;
el procedimiento experimental está especificado en la sección 9.

## 2. Estado actual del servicio en 137 MHz (verificado)

**No existen actualmente satélites transmitiendo APT.** NOAA-15, el último
satélite con APT, fue desmantelado el 2025-08-19 (mensaje NOAA OSPO
MSG_20250819_1547, citado en el artículo Wikipedia "Automatic picture
transmission", consulta 2026-12-26). Además, desde NOAA-20 la política de
NOAA trasladó las transmisiones de mayor tasa a la banda C (~7812 MHz), lo
que requiere antena parabólica + feed y no es realista para una estación
educativa pública.

**Consecuencia de diseño:** el único objetivo operativo en VHF es **LRPT a
bordo de Meteor-M 2-3 (NORAD 57166) y Meteor-M 2-4 (NORAD 59051)**, ambos
verificados en órbita mediante TLE reales descargados de CelesTrak el
2026-12-26:

```
METEOR-M2 3:  1 57166U 23091A   26359.77313881 ...  (i=98.58°, mm=14.24)
METEOR-M2 4:  1 59051U 24039A   26357.19117347 ...  (i=98.73°, mm=14.22)
```

La tabla de perfiles (`sdr/frequency_table.py`) conserva además los perfiles
APT históricos (NOAA-15/18/19) marcados `decommissioned`/`inactive`, por
dos razones: (1) documentar el estado real del servicio con fecha y fuente,
(2) permitir reactivar la cadena APT si aparece un transmisor APT nuevo
(hay iniciativas civiles de retransmisión, no verificadas a esta fecha).

## 3. Fundamentos de señal (parámetros verificados)

### 3.1 APT (histórico; NOAA-15/18/19)

Verificado contra el artículo Wikipedia "Automatic picture transmission"
(consulta 2026-12-26):

| Parámetro | Valor | Nota |
|---|---|---|
| Líneas por imagen | 2080 | 909 por canal de imagen + sincronización/telemetría |
| Velocidad de líneas | 2 líneas/s | → ~4160 baudios de señal |
| Modulación | AM de 2 niveles sobre subportadora 2400 Hz, FM sobre RF | 256 niveles de gris |
| Ancho de banda RF | ≈34 kHz | suficiente para 1 dongle RTL-SDR |
| ERP típico POES | ≈37 dBm (5 W) | enlace muy cerrado; antena simple suficiente |
| Modulación máx. subportadora | 87 % (±5 %) | |

### 3.2 LRPT (operativo; Meteor-M 2-3/2-4)

Verificado contra el artículo Wikipedia "Meteor-M" (consulta 2026-12-26):

| Parámetro | Valor | Nota |
|---|---|---|
| Modulación | QPSK, 80 kBaudios símbolos | en la banda de 137 MHz |
| ERP | 3.2–8.0 dBW (2–6.3 W) | mayor que APT |
| Canales de imagen | 3 canales de 10 bits (RGB) | HRPT/VHRR-equivalente |
| Resolución | ≈1 km/píxel | en proximidad de nadir |
| Velocidad de líneas | 6 líneas/s | |
| Débito aplicación | ≈62 kbit/s | ≈160 kbit/s tras RS + convolucional + entrelazado |
| Margen de enlace (Anexo 1) | 4.9 dB a 13° elev., omnidireccional; 8.6 dB a ≥30° | base para el presupuesto de sección 6 |

El flujo LRPT incluye Reed-Solomon (255,239 por bloque de datos de imagen),
convolucional (rate 1/2 o 3/4) e interleaving; la sincronización de trama se
hace mediante sync words normalizados al inicio de cada frame. La estrategia
de decodificación se describe en la sección 7.

## 4. Frecuencias centrales por satélite

**ADVERTENCIA DE TRAZABILIDAD:** las frecuencias centrales por satélite son
conocimiento de comunidad (aficiones/blogs RF); **no figuran en las fuentes
primarias citadas** (Wikipedia APT/Meteor-M documentan el servicio, no las
asignaciones concretas). Todos los perfiles de `sdr/frequency_table.py`
llevan `freq_status="community-unverified"` y **deben verificarse contra
una fuente primaria antes de una campaña de recepción** (p. ej. los
listados de la IARU / SATNOGS / sondeos reales con el propio receptor).

Valores nominales comunitarios (a verificar):

| Satélite | NORAD | Servicio | f nominal (Hz) | Estado verificado del servicio |
|---|---|---|---|---|
| METEOR-M2 3 | 57166 | LRPT | 137 100 000 | TLE operativo 2026-12-26 (CelesTrak) |
| METEOR-M2 4 | 59051 | LRPT | 137 900 000 | TLE operativo 2026-12-26 (CelesTrak) |
| METEOR-M2 | 40069 | LRPT | 137 100 000 | estado del servicio no verificado |
| METEOR-M2 2 | 44387 | LRPT | 137 900 000 | estado del servicio no verificado |
| NOAA-15 | 25338 | APT | 137 620 000 | desmantelado 2025-08-19 (NOAA OSPO) |
| NOAA-18 | 28654 | APT | 137 912 500 | sin transmisión APT (estado global 2026-12-26) |
| NOAA-19 | 33591 | APT | 137 100 000 | sin transmisión APT (estado global 2026-12-26) |

Acceso programático: `sdr/frequency_table.py::list_profiles()` /
`get_profile()`. El generador de Doppler usa `--freq` explícito; la tabla
aporta el valor nominal por perfil.

## 5. Antenas — análisis de alternativas

Criterio: recepción de satélites LEO en sol (~98.6°) desde latitud ≈40°N
con la menor complejidad posible. Pases cortos (5–12 min), elevaciones
típicamente 10°–80°.

| Opción | Ganancia | Polarización | Complejidad | Evaluación |
|---|---|---|---|---|
| Dipolo fijo orientado N-S + cable coax | ~2 dBd | lineal (variable) | mínima | Suficiente para LRPT a ≥30° elev.; el drop en pases rasantes es asumible con ERP 3–8 dBW |
| V-dipolo (turnstile simplificado) | ~3 dB + elipse | cuasi-circular | baja | Buen compromiso; estándar comunitario para 137 MHz |
| Quadrifilar helix (QFH) | ~5 dBic | RHCP | media (fabricación propia → Fase H del MASTER_PLAN) | Inmune a rotación de polarización de Faraday; objetivo de la Fase H |
| Yagi 7 elementos | ~10 dBd | lineal | alta + rotador Az/El (Fase C–E del proyecto) | Máxima ganancia; sobredimensionado para LRPT nominal; útil para comparar (Fase H) |

**Decisión de diseño:** empezar con V-dipolo (Fase G), evolucionar a QFH
impreso (Fase H) y usar el rotador Az/El del proyecto (Fases C–E) solo con
Yagi o para campañas comparativas. La estación **no requiere tracking para
recepción LRPT con antena de ganancia ≥3 dBd y ERP del satélite ≥3 dBW**:
el margen de enlace (sección 3.2) lo cubre; el tracking solo aporta valor
en pases rasantes y para la comparativa de la Fase H.

## 6. Presupuesto de enlace (base, sin medidas)

Con los datos verificados de la sección 3.2 (ERP 3.2–8.0 dBW, margen
4.9 dB a 13° con antena omnidireccional), una antena V-dipolo (~3 dBd
respecto a isotrópico) deja el enlace cerrado con margen positivo incluso en
pases de 10° de elevación, sin tracking. Esto es consistente con la práctica
comunitaria (recepciones LRPT con dipolo simple son documentadas), pero
**no sustituye la validación experimental** (sección 9): el margen real
depende de pérdidas de coaxial, ruido del receptor y ubicación de la
estación.

## 7. Cadena de recepción GNU Radio — diseño del flowgraph

Diseño previsto para LRPT Meteor-M (a implementar en Fase G con hardware):

```
┌─────────────┐  ┌──────────────┐  ┌─────────────┐  ┌──────────────┐  ┌────────────┐
│ OsmoSDR     │→ │ RTL-SDR      │→ │ QPSK demod  │→ │ Sync/deframe  │→ │ RS decode   │
│ Source        │  │ Source VFO   │  (+AGC/filtro) │  (sync words)   │  (255,239)   │
│ 2.4 MS/s     │  │ 137 MHz ±    │  polyphase     │  frame sync      │  deinterleave │
└─────────────┘  └──────────────┘  └─────────────┘  └──────────────┘  └────────────┘
                                                                          ↓
                          ┌──────────────┐  ┌─────────────┐  ┌────────────────┐
                          │ PNG/JPEG out │← │ RGB565 →    │← │ imagen 3×10bit │
                          │ + metadata    │  │ 8-bit       │  │ lines/frames  │
                          └──────────────┘  └─────────────┘  └────────────────┘
```

Bloques y justificación:

1. **OsmoSDR/RTL-SDR source**: sample rate inicial 2.4 MS/s (BW útil ≈192 kHz
   para LRPT 80 kBaud con margen de Doppler ±3 kHz; el RTL-SDR v3/v4 con
   R820T2 lo soporta sin problema). AGC desactivado o limitado: el enlace
   LEO varía en nivel durante el pase y un AGC agresivo enmascara el
   perfil de elevación.
2. **QPSK demod**: differential QPSK (LRPT no porta referencia de fase
   absoluta fiable tras el canal; el demod diferencial evita ambigüedad de
   rotación de fase 0/180°).
3. **Sincronización de trama**: detección de sync words normalizados; esta
   es la parte crítica y la que decide la tasa de frames recuperados.
   Estrategia: correlador deslizante + máquina de estados de framing.
4. **Decodificación canal**: Reed-Solomon (255,239) + des-entrelazado +
   Viterbi (convolucional) donde aplique.
5. **Salida**: composición de 3 canales 10-bit → RGB, escritura PNG con
   metadata del pase (AOS/LOS, elevación máx.) directamente desde el
   schedule generado por `sdr/doppler_schedule.py`.

Para APT (si se reactiva algún transmisor): cadena mucho más simple
(demod FM discriminador → AM subportadora 2400 Hz → decod de 2 líneas/s →
imagen 2080 px), ya ampliamente estandarizada; no requiere bloque
especializado.

**Herramientas de referencia del ecosistema** (a evaluar en Fase G con
hardware, no citadas como medida propia): `meteor_decoder.py` (decoder
Python de referencia LRPT), SDR++/GQRX para reconocimiento manual de
frecuencia, y el proyecto abierto sat-predict/satnog-schedules para
planificación. La verificación empírica de frecuencia (sección 4) se hará
con SDR++ + waterfalls reales antes de fijar la tabla.

## 8. Estrategia Doppler

El generador `sdr/doppler_schedule.py` produce, por pase y con N muestras
(lineales en el tiempo), la columna `shift_hz` y la frecuencia instantánea
`freq_hz = f_nominal + shift`. Verificación funcional (dogfooding
2026-12-26, TLE CelesTrak, observador Madrid, 48 h):

- 16 pases predichos para Meteor-M2 3/4;
- rango de shift observado: **−2996 a +2995 Hz** en 137.1 MHz — orden de
  magnitud consistente con LEO a 137 MHz (v_radial máx ≈ 6.5 km/s →
  Δf = f·v/c ≈ 137e6 · 6.5/3e5 ≈ 3 kHz). *Esto es una comprobación de
  coherencia física, no una medida.*

Opciones de explotación (decisión pendiente de Fase G con hardware):

| Opción | Ventaja | Inconveniente |
|---|---|---|
| A. Sintonización fija + demod ancho | simplicidad; el BW de 192 kHz cubre ±3 kHz con margen | el demod QPSK debe tolerar residual de freq. offset |
| B. Pre-compensación por schedule (VFO sigue la curva) | offset ≈0 durante todo el pase; menor SNR requerido | requiere reloj sincronizado con UTC (NTP) y apply en tiempo real |
| C. Grabación I/Q en bruto + post-proceso | sin tiempo real; auditoría completa del canal | volumen (2.4 MS/s × 12 bit × ~10 min ≈ GB/pase) |

**Decisión provisional: A + C** (fija en recepción, grabación en bruto para
post-proceso y comparación). B queda como mejora documentada cuando el
reloj de la estación esté sincronizado (Fase G con NTP/chrony).

## 9. Procedimiento experimental (PREPARADO — PENDIENTE DE HARDWARE)

No se ha realizado ninguna recepción: no hay dongle SDR ni antena en la
fecha de este documento. Procedimiento previsto, reproducible cuando el
hardware llegue:

1. **Verificación de frecuencia** (sección 4): SDR++ + waterfalls, 48 h de
   escaneo continuo en 137.05–137.95 MHz, correlación de pases previstos
   (schedule CSV) con señales reales detectadas. Criterio de aceptación:
   ≥3 pases coincidentes en AOS/LOS con el schedule ±30 s.
2. **Captura de pases**: `rtl_sdr` (librtl-sdr) o GNU Radio osmosdr con
   programación automática (cron desde el CSV), grabación I/Q cruda (opción C).
3. **Decodificación**: flowgraph sección 7; métricas: frames buenos/malos,
   BER estimado tras RS, imágenes HRPT recuperadas.
4. **Comparativa de antenas** (Fase H del MASTER_PLAN): V-dipolo vs QFH
   vs Yagi+rotador, misma señal, misma sesión; métricas: SNR, frames
   buenos, elevación mínima de decode.

Incertidumbres a registrar en el momento de la medida: temperatura del
cristal del dongle (PPM offset), pérdidas de coaxial a 137 MHz, ruido de
origen urbano.

## 10. Fuentes

- Wikipedia (en): "Automatic picture transmission" — parámetros APT,
  estado global del servicio (cita NOAA OSPO MSG_20250819_1547).
- Wikipedia (en): "Meteor-M" — parámetros LRPT, link budget Anexo 1.
- CelesTrak GP API — TLE de METEOR-M2 3 (57166) y METEOR-M2 4 (59051),
  consulta 2026-12-26.
- Conocimiento comunitario (NO verificado primariamente): frecuencias
  centrales por satélite (sección 4, marcado en `frequency_table.py`).

## 11. Trabajo futuro

* Implementar el flowgraph GNU Radio real (requiere hardware).
* Fijar frecuencias con fuente primaria (sección 4).
* Sincronización NTP de la estación para pre-compensación Doppler (opción B).
* Comparativa de antenas (Fase H del MASTER_PLAN).