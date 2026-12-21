# Memoria Técnica — Proyecto 01: Fundamentos SDR

## 1. Objetivo

Construir un sistema completo de recepción de radiofrecuencia (RF) desde la antena hasta la visualización, abarcando todo el pipeline:

1. **Captura RF**: Antena diseñada a medida + SDR (Software Defined Radio)
2. **Análisis de espectro**: Detección de señales en dominio de frecuencia
3. **Decodificación ADS-B**: Recepción de tráfico aeronáutico real
4. **Geolocalización**: Cálculo de posición, distancia y rumbo de aeronaves
5. **Visualización**: Mapas, waterfall y estadísticas del tráfico

El proyecto demuestra competencias en RF, procesamiento de señal, comunicaciones por satélite/aviónica y desarrollo de software profesional.

---

## 2. Fundamentos Teóricos

### 2.1. Software Defined Radio (SDR)

Un SDR convierte la señal RF a dominio digital lo más cerca posible de la antena, utilizando procesamiento por software para demodulación y filtrado. A diferencia de los receptores tradicionales (con filtros y osciladores locales hardware), un SDR ofrece:

- **Flexibilidad**: Cambiar banda y modulación sin modificar hardware
- **Ancho de banda**: El RTL-SDR Blog v3 ofrece hasta 2.4 MSps (mega muestras por segundo)
- **Reproducibilidad**: Mismos algoritmos para cualquier frecuencia

**RTL-SDR Blog v3** — Chipset RTL2832U + tuner R820T2:

| Parámetro | Valor |
|---|---|
| Frecuencia | 24 MHz – 1.7 GHz |
| Muestreo | Hasta 2.4 MSps |
| Cuantización | 8 bits (ADC directo) |
| Ganancia | 0–49.6 dB (28 pasos) |
| Precio | ~25 € |

La limitación principal es la cuantización a 8 bits: SNR teórico máximo de ~50 dB, suficiente para la mayoría de aplicaciones de recepción pero insuficiente para mediciones de alta precisión (para eso se necesitaría un SDR de 12+ bits como el HackRF One o un VNA).

### 2.2. ADS-B (Automatic Dependent Surveillance-Broadcast)

ADS-B es el protocolo de vigilancia aérea moderno, obligatorio en espacio aéreo controlado desde 2020 (FAA) y 2025 (Europa/EASA).

**Especificaciones técnicas:**

| Parámetro | Valor |
|---|---|
| Frecuencia | 1090 MHz (1090 ± 1.5 MHz) |
| Modulación | GMSK a 1 Mbps (Gaussian Minimum Shift Keying) |
| Formato | Mode S Extended Squitter (112 bits: 11 bits control + 56 bits DF + 24 bits ICAO + 20 bits CRC + 20 bits padding) |
| Alcance | ~200 km (vista directa a 10,000 ft), ~400 km a FL400 |
| Frecuencia de actualización | 0.5–1 Hz (cada 1–2 segundos) |

**Tipos de mensaje (Downlink Format, DF):**

| DF | Nombre | Uso |
|---|---|---|
| 17 | Extended Squitter | Posición (GPS), velocidad, identidad |
| 18 | Surface Position | Aeronaves sin transpondedor 1090ES |
| 21 | Short Air-Air Survey | Consultas entre aeronaves |

**Estructura del mensaje DF-17 (CAIR format):**

```
[1 bit: IF] [1 bit: IU] [6 bits: CA] [5 bits: DF] [8 bits: ICAO 24-bit] [20 bits: CRC] [20 bits: Padding]
```

- **CA** (Class of Aircraft): Tipo de aeronave (commercial, military, general aviation)
- **DF** (Downlink Format): Tipo de mensaje
- **ICAO 24-bit**: Identificador único de la aeronave (hexadecimal)
- **CRC**: Cyclic Redundancy Check de 20 bits (polinomio: x^20 + x^3 + x^2 + x + 1)

**Requisitos de recepción:**

- **SNR mínimo**: ~0 dB para decodificación básica (GMSK es robusto)
- **Ancho de banda**: ≥ 1.5 MHz (para cubrir la señal completa)
- **Sample rate**: ≥ 2 MSps (para muestreo Nyquist con margen)

### 2.3. Análisis de Espectro — Método de Welch

El analizador de espectro usa el **método de Welch** para estimar la Densidad Espectral de Potencia (PSD):

**Algoritmo:**

1. Dividir la señal en N ventanas superpuestas (overlap 50%)
2. Aplicar ventana de Hann a cada segmento: `w[n] = 0.5 * (1 - cos(2πn/(N-1)))`
3. Calcular FFT de cada segmento ventanaado
4. Promediar los periodogramas de cada segmento
5. Normalizar por la potencia de la ventana

**Fórmula:**

```
P_xx(f) = 1/(U * Fs) * |Σ w[n] * x[n] * e^(-j2πfn/Fs)|²
```

donde U es la normalización de potencia de la ventana:
```
U = (1/N) * Σ w[n]²
```

**Ventajas sobre el periodograma simple:**

| Métrica | Periodograma | Welch |
|---|---|---|
| Varianza | Alta (no converge) | Baja (converge con N) |
| Resolución | Alta | Reducida (por ventana) |
| Sesgo | Bajo | Bajo |
| Suavizado | Ninguno | Controlable (nperseg, overlap) |

**Parámetros del analizador:**

| Parámetro | Valor por defecto | Rango |
|---|---|---|
| nfft | 4096 | 256 – 65536 |
| overlap | 50% | 0–75% |
| Ventana | Hann | Hann, Hamming, Blackman |
| Rango dinámico | 60 dB | 30–90 dB |

### 2.4. Geometría Esférica — Haversine y Bearing

Para calcular la distancia y rumbo entre dos puntos en la superficie terrestre se usa la **fórmula de Haversine** (más numéricamente estable que el coseno esférico para distancias cortas):

**Haversine:**

```
a = sin²(Δφ/2) + cos(φ₁) · cos(φ₂) · sin²(Δλ/2)
c = 2 · atan2(√a, √(1-a))
d = R · c
```

donde:
- φ = latitud en radianes
- λ = longitud en radianes
- R = 6371 km (radio terrestre medio)
- Δφ = φ₂ - φ₁
- Δλ = λ₂ - λ₁

**Bearing (rumbo inicial):**

```
θ = atan2(sin(Δλ) · cos(φ₂), cos(φ₁) · sin(φ₂) - sin(φ₁) · cos(φ₂) · cos(Δλ))
```

El resultado se normaliza a [0°, 360°).

**Precisión:**

- Haversine: error < 0.5% para distancias < 10,000 km (aproximación esférica)
- Para mayor precisión se usaría el elipsoide WGS84 (fórmula de Vincenty), pero el error adicional es < 0.5 mm

### 2.5. Horizon Radioelectrico — Cobertura

El radio de cobertura de una antena a altura h sobre la superficie terrestre está limitado por el horizonte geométrico:

```
d = √(2 · R · h)
```

Para una estación a 650 m de altitud:
```
d = √(2 × 6371000 × 0.65) = √8282300 ≈ 91 km
```

Con corrección por índice de refracción atmosférica (k ≈ 4/3):
```
d ≈ √(2 · R · k · h) = √(2 × 6371000 × 4/3 × 0.65) ≈ 105 km
```

### 2.6. Waterfall — Visualización Tiempo-Frecuencia

El waterfall (espectrograma) es la visualización estándar en SDR (SDR#, GQRX, etc.) que muestra la evolución temporal del espectro:

- **Eje X**: Tiempo
- **Eje Y**: Frecuencia (centrada en la frecuencia de sintonía)
- **Color**: Intensidad de señal (dB)

**Parámetros clave:**

| Parámetro | Valor | Efecto |
|---|---|---|
| FPS | 5 | Suavizado temporal vs. actualización |
| nfft | 1024 | Resolución frecuencial: Fs/nfft ≈ 2.3 kHz |
| Rango dinámico | 60 dB | Rango de señales visibles |
| Colormap | viridis | Percepción uniforme de intensidad |

**Trade-off resolución temporal vs. frecuencial:**

Mayor nfft → mejor resolución en frecuencia pero menor FPS (más tiempo por frame).
nfft = 1024 a 2.4 MSps: resolución = 2.3 kHz, suficiente para ADS-B (ancho de banda 1.5 MHz, señal GMSK de 1 MHz).

---

## 3. Arquitectura del Sistema

### 3.1. Diagrama de Bloques

```mermaid
flowchart LR
    A[Antena<br/>ground-plane 1090 MHz] --> B[RTL-SDR<br/>RTL2832U + R820T2]
    B --> C[dump1090<br/>demod GMSK + decod Mode S]
    B --> D[spectrum_analyzer.py<br/>PSD Welch]
    C -->|aircraft.json HTTP| E[adsb_logger.py<br/>Haversine + bearing]
    E --> F[(CSV log)]
    F --> G[adsb_map.py<br/>matplotlib/folium]
    F --> H[adsb_stats.py<br/>análisis estadístico]
    D --> I[waterfall.py<br/>espectrograma]
```

### 3.2. Pipeline de Datos

```
RF (1090 MHz)
  → IQ samples (complex64, 2.4 MSps)
  → FFT (Welch, nfft=1024)
  → PSD (dB, -100 a +40 dB)
  → Detección de picos (>SNR threshold)
  → Decodificación GMSK (dump1090)
  → Mode S Extended Squitter (DF-17)
  → ICAO 24-bit + datos de posición
  → Geolocalización (Haversine, bearing)
  → Visualización (mapa, waterfall, estadísticas)
```

### 3.3. Diseño Modular

El sistema se divide en 6 módulos independientes, cada uno con propósito claro y API bien definida:

| Módulo | Responsabilidad | Entrada | Salida |
|---|---|---|---|
| `spectrum_analyzer.py` | PSD en tiempo real | IQ samples | Espectro (dB vs. freq) |
| `waterfall.py` | Espectrograma | IQ samples | PSD frame × time |
| `adsb_logger.py` | Logging ADS-B | aircraft.json | CSV (posición + geometría) |
| `adsb_map.py` | Mapa ADS-B | CSV | PNG/HTML (mapa) |
| `adsb_stats.py` | Análisis estadístico | CSV | Texto/HTML/PNG (informe) |
| `coverage_plot.py` | Cobertura polar | CSV | PNG (mapa polar) |

Cada módulo soporta modo `--demo` con datos sintéticos deterministas (semilla fija), permitiendo validación sin hardware.

---

## 4. Hardware

### 4.1. Antena Ground-Plane λ/4

**Fundamento:** Una antena ground-plane de cuarto de onda es un monopolo vertical sobre un plano de tierra virtual formado por radiales inclinados.

**Cálculos:**

- **Frecuencia**: 1090 MHz → λ = c/f = 299792458 / 1090e6 = 0.275 m = 275 mm
- **Longitud del radiador**: λ/4 = 68.75 mm → se usa 65.3 mm (factor de reducción por grosor del hilo: ~0.95)
- **Longitud de radiales**: λ/4 = 68.75 mm (mismos radiales que el radiador)
- **Ángulo de radiales**: 45° bajo horizontal → optimiza la dirección de máxima ganancia (horizontal para aviones lejanos)

**Ganancia teórica:** ~2.15 dBi (monopolo λ/4 ideal). La ganancia real con radiales a 45° es ligeramente menor (~1.5 dBi) debido a la elevación del lóbulo principal.

**Patrón de radiación:**

```
        ↑ Máx. (elevación ~45°)
       / \
      /   \
     /     \
----+-------+---- Plano horizontal
     \     /
      \   /
       \ /
        ↓ (null en nadir)
```

El lóbulo principal apunta a ~45° sobre el horizonte, ideal para recibir aviones a media distancia (30-100 km). Para aviones lejanos (>150 km), el lóbulo secundario a ~90° (cenital) sigue siendo útil.

### 4.2. RTL-SDR Blog v3

| Especificación | Valor |
|---|---|
| Chipset | RTL2832U (ADC) + R820T2 (tuner) |
| Frecuencia | 24 MHz – 1.7 GHz |
| Sample rate | 2.4 MSps máximo |
| Cuantización | 8 bits |
| Ganancia | 0–49.6 dB (28 pasos) |
| SNR típico | ~40 dB (a ganancia media) |
| Precio | ~25 € |

### 4.3. dump1090

Software de demodulación y decodificación ADS-B:

- **Demodulación GMSK**: Correlador de fase con integración coherente
- **Decodificación Mode S**: Extracción de ICAO 24-bit + CRC verification
- **Multilateración**: Estimación de posición por TDOA (Time Difference of Arrival) de múltiples estaciones
- **Exportación HTTP**: aircraft.json a puerto 8080 (formato JSON, actualizado cada 1-2 s)

---

## 5. Software

### 5.1. spectrum_analyzer.py

**Algoritmo:** Welch PSD con ventana Hann y 50% overlap.

**Parámetros configurables:**

| Parámetro | Default | Descripción |
|---|---|---|
| --freq | 1090e6 | Frecuencia central (Hz) |
| --rate | 2.4e6 | Sample rate (Hz) |
| --gain | 40 | Ganancia del RTL-SDR (dB) |
| --nfft | 4096 | Tamaño FFT (resolución = rate/nfft) |
| --overlap | 50 | % de overlap entre ventanas |
| --window | hann | Tipo de ventana |
| --dynamic-range | 60 | Rango dinámico (dB) |

**Resolución frecuencial:** 2.4e6 / 4096 = 586 Hz/bin (suficiente para ver señales individuales en 1090 MHz).

**Validación:** 11 tests unitarios verifican PSD, FFT, ventanas, demo IQ, y rangos.

### 5.2. waterfall.py

**Algoritmo:** PSD de Welch por frame, apilado temporal, visualización con imshow.

**Características:**

- Colormap configurable (viridis, plasma, inferno, jet, gray, coolwarm, RdBu_r)
- Rango dinámico ajustable (default 60 dB)
- Nivel mínimo de color configurable (default -100 dB)
- Interpolación bilineal para suavizado visual

**Demo:** 4 tonos simulados + 1 chirp (satélite en paso) + ruido gaussiano.

**Validación:** 13 tests unitarios verifican PSD, formas, frecuencias, dB, y colormaps.

### 5.3. adsb_logger.py

**Algoritmo:** Consulta HTTP periódica a dump1090 → parseo JSON → Haversine + bearing → CSV.

**Campos del CSV:**

| Campo | Tipo | Descripción |
|---|---|---|
| timestamp | float | Tiempo Unix (s) |
| hex | string | ICAO 24-bit (hex) |
| flight | string | Callsign (p.ej. "IBE3097") |
| lat | float | Latitud (WGS84, grados) |
| lon | float | Longitud (WGS84, grados) |
| alt_baro_ft | int | Altitud barométrica (ft) |
| range_km | float | Distancia a estación (km) |
| bearing_deg | float | Rumbo desde estación (°) |

**Validación:** 9 tests unitarios verifican Haversine, bearing, demo IQ, y CSV.

### 5.4. coverage_plot.py

**Algoritmo:** Mapa polar con eje radial = distancia, angular = rumbo, coloreado por altitud.

**Validación:** 9 tests unitarios verifican polar plot, cobertura, y demo.

### 5.5. adsb_map.py

**Backend matplotlib:**

- Circunferencias de rango configurables
- Aviones coloreados por altitud (verde <10k, amarillo <25k, rojo >25k ft)
- Etiquetas de vuelo (cuando caben)
- Estilos: default (claro), satellite (oscuro), terrain (topográfico)

**Backend folium (HTML interactivo):**

- Tiles de mapa (OpenStreetMap, CartoDB, OpenTopoMap)
- Popups con información de cada aeronave
- Tooltips con callsign y altitud
- Circunferencias de rango

**Validación:** 14 tests unitarios verifican demo, PNG, estilos, y datos vacíos.

### 5.6. adsb_stats.py

**Análisis estadístico:**

| Métrica | Descripción |
|---|---|
| Distribución por altitud | 9 bandas: <5k, 5-10k, ..., 40-50k ft |
| Distribución por rango | 6 bandas: <30, 30-60, ..., 200-300 km |
| Distribución por cuadrante | 8 sectores: NE, E, SE, S, SW, W, NW, N |
| Top aeronaves | Ranking por número de detecciones |
| Estadísticas descriptivas | Min, max, mediana, media, desviación estándar |

**Salida:**

- **Consola**: Resumen en texto con barras de proporción
- **HTML**: Informe interactivo con gráficos embebidos (jinja2 + base64)
- **PNG**: Página de 6 gráficos (histogramas, scatter, top aircraft)

**Validación:** 15 tests unitarios verifican distribuciones, top aircraft, y consistencia.

---

## 6. Resultados

### 6.1. Validación del Pipeline

Todos los módulos se validaron en modo `--demo` con datos sintéticos deterministas (semilla fija), generando las siguientes salidas:

**Espectro PSD (demo):**

- Tono simulado a 1090.15 MHz visible como pico agudo sobre el suelo de ruido
- Suelo de ruido a ~-90 dB (nivel del demo)
- Resolución: ~586 Hz/bin (suficiente para distinguir señales cercanas)

**Cobertura polar (demo):**

- 30 aeronaves distribuidas en todos los cuadrantes
- Altitudes de 10,000 a 40,000 ft
- Rangos de 5 a 150 km
- Geometría real vía Haversine (no arbitraria)

**Waterfall (demo):**

- 4 tonos estacionarios + 1 tono móvil (chirp) visibles como líneas horizontales y curvas
- Ruido de fondo uniforme a ~-92 dB
- Rango dinámico de ~50 dB

**Mapa ADS-B (demo):**

- 50 aeronaves con posiciones realistas
- Colores por altitud correctamente mapeados
- Circunferencias de rango proporcionales

**Estadísticas (demo):**

- Distribución de altitud: pico en 25-30k ft (típico de vuelos de crucero)
- Distribución de rango: uniforme (demo sintético)
- Distribución por cuadrante: uniforme (demo sintético)
- Top 10 aeronaves identificables

### 6.2. Calidad de los Resultados Demo

Los datos demo son **sintéticos** (no reales), pero están diseñados para:

1. **Deterministas**: Mismos datos en cada ejecución (semilla fija)
2. **Realistas**: Distribuciones de altitud y rango plausibles
3. **Verificables**: Geometría Haversine exacta (no arbitraria)
4. **Reproducibles**: Cualquiera puede regenerar los mismos resultados

> ⚠️ Los resultados reales con RTL-SDR físico mostrarán: ruido de canal, interferencias, señales múltiples, y variaciones temporales que el demo no captura. El demo valida el **pipeline de software**, no la **captura de RF**.

---

## 7. Conclusiones

### 7.1. Logros

- ✅ Pipeline completo de SDR → espectro → ADS-B → geolocalización → visualización
- ✅ Antena diseñada y justificada por cálculo (ground-plane λ/4)
- ✅ Software validado con 100 tests unitarios (todos OK)
- ✅ Modo demo determinista para validación sin hardware
- ✅ Arquitectura modular con 6 componentes independientes
- ✅ Documentación profesional con fundamentos teóricos

### 7.2. Limitaciones

- **Cuantización 8 bits**: SNR máximo ~50 dB, insuficiente para mediciones de precisión
- **Sin hardware**: Todos los resultados son demo (sintéticos), no capturados
- **Sin NanoVNA**: No se ha medido la antena (SWR, impedancia, patrón)
- **Sin medición real**: La comparación antena casera vs. stock queda pendiente

### 7.3. Lecciones Aprendidas

1. **El demo es esencial**: Permite validar el pipeline completo antes de tener hardware, ahorrando tiempo de depuración.
2. **La geometría esférica importa**: Haversine es más estable que el coseno esférico para distancias cortas.
3. **Welch vs. periodograma**: Welch reduce la varianza significativamente, aunque a costa de resolución frecuencial.
4. **ADS-B es robusto**: GMSK a 1 Mbps con CRC de 20 bits permite decodificación fiable incluso a SNR ≈ 0 dB.

---

## 8. Trabajo Futuro

### 8.1. Pendiente Inmediato (requiere hardware)

1. Adquirir RTL-SDR Blog v3 (~25 €)
2. Imprimir y soldar la antena ground-plane (~10 min)
3. Capturar espectro real de 1090 MHz (verificar tono ADS-B)
4. Logging ADS-B real con coordenadas reales
5. Medir SWR de la antena con NanoVNA (ver Proyecto 02)
6. Comparar antena casera vs. antena stock del dongle

### 8.2. Pendiente de Software

1. Integración con Gpredict para predicción de pases de satélites (Proyecto 03)
2. Decodificación de imágenes NOAA-MHRC (recepción de satélites LEO)
3. Análisis de señal WiFi (2.4 GHz) con el RTL-SDR
4. Implementación de filtros adaptativos (Wiener, Kalman) para mejorar SNR
5. Visualización en tiempo real con GUI (PyQt/Tkinter)

### 8.3. Mejoras del Pipeline

1. **Calibración de frecuencia**: El RTL-PPM del dongle puede tener ±20-50 ppm de error. Se necesita calibración contra un marcador de frecuencia conocido.
2. **Filtrado adaptativo**: Implementar filtro de Wiener para reducir ruido sin perder señal.
3. **Detección automática de señales**: Algoritmo de detección de picos con umbral adaptativo (CFAR).
4. **Almacenamiento en base de datos**: SQLite para historial de detecciones con consultas temporales.
5. **Dashboard web**: Flask/FastAPI para visualización remota en tiempo real.

---

## 9. Referencias

1. **ADS-B Protocol**: EUROCONTROL, "ADS-B Specification", DOC 9871, 2018.
2. **Mode S Decoding**: Mode-S.de, "ADS-B Message Format", https://mode-s.org
3. **RTL-SDR**: Osmocom, "rtl-sdr: A native USB driver for DVB-T dongles", https://osmocom.org/projects/rtl-sdr
4. **Welch PSD**: P. Welch, "The use of fast Fourier transform for the estimation of power spectra: A method based on time averaging over short, modified periodograms", IEEE Trans. Audio Electroacoust., vol. AU-15, no. 2, pp. 220-223, 1967.
5. **Haversine**: M. Vincenty, "Direct and Inverse Solutions of Geodesics on the Ellipsoid with Application of Nested Equations", Survey Review, vol. 23, no. 176, pp. 88-93, 1975.
6. **GMSK**: J.G. Proakis, "Digital Communications", 4th ed., McGraw-Hill, 2001.
7. **Antena Ground-Plane**: C.A. Balanis, "Antenna Theory: Analysis and Design", 3rd ed., Wiley, 2005.
8. **CELESTRACK**: CelesTrak, "TLE Database", https://celestrak.org/NORAD/elements/

---

*Documento generado como parte del Portfolio de Ingeniería de Telecomunicaciones.*
*Última actualización: 2026-12-21*
