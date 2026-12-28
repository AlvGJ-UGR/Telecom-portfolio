# CHANGELOG

Registro de cambios relevantes del repositorio, sesión a sesión. Formato libre, orientado a legibilidad para un revisor, no a un estándar tipo Keep a Changelog estricto.

---

## 2026-12-28 (sesión 5) — fix CI: job rotctld bridge-tests fallaba por dependencias ausentes

Modificado:

* `.github/workflows/ci.yml` — el job `project-03-bridge-tests` ahora instala `numpy` y `skyfield` antes de correr los tests del rotor. Causa raíz del fallo preexistente en CI (runs 23 y 24, y anteriores): el job ejecutaba `unittest discover` sin instalar dependencias; `tests/test_satellite_map.py` importa `numpy` y `satellite_map.py`/`satellite_tracker.py` usan `skyfield`, de modo que en un runner limpio fallaba con `ModuleNotFoundError` (~2 s). Reproducido localmente con venv limpio (fallo idéntico) y verificado tras el fix (62/62 OK).

---

## 2026-12-27 (sesión 4) — organización y presentación del repositorio

Modificado:

* `.github/workflows/ci.yml` — nuevo job `project-03-gui-sdr-tests`: la CI ahora ejecuta la suite headless completa del Proyecto 03 (`gui/test_*.py` + `sdr/test_*.py`, 173 tests) con Python 3.11 + pytest/flask/skyfield; antes solo se ejercitaban los tests del bridge rotctld.
* `.gitignore` — añadidos `*.zip` y `.pytest_cache/`.
* `README.md` / `README.en.md` — fila del Proyecto 03 actualizada: consola de operación web local, GUI desacoplada y planificación Doppler con TLEs reales; stack añade Flask.
* `projects/03-satellite-ground-station/README.md` — nueva sección "3. Software PC — GUI web local + preparación de recepción SDR" (gui/web mission-control, controller, settings, skyfield_tracker, sdr/frequency_table, sdr/doppler_schedule, reception_chain_design); línea de estado actualizada; checklist: añadidos ítems completados (software PC, preparación Fase G) y uno pendiente nuevo (verificación empírica de frecuencias `community-unverified`).
* `docs/index.html` (sitio GitHub Pages) — sección del Proyecto 03: lede menciona la consola web local; bloques "Software" (arquitectura desacoplada, 173 tests en CI) y "Results" (dogfood del generador Doppler con TLEs CelesTrak reales, etiquetado como comprobación de coherencia física, no medida de recepción).

Eliminado del árbol de trabajo (no trackeado):

* `projects/03-satellite-ground-station/gui.zip` — backup obsoleto de 82 MB (contenía `.venv` y cachés); movido a `/tmp/opencode/gui_backup_2026-12-23.zip` (preservado, no destruido).

Verificado: 173 tests OK con el comando exacto de CI; HTML del sitio parsea sin errores.

---

---

## 2026-12-26 (sesión 3) — Fase G: preparación de software SDR

Añadido:

* `projects/03-satellite-ground-station/sdr/__init__.py` — nuevo paquete `sdr/` (preparación de software de Fase G): docstring con propósito y `__version__ = "0.1.0"`.
* `projects/03-satellite-ground-station/sdr/frequency_table.py` — **tabla de perfiles de servicio 137 MHz** con trazabilidad: dataclass congelada `SatelliteProfile` (nombre, NORAD, servicio APT/LRPT, frecuencia nominal con `freq_status="community-unverified"`, estado del servicio verificado con fecha y fuente); 7 perfiles (METEOR-M2 3/4 operativos, 2 históricos LRPT, NOAA-15 desmantelado 2025-08-19, NOAA-18/19 sin APT); API: `list_profiles(service, active_only)`, `get_profile(name, norad_id)` case-insensible con detección de ambigüedad, `validate_freq` propia (duplicación deliberada para mantener `sdr/` desacoplado de `gui/`, documentada en DECISIONS.md), `profile_to_dict`.
* `projects/03-satellite-ground-station/sdr/doppler_schedule.py` — **generador de horarios Doppler** que reutiliza el motor SGP4 del proyecto (`gui/skyfield_tracker.py`): carga TLE desde fichero (2 o 6 líneas), `build_schedule_for_tle` (paseos vía `predict_passes` + muestreo lineal N puntos AOS→LOS de `doppler_shift_hz`), salida CSV (una fila por muestra) o JSON, CLI argparse completa (`--tle/--sat-name/--norad-id/--lat/--lon/--elev/--hours/--min-elev/--freq/--samples/--out/--format`), códigos de salida 0/1/2; `--sat-name` sin `--tle` explica que la tabla no lleva TLE y da la URL de CelesTrak.
* `projects/03-satellite-ground-station/sdr/reception_chain_design.md` — **documento de diseño de la cadena de recepción**: estado real del servicio en 137 MHz verificado con fuente (APT extinto: NOAA-15 desmantelado 2025-08-19 → LRPT Meteor-M2 3/4 es el único objetivo VHF operativo; TLEs CelesTrak descargados y confirmados operativos 2026-12-26); parámetros de señal APT y LRPT verificados contra fuentes primarias; advertencia de trazabilidad para frecuencias por satélite (conocimiento de comunidad, verificar antes de usar); comparativa de antenas (V-dipolo → QFH → Yagi+rotador) con decisión de diseño; flowgraph GNU Radio LRPT (QPSK diferencial, sync words, RS 255/239, Viterbi, salida RGB); estrategia Doppler con 3 opciones y decisión provisional A+C (fija + grabación I/Q cruda), B (pre-compensación) documentada para cuando haya NTP; procedimiento experimental preparado pero sin ejecutar (ninguna medida inventada).
* `projects/03-satellite-ground-station/sdr/test_frequency_table.py` — 15 tests headless (vocabularios, filtros, `validate_freq` con nan/inf, serialización, flag community-unverified).
* `projects/03-satellite-ground-station/sdr/test_doppler_schedule.py` — 22 tests headless (carga TLE 2/6 líneas y errores, writers CSV/JSON con roundtrip y caso vacío, build orbital con fixture ISS guardado por SKYFIELD_AVAILABLE, CLI end-to-end con códigos de salida).

Corregido:

* `projects/03-satellite-ground-station/gui/skyfield_tracker.py` — **bugfix de bug latent**: `current_position(t)` lanzaba `AttributeError: 'Angle' object has no attribute 'km'` cuando el satélite estaba sobre el horizonte (`elevation_km=alt.km`; solo se evaluaba en pases reales). Corregido con aproximación esférica documentada (ley del coseno, R=6371 km) a partir del rango topocéntrico `dist.km` y la elevación aparente; el campo pasa a significar "altitud sobre el nivel del mar" como indicaba su docstring.
* `projects/03-satellite-ground-station/gui/test_skyfield_tracker.py` — test de regresión: recorre 24 h muestreando cada 5 min; si hay instantes visibles, `elevation_km` debe ser float > 0 y < 5000 km.

Modificado:

* `.ai/MASTER_PLAN.md` — Fase G: nuevo ítem `[x]` "preparación de software"; ítems GNU Radio/NOAA/Meteor/SDR++/sincronización anotados con estado real (pendientes de hardware).
* `.ai/PROJECT_STATE.md` — Última sesión 2026-12-26; "Próxima tarea" actualizada (la preparación SDR de software está hecha; el siguiente paso de valor real es hardware).
* `.ai/DECISIONS.md` — entrada 2026-12-26: estructura del paquete `sdr/` y duplicación deliberada de `validate_freq`.

Verificado:

* Suite completa: **173 tests OK** (`python3 -m pytest gui/test_*.py sdr/test_*.py -q`; 135 previos intactos + 37 nuevos + 1 regresión).
* Dogfood real del generador con TLEs CelesTrak de METEOR-M2 3 (57166) y METEOR-M2 4 (59051), observador Madrid (40.4168, -3.7038, 650 m), ventana 48 h, elevación mín 10°, 20 muestras/pase: **16 pases CSV / 17 JSON** (un pase entró en la ventana entre ejecuciones), elevaciones máximas hasta ~34°, duración ~9.5 min, **shifts −2996…+2995 Hz en 137.1 MHz** — orden de magnitud físicamente coherente con LEO mm≈14.2 (v_radial máx ≈ 6.5 km/s → Δf = f·v/c ≈ 3 kHz). Es comprobación de coherencia física, no medida de recepción.
* CLI: exit 0 en rutas válidas (CSV y JSON), exit 2 en argumentos inválidos (`--sat-name` sin TLE con mensaje útil, fichero inexistente); no se crea fichero de salida en errores.

---

## 2026-12-25 (sesión 2)

Modificado:

* `projects/03-satellite-ground-station/gui/web/static/css/style.css` — **redesign completo con dirección de arte "ORBITAL CONSOLE"**: identidad visual original de consola de misión aeroespacial industrial. Fondo de vacío espacial con starfield CSS (`body::before`, 12 radial-gradients 1-1.5px con destellos ámbar/teal) + rejilla fina y viñeta (`body::after`); tokens de color rehechos (accent ámbar `#f2a33c` para marca/acciones primarias, teal `#38d1cc` para telemetría); tipografía mono-forward con micro-labels en mayúsculas y letter-spacing, numerales tabulares; paneles angulosos (radius 3-4px) con brackets HUD en esquinas; scanlines sobre canvas y consola de log; LEDs de estado en badges; glow en focus/hover; bloque `prefers-reduced-motion`; nuevo breakpoint 640px (KPIs 2 columnas, topbar envolvente, layout apilado); el panel de pases se estira para llenar la columna izquierda (`flex:1` + scroll interno). Se conservan todos los nombres de tokens y clases que usa el JS (`--cyan`, `--fg-faint`, `--success`, `badge ok/err/warn/info`, `kpi-value success/error`, `log-line`, `btn*`, `empty`, `num`, `presets`, `meta`) como alias, sin romper ningún contrato.
* `projects/03-satellite-ground-station/gui/web/static/js/app.js` — colores de los canvas alineados con la nueva paleta: grid/ejes, series AZ `#38d1cc` / EL `#f2a33c`, trail del skyplot teal translúcido, punto de posición visible `#43d97b` / no visible `#f4516c` (canvas no resuelve variables CSS: se mantienen los hex literales, patrón previo).
* `projects/03-satellite-ground-station/gui/web/static/index.html` — meta `color-scheme: dark`, favicon SVG inline (data-URI, sin peticiones extra), `role="log"` + `aria-label` en la consola de logs. Todos los IDs referenciados por app.js intactos.

Verificado: 135 tests OK (`python3 -m pytest gui/test_*.py -q`); servidor arrancado con XDG aislado; capturas headless reales en 1440×900 (Chrome) y 620×900 (Chrome) confirman layout desktop y breakpoint móvil; API ejercitada end-to-end vía curl (POST /api/demo, select, tracking start, history 500+, doppler, logs) sin errores en el log del servidor.

Nota: la predicción de pases devuelve 0 con los TLEs demo (epoch 2025/001 frente a la fecha actual simulada) porque el decaimiento orbital acumulado aleja la órbita; comportamiento preexistente y ya documentado en `tle_manager.py` ("no deben usarse para pases reales"). No es regresión del redesign.

---

## 2026-12-25

Añadido:

* `projects/03-satellite-ground-station/gui/settings.py` — **persistencia de configuración y logging** (Fase F): esquema tipado `DEFAULTS` + `validate_values()` (colección de todos los errores, coerción de strings numéricos, rechazo de bools en campos numéricos, elevación negativa permitida por validez física), clase `Settings` (ruta XDG-config inyectable, carga en init, guardado atómico tmp+fsync+os.replace), `resolve(cli, stored)` (precedencia CLI > archivo > defaults), `install_file_logging()` → sink o None (RotatingFileHandler 512KB×3, deduplicación por tag, flask-optional para defaults web), `SettingsError`, rutas `default_config_path()`/`default_log_path()` (XDG con fallback `~`)
* `projects/03-satellite-ground-station/gui/test_settings.py` — 31 tests headless: 6 clases (TestDefaultsSchema, TestValidateValues, TestSettingsStore, TestResolve, TestXdgPaths, TestFileLogging); total suite 135 tests OK
* Flags CLI nuevos en ambos entry points: `--config PATH`, `--log-file PATH`, `--no-log-file`, `--save-settings`; grupos argparse (rotctld / observador-SDR / servidor web / persistencia local); sentinels `None` para que CLI no pise defaults históricos; códigos de salida 2 config inválida / 1 OSError servidor / 0 éxito

Modificado:

* `projects/03-satellite-ground-station/gui/controller.py` — kwarg `log_sink=None`: `_log()` reenvía al sink fuera del lock con try/except (logging nunca rompe el control); logs de ciclo de vida "Controlador iniciado (modo DEMO/ROTCTLD)" / "Controlador cerrado"
* `projects/03-satellite-ground-station/gui/web/__main__.py` — reescrito con resolución de settings (CLI > guardado > defaults), logging a fichero y persistencia `--save-settings`; delega a `Settings.resolve`
* `projects/03-satellite-ground-station/gui/gui.py` — `main()` delega ahora en `gui.web.__main__.main` (ambos entry points comparten exactamente la misma precedencia de settings + logging); `parse_args` intacto (bloqueado por test_gui.py)
* `.ai/MASTER_PLAN.md`, `.ai/PROJECT_STATE.md` — Fase F logs+configuración marcadas `[x]`

Verificado: 135 tests OK; smoke tests de ambos entry points (`gui/gui.py` y `-m gui.web`) con XDG aislados — HTTP 200 en `/` y `/api/state`, fichero de log escrito con 2 líneas de ciclo de vida, `--save-settings` persiste el esquema completo, segunda ejecución respeta el fichero guardado (puerto desde archivo), `--no-log-file` no añade líneas, `--no-demo` arranca en modo ROTCTLD con reconexión no bloqueante.

**Balance de la sesión**: La Fase F de software PC queda completa en su parte de PC (GUI, logs, configuración). Todo lo restante del Proyecto 03 (Fases B validación Gpredict/rotctld real, C-E firmware/mecánica, G-J SDR/recepción) requiere hardware físico.

---

## 2026-12-24

Añadido:

* `projects/03-satellite-ground-station/gui/` — **GUI web local con arquitectura desacoplada** (Opción A del MASTER_PLAN):
  * `gui/controller.py` — controlador único UI-agnóstico: único consumidor de `tle_manager`, `rotctld_client` y `skyfield_tracker`; hilo de seguimiento daemon con apagado limpio, reconexión al rotor no bloqueante con throttle, predicción de pases en hilo aparte, validación de TLE/frecuencia/ángulos, `snapshot()` JSON-safe (casts explícitos de tipos numpy)
  * `gui/web/` — backend Flask (REST + SSE) en 127.0.0.1:8037; entry point `python3 -m gui.web` con `--web-host/--web-port/--no-browser`
  * `gui/web/static/` — frontend sin build: tema oscuro "mission control" con tokens CSS centralizados, KPIs, tabla de pases, gráficos Az/El en canvas + skyplot polar, consola de logs con severidad, modal TLE
  * `gui/test_controller.py` y `gui/test_web_api.py` — tests headless del controlador y de la API web; total 104 tests OK (61 legacy intactos)

Modificado:

* `projects/03-satellite-ground-station/gui/gui.py` — reescrito como launcher retrocompatible (re-exporta constantes y `parse_args`, `main()` arranca el servidor web); sin tkinter a nivel de módulo
* `projects/03-satellite-ground-station/gui/legacy_tk_gui.py` — GUI Tkinter original preservada íntegra (nueva ubicación)
* `.ai/MASTER_PLAN.md`, `.ai/PROJECT_STATE.md` — estado actualizado

**Balance de la sesión**: La GUI del Proyecto 03 pasa de Tkinter acoplado a arquitectura web local desacoplada (backend Flask + frontend estático), manteniendo compatibilidad total con los tests legacy y los entry points históricos.

---

## 2026-12-23 (sesión 2)

Mejorado:

* `projects/03-satellite-ground-station/gui/gui.py` — **apariencia profesional de la GUI**: detección de fuentes del sistema en tiempo de importación (UI: Cantarell/Fira Sans/Ubuntu; monoespaciada: JetBrains Mono/DejaVu Sans Mono) en sustitución de Segoe UI/Consolas (inexistentes en Linux); Treeview con altura de fila y encabezados pulsables, lista desplegable del combobox en tema oscuro, spinboxes y scrollbars tematizados; relleno de área bajo las curvas de los gráficos; log con etiquetas de severidad (error en rojo, aviso en naranja, éxito en verde) y selección azul; rcParams de matplotlib en tema oscuro; diálogo de TLE manual oscuro y transient. 61 tests OK, ambos entry points verificados (`a06085f`).

Corregido:

* `projects/03-satellite-ground-station/gui/gui.py` — **errores de tiempo de ejecución en GUI**: AttributeError `pos_visible` (widget renombrado en mejoras visuales pero no actualizado en `_update_tracking_display`), TclError `-text` en StatusIndicator (usa set_text/set_color), race condition al cerrar ventana durante tracking (RuntimeError `main thread is not in main loop`). Añadido cierre limpio con protocolo WM_DELETE_WINDOW que detiene el hilo de tracking, wrapper thread-safe para root.after() y centrado de ventana al inicio. 61 tests OK.

---

## 2026-12-23

Mejorado:

* `projects/03-satellite-ground-station/gui/gui.py` — **mejoras visuales GUI**: tema oscuro completo (COLOR_BG, COLOR_BG_LIGHT, COLOR_ACCENT, etc.), widget StatusIndicator para feedback visual (círculos de color), TrackingPlot con fondo oscuro (#252526) y colores de línea diferenciados (azul #0078d4 para Azimut, turquesa #49c4cc para Elevación), InfoLabel con tipografía mejorada (Consolas para valores), emojis en títulos de paneles (🛰️ 📍 📅 📻 🎮 📊 📝), botones con estilos de acento (Accent.TButton para primarias, Danger.TButton para destructivas), layout del panel central con grid para posición actual (Az/El/Dist en fuente grande 16pt bold), panel estado con indicadores visuales en lugar de labels de texto plano, log con fuente Consolas y fondo oscuro (#2d2d30), ventana ampliada a 1280x850 para mejor distribución, mejor espaciado y padding en todos los paneles.

Modificado:

* `.ai/PROJECT_STATE.md` — sesión 2026-12-23 actualizada con mejoras visuales GUI
* `CHANGELOG.md`

**Balance de la sesión**: La GUI del Proyecto 03 ahora tiene una apariencia moderna y profesional con tema oscuro. El siguiente paso de valor real sigue siendo hardware (ESP32, motores, RTL-SDR) y validación experimental.

---

## 2026-12-22

Añadido:

* `projects/03-satellite-ground-station/gui/` — **GUI completa para la estación terrena de satélites** (Fase F del MASTER_PLAN):
  * `tle_manager.py` — gestión TLE: parseo, biblioteca, satélites demo, propiedades derivadas (altitude, period, semi-major axis)
  * `rotctld_client.py` — cliente TCP para el protocolo rotctld (Hamlib) + simulador MockRotor
  * `skyfield_tracker.py` — tracker orbital con Skyfield (SGP4): posición Az/El/distancia, predicción de pases, corrección Doppler
  * `gui.py` — interfaz Tkinter + matplotlib: selección TLE, tracking en tiempo real, control rotor, visualización Az/El
  * `__init__.py` — exports del paquete con lazy loading PEP 562 para constantes y parse_args
  * Tests completos: 61 tests OK (test_tle_manager, test_skyfield_tracker, test_gui, test_rotctld_client)
  * `.venv` — entorno virtual con skyfield 1.55, matplotlib, pytest, hypothesis

Corregido:

* Bugs de parseo TLE en `tle_manager.py`: epoch (columnas [18:20] y [20:32]), mean_motion ([52:63] no [53:63]), fórmula de semi-major axis (división por 86400 no 60)
* Compatibilidad skyfield 1.55: `Time.utc` es CalendarTuple (no atributos utc_year), `EarthSatellite` no expone `.line1`/`.line2` (TLEs se pasan al constructor de SkyfieldTracker)
* Imports en tests: patrón `sys.path.insert(0, ...)` para directorio con guiones en el nombre
* `gui.py`: `args.sdr_freq_hz` → `args.sdr_freq` (argparse convierte `--sdr-freq` a `sdr_freq`)
* `gui.py`: `--demo` ahora es True por defecto (coherente con la UX documentada), añadido `--no-demo` para desactivar explícitamente
* `tle_manager.py`: `demo_satellites()` era `@staticmethod` pero usaba `cls()` — corregido a `TLELibrary()`
* `test_skyfield_tracker.py`: imports de `Observer` dentro de los métodos de test (no a nivel de clase)
* `gui/__init__.py`: añadidos lazy exports PEP 562 (`__getattr__`, `__dir__`) para constantes y `parse_args` desde `gui.gui` sin forzar import de tkinter

Modificado:

* `.ai/MASTER_PLAN.md` — Fase F: GUI marcada como completada
* `.ai/PROJECT_STATE.md` — sesión 2026-12-22 actualizada con el trabajo de la GUI
* `CHANGELOG.md`

**Balance de la sesión**: Proyecto 03 avanza de "sin GUI" a "GUI completa y testada". Los siguientes pasos de valor real son hardware (ESP32, motores, RTL-SDR) y validación experimental, no más código.

---

## 2026-07-04 (f)

Añadido:

* `projects/02-antenna-design-vna/sim/helix_gap_sweep.json` — barrido real de separación hélice-plano de tierra (0-40mm), intento de adaptación de impedancia citando literatura real (Kraus 1977, Mardani et al.).

**Resultado negativo, documentado sin maquillar**: el barrido no encuentra un punto de buena adaptación (VSWR₅₀ entre 6 y 46 en todo el rango probado, empeorando drásticamente a corta separación antes de mejorar lentamente). Se concluye que las técnicas de adaptación que sí funcionan en la literatura (tira plana de Kraus, sección de cuarto de onda de impedancia controlada) requieren geometría de parches en NEC2, fuera de alcance de esta pasada — queda como pendiente explícito para hardware real (NanoVNA) o una futura sesión con modelado de parches.

Modificado:

* `projects/02-antenna-design-vna/antenna/helix_design.md`.

---

## 2026-07-04 (e)

Añadido:

* `projects/02-antenna-design-vna/antenna/helix_design.md`, `antenna/helix_support.scad`, `sim/helix_24_nec2.py`, `sim/helix_24_final.json`, `sim/helix_c_over_lambda_sweep.json`, `assets/helix_24_vswr.png`, `assets/helix_24_pattern.png`, `assets/helix_support_preview.png` — tercera y última antena prevista del Proyecto 02: helicoidal axial de 10 vueltas para 2.4GHz.

**Contratiempo real de biblioteca, resuelto y documentado**: la primitiva nativa de hélice de PyNEC (`geo.helix()`) produce el error "Geometry has no wires or patches" — confirmado como bug conocido y ya reportado en el repositorio oficial de `necpp` (issue #48) antes de descartar esa vía, no asumido como error propio. Reconstruida la geometría a mano como poli-línea de segmentos rectos (24 puntos/vuelta, técnica NEC2 estándar).

**Hallazgo documentado con honestidad, sin forzar una explicación**: la reactancia de entrada simulada (~-155Ω) no coincide con la regla empírica simplificada de Kraus (~140Ω resistivo puro), y no se elimina barriendo C/λ en todo el rango recomendado (0.90-1.20) — la causa exacta no se ha identificado con certeza; queda como pregunta abierta para la medición real con NanoVNA.

Modificado:

* `projects/02-antenna-design-vna/README.md`, `MASTER_PLAN.md`, `PROJECT_STATE.md`.

**Balance de portfolio (nota explícita)**: con la helicoidal, las 3 antenas previstas del Proyecto 02 y el rotor del Proyecto 03 agotan razonablemente el diseño/simulación ejecutable sin hardware. `PROJECT_STATE.md` señala explícitamente que el siguiente paso de valor real es hardware, no más diseño — recomendación ya repetida varias sesiones consecutivas.

---

## 2026-07-04 (d)

Añadido:

* `projects/02-antenna-design-vna/antenna/biquad_reflector_frame.scad` — marco físico del reflector de la biquad: 4 patas separadoras a la distancia simulada (34.4mm) + marco con rebaje para sujetar una lámina metálica real (cobre-clad de PCB o aluminio) sin pegamento. Validado geométricamente (1 único componente de volumen positivo en el primer intento — a diferencia de las dos piezas anteriores del rotor, esta vez sin fallos de conectividad).
* `projects/02-antenna-design-vna/assets/biquad_reflector_frame_preview.png`.

Modificado:

* `projects/02-antenna-design-vna/antenna/biquad_design.md`, `README.md`, `MASTER_PLAN.md`, `PROJECT_STATE.md` — reflector de la biquad pasa de "simulado, mecánica pendiente" a "simulado y con mecánica lista para fabricar".

Nota de balance del portfolio: con esta pieza, el diseño/simulación software-only razonable en los Proyectos 02 y 03 está prácticamente agotado (Yagi, biquad y rotor ya no tienen más recorrido sin hardware; solo queda la helicoidal como antena nueva). Señalado explícitamente en `PROJECT_STATE.md` como punto de rendimientos decrecientes: toca priorizar hardware, no más diseño.

---

## 2026-07-04 (c)

Añadido:

* `projects/03-satellite-ground-station/rotor/elevation_antenna_mount.scad` — acoplador eje-mástil: monta la antena QFH sobre el eje del motor de elevación y porta el taco de homing de ese eje (pieza que cerraba el hueco dejado en la sesión anterior). Diseñada como pieza independiente, calibrada en campo, ya que su posición axial depende de una medida del motor no verificada.
* `projects/03-satellite-ground-station/rotor/elevation_antenna_mount_preview.png`.

**Validación geométrica encontró un segundo fallo real de conectividad esta sesión** (tras el de `elevation_fork()` en la sesión anterior): el hub del eje y el zócalo del mástil resultaron ambos huecos justo en el punto donde sus ejes se cruzan, así que una unión que parecía correcta por solape de cajas delimitadoras no tocaba ningún material sólido real. Un primer intento de pieza de unión tampoco alcanzaba la pared real del tubo del mástil. Corregido y reverificado con `trimesh`: 1 único componente de volumen positivo.

Modificado:

* `projects/03-satellite-ground-station/rotor/rotor_design.md`, `README.md`, `MASTER_PLAN.md` (Fase C y D), `PROJECT_STATE.md` — homing de elevación pasa de "a medias" a resuelto (mecánica completa en ambos ejes; calibración fina queda para cuando exista hardware real).

---

## 2026-07-04 (b)

Añadido:

* `projects/03-satellite-ground-station/rotor/satellite_tracker.py` — cliente `rotctld` standalone: calcula Az/El real de un satélite concreto con Skyfield (no reimplementa SGP4) y lo sigue por el mismo protocolo que usaría Gpredict, sin necesitar su GUI. Incluye `--predict-next-pass` (AOS/culminación/LOS) y `--dry-run`.
* `projects/03-satellite-ground-station/rotor/requirements.txt` — dependencias del rotor (`pyserial`, `skyfield`).
* `projects/03-satellite-ground-station/tle_examples/` — TLEs de ejemplo usados para validar el tracker (referencia oficial de Skyfield para la ISS; NOAA 19 real vía CelesTrak), con README explicando que no son para uso real (desactualizados).

Validado en tres niveles antes de darlo por bueno: (1) cálculo orbital contra el TLE de referencia de la documentación oficial de Skyfield, comprobando continuidad física de la trayectoria (sin saltos ni valores fuera de rango); (2) integración end-to-end real — `rotctld_bridge.py --demo` lanzado como servidor TCP de verdad, con el tracker conectado como cliente real, no una prueba unitaria; (3) prueba con TLE real de NOAA 19 obtenido de CelesTrak (~76 días de antigüedad, detectado correctamente por el aviso automático del propio script) dando predicciones de pase físicamente coherentes con el comportamiento real de un satélite heliosíncrono.

Modificado:

* `projects/03-satellite-ground-station/rotor/rotor_design.md` — sección nueva documentando el tracker, su justificación (complementa a Gpredict, no lo reemplaza) y las tres verificaciones hechas.
* `projects/03-satellite-ground-station/README.md`, `MASTER_PLAN.md` (Fase F), `PROJECT_STATE.md`.

---

## 2026-07-04 (a)

Añadido:

* `projects/03-satellite-ground-station/rotor/rotor_mount.scad` (revisión 2) — finales de carrera: soporte + taco de homing de azimut (completo), soporte de homing de elevación (a medias, taco pendiente de una pieza que aún no existe — soporte de antena sobre el eje de elevación). **Corregido un fallo estructural real preexistente, nunca detectado antes de esta sesión**: los dos brazos de `elevation_fork()` no estaban conectados entre sí (2 piezas sueltas en vez de 1 horquilla) — encontrado y corregido validando cada una de las 4 piezas del rotor individualmente con OpenSCAD + comprobación de conectividad `trimesh` (no solo el ensamblaje visual conjunto).
* `projects/03-satellite-ground-station/rotor/firmware/rotor_firmware.ino` (v2) — comando `HOME` con secuencia de homing real contra finales de carrera, sustituyendo la asunción de arranque en AZ=0°/EL=0° de la versión anterior (falsa tras cualquier apagado). Parseo de comandos algo más robusto (falla explícitamente en vez de comportamiento indefinido ante formato inesperado). **No se ha podido compilar** en este entorno (el toolchain de Arduino necesita un dominio — `release-assets.githubusercontent.com` — fuera de la configuración de red permitida; se intentó honestamente, con `gcc-avr`/`avr-libc` instalados y una descarga directa de `arduino-cli`, antes de descartarlo). Revisado a mano, pendiente de compilación real antes de flashear.
* `projects/03-satellite-ground-station/rotor/rotctld_bridge.py` — homing automático al conectar con hardware real (bloqueante, no arranca el servidor rotctld hasta calibrar o fallar de forma visible); parseo compatible con el nuevo prefijo `WARN UNHOMED`. **Probado con un puerto serie simulado (mock)**: caso de éxito, caso de timeout, y parseo del nuevo formato — los tres pasan.
* `projects/03-satellite-ground-station/rotor/rotor_design.md` — sección nueva de homing con la justificación de ingeniería, el estado real (qué está resuelto y qué no) y el detalle de qué se ha podido verificar en este entorno y qué no.

Modificado:

* `MASTER_PLAN.md` (Fase C: finales de carrera y homing marcados, con matices), `PROJECT_STATE.md`.

Nota: el usuario preguntó además si, dado que el rotor permite calibrar con precisión el seguimiento, convendría cambiar la antena del Proyecto 03. Respuesta: no, se recomienda mantener la QFH — cambiarla a una antena más pesada (p. ej. Yagi cruzado) invalidaría el dimensionado de motor ya justificado por cálculo en `rotor_design.md` y sería una decisión de arquitectura nueva, no un ajuste. Anotado como nota de contexto en `PROJECT_STATE.md`, sin tocar `qfh_design.md` ni `DECISIONS.md`.

---

## 2026-07-03 (d)

Añadido:

* `projects/02-antenna-design-vna/sim/biquad_24_reflector_nec2.py` — reflector de la biquad modelado como malla NEC2 correcta (grafo de nodos compartidos en cada cruce), corrigiendo el enfoque de hilos largos cruzados que NEC2 había rechazado por geometría inválida en la sesión anterior.
* `sim/biquad_reflector_final.json`, `sim/biquad_reflector_distance_sweep.json` — resultados numéricos: barrido de distancia lazos-reflector (6 puntos) y comprobación de convergencia de malla (3 densidades, 229/512/1067 hilos).
* `assets/biquad_reflector_vswr.png`, `assets/biquad_reflector_pattern.png`, `assets/biquad_reflector_dist_sweep.png`.

Hallazgo documentado (no un cambio de arquitectura, pero sí relevante para la calidad del portfolio): el F/B simulado del diseño final (0.28λ, reflector 85×145mm) es de solo ~4dB, notablemente más bajo que la fama informal de la topología biquad+reflector en la comunidad. Confirmado por convergencia de malla que no es un artefacto de simulación. Se documenta tal cual en `antenna/biquad_design.md`, sin suavizarlo, como pregunta abierta para la medición real.

Modificado:

* `projects/02-antenna-design-vna/antenna/biquad_design.md`, `README.md`, `MASTER_PLAN.md`, `PROJECT_STATE.md`.

Nota: el usuario preguntó (a título informativo, sin presupuesto) qué antena sería mejor para el Proyecto 03 sin restricciones — se respondió Yagi cruzado de polarización circular, aprovechando que el proyecto ya tiene seguimiento activo. No se ha tocado la decisión de arquitectura ya tomada (QFH, ver `DECISIONS.md`); queda anotado como nota de contexto en `PROJECT_STATE.md`, no como cambio de diseño.

---

## 2026-07-03 (c)

Añadido:

* `projects/02-antenna-design-vna/antenna/yagi_mast_mount.scad` — montaje al mástil de la Yagi como pieza separada (abrazadera + placa atornillable), validado geométricamente. Corrige el hueco dejado en la sesión anterior tras descartar una versión fundida con el boom por riesgo estructural.
* `projects/02-antenna-design-vna/antenna/biquad_design.md`, `antenna/biquad_support.scad`, `sim/biquad_24_nec2.py`, `sim/biquad_24_results.json`, `assets/biquad_24_vswr.png`, `assets/biquad_24_pattern.png`, `assets/biquad_support_preview.png` — segunda antena del Proyecto 02: biquad de doble lazo para 2.4GHz, radiador simulado en NEC2 (Zin 53.68+0.08j Ω, VSWR₅₀=1.07, patrón bidireccional confirmado con datos) y soporte 3D validado en el primer intento. Reflector explícitamente no simulado en esta pasada (requiere malla NEC2 con nodos compartidos, deferred).

Modificado:

* `projects/02-antenna-design-vna/README.md`, `MASTER_PLAN.md`, `PROJECT_STATE.md` — estado de ambas antenas del Proyecto 02 actualizado.

---

## 2026-07-03 (b)

Añadido:

* `projects/02-antenna-design-vna/antenna/yagi_design.md` — diseño y simulación NEC2 real (PyNEC) de una Yagi-Uda de 3 elementos para 868MHz: validación del motor contra un dipolo de referencia, ajuste de resonancia por simulación, barrido paramétrico de separación entre elementos con datos de trade-off, diseño final justificado con limitaciones explícitas.
* `projects/02-antenna-design-vna/antenna/yagi_support.scad` — soporte 3D paramétrico (boom + 3 soportes de elemento, pieza única), validado geométricamente con OpenSCAD + comprobación de conectividad de malla (`trimesh`). Se detectó y corrigió un fallo real de piezas desconectadas en la primera versión.
* `projects/02-antenna-design-vna/sim/yagi_868_nec2.py`, `sim/yagi_868_final_results.json`, `sim/spacing_sweep_results.json` — script y resultados numéricos completos de la simulación.
* `projects/02-antenna-design-vna/assets/yagi_868_vswr.png`, `assets/yagi_868_pattern.png`, `assets/yagi_868_spacing_tradeoff.png`, `assets/yagi_support_preview.png` — gráficas y render generados a partir de los datos reales de simulación.

Modificado:

* `projects/02-antenna-design-vna/README.md` — de "no iniciado" a Yagi diseñada, simulada y con soporte 3D validado.
* `MASTER_PLAN.md` — Proyecto 02: investigación, diseño de la Yagi y estado de fabricación (modelo listo, impresión física pendiente de hardware) actualizados.
* `PROJECT_STATE.md` — sesión, estado del Proyecto 02 y próxima tarea actualizados.

Nota de alcance: esta sesión deja el Proyecto 02 en el mismo punto que el Proyecto 03 — diseño y simulación completos, fabricación y medición real pendientes de hardware. Se recomienda una pausa aquí antes de seguir generando más diseño sin fabricar (ver "Próxima tarea" en `PROJECT_STATE.md`).

---

## 2026-07-03 (a)

Añadido:

* `projects/03-satellite-ground-station/docs/tle_update.md` — metodología de actualización automática de TLE en Gpredict para el Proyecto 03 (Fase B): fuentes CelesTrak (consultas dinámicas `gp.php` por catálogo NORAD, ya que el formato `.txt` estático fue deprecado), frecuencia de auto-actualización recomendada, y justificación de por qué se usa el mecanismo nativo de Gpredict en vez de un script propio.
* `CHANGELOG.md` — este documento, referenciado en `CLAUDE.md` pero ausente hasta ahora.

Modificado:

* `projects/03-satellite-ground-station/README.md` — enlazado el nuevo `docs/tle_update.md`; checklist de resultados actualizado (punto de metodología TLE marcado como hecho, configuración real en Gpredict del usuario queda pendiente).
* `MASTER_PLAN.md` — Fase B del Proyecto 03 marcada con el primer punto (automatización de TLE) resuelto a nivel de metodología/documentación; los tres puntos restantes de Fase B siguen bloqueados por hardware.
* `PROJECT_STATE.md` — estado del Proyecto 03 y "Próxima tarea" actualizados en consecuencia.

Sin cambios de arquitectura en esta sesión (no se ha tocado `DECISIONS.md`): esta tarea es una implementación directa de la decisión de arquitectura ya confirmada el 2026-07-02 (Gpredict como motor de predicción orbital), no una decisión nueva.

---

## 2026-07-02

Añadido:

* Ninguna decisión técnica nueva sobre diseño; sesión de sincronización de documentación.

Modificado:

* `PROJECT_STATE.md`, `MASTER_PLAN.md`, `DECISIONS.md` — sincronizados con el estado real del repositorio. Fase A del Proyecto 03 marcada como completa (ya estaba hecha, no reflejada en el checklist). Detectado y luego resuelto (con confirmación del usuario) un conflicto entre la Fase B de `MASTER_PLAN.md` (que pedía reimplementar TLE/Azimuth/Elevation/Doppler propios) y la decisión ya documentada en `rotor_design.md` de delegar esa parte en Gpredict. Se confirma Gpredict como motor de predicción orbital; Fase B reescrita como fase de integración y validación.

---

## 2026-10-10

Añadido:

* `docs/roadmap.md`, `projects/03-satellite-ground-station/docs/rotctld_protocol_notes.md`.
* `LICENSE` (MIT), `README.en.md`, `.github/workflows/ci.yml`.
* README completo del Proyecto 04; documentación ampliada del Proyecto 01.

Modificado:

* `docs/` (index.html, styles.css, script.js) rediseñada: gris oscuro, Inter, acento verde, casos de estudio, visuales RF.
* `README.md` raíz reescrito; `PROJECT_STATE.md` actualizado.

Decisiones: ninguna arquitectónica nueva.

---

*(Sesiones anteriores a 2026-07-02 no registradas retroactivamente — el repositorio ya contenía el trabajo de diseño de los 4 proyectos, pero no existía este CHANGELOG en ese momento.)*

---

## 2026-10-10 (b)

Añadido: `projects/02-antenna-design-vna/sim/helix_24_tapered_nec2.py` + `helix_24_tapered_final.json` (primera vuelta ahusada; convergencia de malla comprobada).

Modificado: `antenna/helix_design.md` (sección "Segundo intento"). Resultado: Zin no converge con el mallado → no se declara adaptación; ganancia sí converge (uniforme ≈12.5–12.7 dBi, ahusada ≈14.0–14.2 dBi). Adaptación pendiente de NanoVNA.

---

## 2026-10-10 (c)

Añadido: `projects/03-satellite-ground-station/rotor/tests/test_rotctld_bridge.py` (11 tests sin hardware: parseo, comandos serie simulados, homing, servidor TCP), job `project-03-bridge-tests` en `.github/workflows/ci.yml` (el fichero se regenera: no estaba en la carpeta de salida).

Modificado: `rotctld_bridge.py` ahora cierra la sesión con `q` (antes respondía `RPRT -1`).

---

## 2026-10-10 (d)

Añadido: `projects/04-alpine-mesh-tracking/src/link_budget.py`, `tests/test_link_budget.py` (9 tests), `assets/link_budget.png`; sección "Presupuesto de enlace" en su README; job `project-04-link-budget` en CI. Resultados teóricos (modelo), no mediciones.

---

## 2026-10-10 (e) — auditoría en bucle

Corregido:

* `projects/02-antenna-design-vna/antenna/yagi_support.scad`: el boom llevaba una cavidad interna totalmente cerrada (193×9×8 mm, más 3 microhuecos); en FDM no aporta nada (el aligerado lo da el infill) y deja un vacío sellado. Ahora es macizo: 1 cuerpo, sin huecos (comprobado con OpenSCAD + trimesh). Los 9 SCAD son estancos (watertight); `qfh_support.scad` genera 23 cuerpos por diseño (piezas separadas para imprimir).
* Biquad con reflector: ganancia 8.17 dBi / F/B 3.96 dB venían de la malla gruesa (229 hilos); el diseño final (512 hilos) da 8.07 dBi / 4.01 dB (recalculado). Corregido en `biquad_design.md`, README del Proyecto 02, web y `.ai/PROJECT_STATE.md`.
* 15 enlaces relativos rotos arreglados (`../sim/…`, `../README.md`); copiados desde GitHub los ficheros QFH que faltaban; documentos de gestión reubicados en `.ai/`; web: sección de equipo ya no afirma equipo no adquirido; desbordamiento horizontal del filmstrip corregido.

---

## 2026-12-19

Modificado: nombre del repositorio normalizado a `Telecom-portfolio` (mayúscula) en badges y URLs de GitHub Pages de `README.md`, `README.en.md`, `docs/README.md` y `docs/index.html`, siguiendo las correcciones hechas en el repositorio (commits del 14-oct y 17-dic).

---

## 2026-12-20

Correcciones de auditoría:

* `.gitignore`: eliminado `./ai` (ignoraba `.ai/` con PROJECT_STATE, MASTER_PLAN, DECISIONS, CLAUDE).
* `.github/workflows/ci.yml`: ramas cambiadas de `main` a `master` (coincidir con default branch local).
* `PROJECT_STATE.md`: corregidas 3 referencias a CHANGELOG.md "no existe" (sí existe desde 2026-10-10).
* `projects/02/README.md`: "Helicoidal: sin empezar" → "simulada en PyNEC".

Nuevo modulo:

* `projects/03/rotor/kinematics.py`: cinematica del rotor — calculo de pasos entre posiciones Az/El, duracion estimada, camino mas corto en AZ, validacion (25 tests OK).
* `projects/03/rotor/tests/test_kinematics.py`.

## 2026-12-20 (b)

Nuevo modulo:

* `projects/01/sdr-fundamentals/src/waterfall.py`: visualizacion tiempo-frecuencia con PSD de Welch, colormap configurable, rango dinamico (13 tests OK).
* `projects/01/sdr-fundamentals/tests/test_waterfall.py`.
* `projects/01/sdr-fundamentals/src/adsb_map.py`: mapa ADS-B con matplotlib (estilos default/satellite/terrain) + folium (HTML interactivo con popups) (14 tests OK).
* `projects/01/sdr-fundamentals/tests/test_adsb_map.py`.
* `projects/01/sdr-fundamentals/src/adsb_stats.py`: analisis de logs ADS-B — distribuciones alt/rango/cuadrante, top aeronaves, HTML/PNG (15 tests OK).
* `projects/01/sdr-fundamentals/tests/test_adsb_stats.py`.

---

## 2026-12-21

Nuevo archivo:

* `projects/01-sdr-fundamentals/docs/technical_memo.md` — memoria técnica completa del Proyecto 01 con:
  - Fundamentos teóricos: SDR (RTL-SDR Blog v3), ADS-B (protocolo Mode S Extended Squitter, DF-17, GMSK), método de Welch para PSD, geometría esférica (Haversine + bearing), horizonte radioeléctrico, waterfall (espectrograma).
  - Arquitectura del sistema: diagrama de bloques, pipeline de datos, diseño modular de 6 componentes.
  - Hardware: antena ground-plane λ/4 para 1090 MHz (cálculos de longitud, ganancia, patrón de radiación), especificaciones RTL-SDR, dump1090.
  - Software: especificaciones detalladas de cada módulo (parámetros, validación).
  - Resultados demo: espectro PSD, cobertura polar, waterfall, mapa ADS-B, estadísticas.
  - Conclusiones: logros (100 tests, pipeline completo), limitaciones (8-bit, sin hardware), lecciones.
  - Trabajo futuro: hardware pendiente, mejoras de software, calibración, filtros adaptativos.
  - Referencias bibliográficas (8 fuentes académicas/técnicas).

Modificado:

* `projects/01-sdr-fundamentals/README.md` — enlace a memoria técnica, checklist documentación marcada.
* `.ai/MASTER_PLAN.md` — Proyecto 01 documentación marcada como completada.
* `.ai/PROJECT_STATE.md` — estado del Proyecto 01 actualizado, "pendiente: documentación" eliminado.
* `CHANGELOG.md` — entrada de 2026-12-21 añadida.

Inicializacion:

* Repositorio no era Git — creado, commit inicial de todo el contenido.
* Tests: rotctld_bridge 11/11 OK, link_budget 9/9 OK.
* Funciones core verificadas: spectrum_analyzer (PSD), adsb_logger (Haversine, bearing), coverage_plot (radio_horizon), link_budget (FSPL, sensibilidad, knife-edge, Fresnel, horizon, max_range).
