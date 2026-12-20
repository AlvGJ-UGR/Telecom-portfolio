# Ejemplos de TLE (solo para pruebas de la herramienta, NO para uso real)

Estos ficheros son datos de ejemplo usados para validar `rotor/satellite_tracker.py`
durante su desarrollo. **No usar para un pase real**: ambos están desactualizados
(la ISS es de 2014; el de NOAA 19 tiene ~76 días de antigüedad respecto a cuando
se generó esta documentación). Antes de un pase real, obtener un TLE fresco según
la metodología de [`../docs/tle_update.md`](../docs/tle_update.md).

- `iss_reference_skyfield_docs.tle` — TLE de referencia tomado literalmente de la
  documentación oficial de Skyfield (rhodesmill.org/skyfield/earth-satellites.html),
  usado para validar el cálculo topocéntrico contra un caso fijo y reproducible.
- `noaa19_2026-04-19_epoch.tle` — TLE real de NOAA 19 obtenido de CelesTrak (vía
  resultado de búsqueda, no descarga directa — celestrak.org bloquea el acceso
  automatizado por robots.txt), usado para probar el script con un satélite y
  ubicación reales.
