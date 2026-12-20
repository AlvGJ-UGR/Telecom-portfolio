# Actualización automática de TLE en Gpredict

## Objetivo

Mantener los elementos orbitales (TLE) de los satélites objetivo (NOAA 15/18/19, Meteor-M2 y sucesores) actualizados en Gpredict sin intervención manual constante, dentro del alcance ya decidido para la Fase B: **integración y validación de Gpredict como motor de predicción orbital, no reimplementación de TLE/Azimuth/Elevation/Doppler propios** (ver `rotor/rotor_design.md` y `.ai/DECISIONS.md`).

## Por qué importa

Un TLE se degrada con el tiempo: el arrastre atmosférico y otras perturbaciones hacen que la posición predicha se aleje del satélite real cuanto más viejo es el elemento. Con un rotor de 0.088°/paso pero un TLE de varios días de antigüedad, el error dominante del sistema completo no es mecánico, es orbital — de nada sirve la precisión del rotor (`rotor_design.md`) si el dato de entrada ya está desactualizado. Automatizar esto es lo que separa "hice una prueba puntual" de "el sistema es operable de forma sostenida".

## Fuente de datos: CelesTrak, formato de consulta dinámica

CelesTrak dejó de mantener los ficheros `.txt` estáticos de la ruta antigua (`celestrak.org/NORAD/elements/<nombre>.txt`) y los sustituyó por consultas dinámicas al endpoint `gp.php`, que además evitan descargar listas completas cuando solo interesan unos pocos satélites.

Dos formas de consulta relevantes para este proyecto:

**Por catálogo NORAD individual (recomendado — solo los satélites que de verdad se van a recibir):**

```
https://celestrak.org/NORAD/elements/gp.php?CATNR=25338&FORMAT=tle   # NOAA 15
https://celestrak.org/NORAD/elements/gp.php?CATNR=28654&FORMAT=tle   # NOAA 18
https://celestrak.org/NORAD/elements/gp.php?CATNR=33591&FORMAT=tle   # NOAA 19
https://celestrak.org/NORAD/elements/gp.php?CATNR=40069&FORMAT=tle   # METEOR-M 2
https://celestrak.org/NORAD/elements/gp.php?CATNR=44387&FORMAT=tle   # METEOR-M2 2
https://celestrak.org/NORAD/elements/gp.php?CATNR=57166&FORMAT=tle   # METEOR-M2 3
https://celestrak.org/NORAD/elements/gp.php?CATNR=59051&FORMAT=tle   # METEOR-M2 4
```

**Por grupo (alternativa más simple, descarga más satélites de los necesarios):**

```
https://celestrak.org/NORAD/elements/gp.php?GROUP=weather&FORMAT=tle
```

⚠️ Verificar antes de dar por buenos estos NORAD ID: los números de catálogo son estables una vez asignados, pero conviene confirmarlos contra el listado vigente de CelesTrak (`https://celestrak.org/NORAD/elements/gp.php?GROUP=weather&FORMAT=tle`) por si algún satélite de la lista ya ha decaído o se ha lanzado un Meteor-M2 nuevo desde que se escribió este documento — la lista de satélites meteorológicos operativos cambia con el tiempo.

Se elige **por catálogo individual** en vez de por grupo como configuración por defecto: coincide con el principio de "no descargar más de lo necesario" que pide explícitamente CelesTrak en su documentación (para no sobrecargar su servicio), y mantiene la lista de Gpredict limpia, mostrando solo los satélites que este proyecto puede recibir de verdad (banda 137 MHz).

## Mecanismo de actualización en Gpredict (nativo, sin script propio)

Gpredict incluye un sistema de actualización de TLE integrado (`Edit → Update TLE Data...` en la versión estándar de Alexandru Csete, OZ9AEC) con dos modos:

- **Actualización manual**: bajo demanda, útil para forzar un refresco justo antes de un pase importante.
- **Actualización automática programada**: frecuencia configurable a **diaria, semanal o mensual** (no permite fijar la hora del día exacta en la que se ejecuta, solo la periodicidad).

No se reimplementa este mecanismo con un script propio: es exactamente el tipo de funcionalidad ya resuelta que la decisión de arquitectura de este proyecto dice que no hay que reinventar (ver `.ai/DECISIONS.md`, entrada "resuelta" del 2026-07-02).

### Configuración recomendada

| Parámetro | Valor recomendado | Justificación |
|---|---|---|
| Fuentes de TLE | Las URLs `CATNR` individuales de la tabla anterior (una por satélite objetivo) | Evita descargar el grupo completo; lista limpia y explícita |
| Frecuencia de auto-actualización | Semanal | Los satélites objetivo son LEO estables (no maniobras frecuentes); una cadencia semanal mantiene el TLE base fresco sin sobrecargar CelesTrak. CelesTrak pide explícitamente no re-descargar con más frecuencia que cada ~2h, así que diario ya sería innecesariamente agresivo para este caso de uso |
| Actualización manual adicional | Antes de cualquier pase que se vaya a grabar/documentar como resultado | Un TLE de días de antigüedad es aceptable para pruebas, pero no para el pase "de referencia" que se use en la comparación fija vs. motorizado del checklist de resultados |

⚠️ **Nota de honestidad técnica**: el nombre exacto del menú y la ubicación del diálogo de configuración de fuentes/frecuencia pueden variar ligeramente entre versiones de Gpredict (2.2 vs. 2.3+), y no ha sido posible verificarlo de forma interactiva contra la instalación real del usuario. Al abrir Gpredict, confirmar la ruta exacta del menú (`Edit → Preferences` o `Edit → Update TLE Data`, según versión) y actualizar esta nota si difiere.

## Qué NO hace este documento

No calcula ni valida el algoritmo de propagación SGP4/SDP4 usado internamente por Gpredict, ni la precisión Azimuth/Elevation/Doppler resultante — eso pertenece a los puntos de Fase B pendientes de hardware (verificación de error angular y de compensación Doppler contra el rotor físico), no a este documento, que cubre únicamente la entrada de datos (TLE) al sistema.

## Estado

🟢 Metodología y fuentes de TLE definidas y documentadas. Configuración real en la instalación de Gpredict del usuario: pendiente (tarea de un solo uso, unos minutos, sin dependencia de hardware del rotor).
