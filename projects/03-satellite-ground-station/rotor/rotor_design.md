# Rotor de seguimiento automático (Az/El) para la estación terrena

## Objetivo

Motorizar el apuntamiento de la antena de la estación (Proyecto 03) en dos ejes — azimut y elevación — para que siga automáticamente el paso de un satélite en vez de apuntar fijo, mejorando la relación señal/ruido durante todo el pase en vez de solo cerca del cénit.

## Por qué importa (y por qué no es solo "un servo que gira")

Un sistema de seguimiento real tiene tres partes que deben funcionar juntas: **predicción orbital** (dónde está el satélite ahora), **cinemática del rotor** (cómo llevar la antena a esa posición) y **protocolo de control** (cómo se comunican el software de predicción y el hardware). La decisión de ingeniería importante aquí es **no reinventar la parte de predicción orbital ni el protocolo de control**: existen herramientas ya establecidas (Gpredict + Hamlib) que hacen ese trabajo de forma robusta desde hace más de 20 años. El valor añadido real del proyecto está en construir el rotor físico y hacerlo hablar el protocolo estándar (`rotctld`) para que se integre con ese ecosistema, en vez de crear un sistema aislado incompatible con todo lo demás.

## Arquitectura

```mermaid
flowchart LR
    A[Gpredict<br/>predicción orbital TLE] -->|protocolo rotctld<br/>TCP :4533| B[rotctld_bridge.py<br/>servidor rotctld propio]
    B -->|serie USB<br/>comandos AZ/EL/HOME| C[ESP32/Arduino<br/>firmware del rotor]
    C -->|PWM/step-dir| D[Motor azimut<br/>28BYJ-48]
    C -->|PWM/step-dir| E[Motor elevación<br/>28BYJ-48]
    C -.->|lectura digital| F[Finales de carrera<br/>AZ + EL]
    D --> G[Antena QFH/turnstile<br/>Proyecto 03]
    E --> G
```

`rotctld_bridge.py` implementa el subconjunto del protocolo de red `rotctld` de Hamlib (comandos `P`/`set_pos` y `p`/`get_pos`, ver [`docs/rotctld_protocol_notes.md`](../docs/rotctld_protocol_notes.md)), así que **Gpredict puede controlar el rotor directamente seleccionando "Hamlib rotctld" como backend**, sin necesidad de escribir ninguna integración a medida en Gpredict.

## Elección de motor y cálculo de resolución angular

Se eligen **motores paso a paso 28BYJ-48 + driver ULN2003** (muy baratos, ~2-3€ el conjunto, ampliamente disponibles) para ambos ejes.

Cálculo de resolución angular real (no el número "de memoria" que circula en tutoriales, sino calculado a partir de la relación de reducción real del engranaje interno):

- Ángulo de paso nativo del motor: $5.625°$
- Relación de reducción interna real: $63.684:1$ (la cifra comercial "1/64" es una aproximación redondeada)
- Pasos completos por vuelta de salida: $\frac{360°}{5.625°} \times 63.684 = 4076$ pasos
- **Resolución angular: $360°/4076 ≈ 0.088°$ por paso**

⚠️ Se usa **paso completo**, no medio paso, porque el firmware usa la librería estándar `Stepper.h` de Arduino con el constructor de 4 pines, que ejecuta una secuencia de paso completo (4 estados). El medio paso (que daría el doble de resolución, ~0.044°) requeriría una secuencia de 8 estados personalizada fuera del alcance de esa librería — no merece la pena la complejidad añadida dado el margen que ya hay respecto al ancho de haz de la antena (ver más abajo).

Esto sigue siendo muchísimo más fino de lo que hace falta: el ancho de haz de las antenas de este portfolio (QFH, Yagi) es de varios grados, así que el cuello de botella de precisión de apuntamiento nunca va a ser el motor — **va a ser el homing** (ver siguiente sección): sin una referencia física, la resolución de 0.088°/paso no vale nada si no se sabe desde qué posición se cuenta.

## Apuntamiento a un satélite concreto por software (sin depender de la GUI de Gpredict)

Gpredict sigue siendo el motor de predicción orbital de este proyecto (decisión de arquitectura confirmada, ver `DECISIONS.md`) — esto **no la reemplaza ni reimplementa SGP4**. Lo que añade [`satellite_tracker.py`](satellite_tracker.py) es un cliente `rotctld` propio, en Python, que calcula la posición Az/El real de un satélite concreto (usando **Skyfield**, la librería estándar de la comunidad de astrodinámica en Python — de nuevo, herramienta ya resuelta, no reinventada) y se la manda directamente al rotor por el mismo protocolo que usaría Gpredict.

**Por qué merece la pena además de Gpredict**: permite apuntar el rotor a un satélite concreto desde la línea de comandos o desde otro script — útil para automatizar una captura completa (lanzar el tracker + `noaa-apt`/SatDump a la hora exacta de un pase, sin intervención manual), para pruebas de banco sin abrir ninguna GUI, o simplemente como una segunda vía de control que habla el mismo protocolo estándar.

### Funcionalidad

- Sigue un satélite concreto en tiempo real, mandando `P <az> <el>` al `rotctld_bridge.py` cada pocos segundos (parámetro `--interval`) mientras esté por encima de una elevación mínima configurable, y se detiene solo al terminar el pase.
- Modo `--predict-next-pass`: calcula AOS/culminación/LOS del próximo pase visible sin mover el rotor, usando `sat.find_events()` de Skyfield (de nuevo, funcionalidad ya resuelta por la librería, no cálculo propio).
- Modo `--dry-run`: calcula y muestra Az/El sin conectar a ningún rotor — útil para verificar la predicción antes de fiarle el hardware.
- Avisa explícitamente si el TLE cargado tiene más de 5 días de antigüedad respecto al momento de ejecución (la precisión de SGP4 se degrada con el tiempo — ver `docs/tle_update.md`), en vez de dar una posición silenciosamente imprecisa.

### Verificación hecha en esta sesión

1. **Validación del cálculo orbital**: contra el TLE de referencia oficial de la propia documentación de Skyfield (fijo y reproducible, no una descarga en vivo) — comprobado que la posición en el instante del epoch da valores físicamente válidos (elevación en [-90°,90°], azimut en [0°,360°), distancia positiva), y que la trayectoria en una ventana de ±5 minutos alrededor del epoch es continua y suave (sin saltos): salto máximo de elevación de 0.82°/30s, coherente con el movimiento real de un satélite LEO, no un error de cálculo.
2. **Prueba de integración end-to-end real**: se ha lanzado `rotctld_bridge.py --demo` como servidor TCP de verdad (no solo pruebas unitarias) y `satellite_tracker.py` se ha conectado a él como cliente `rotctld` real, mandando comandos `P` y recibiendo `RPRT 0` — confirma que la tubería completa (cálculo orbital → cliente TCP → protocolo rotctld → puente) funciona de extremo a extremo, aunque sea contra el rotor simulado.
3. **Prueba con datos reales**: TLE real de NOAA 19 obtenido de CelesTrak (~76 días de antigüedad en el momento de la prueba — el propio aviso de antigüedad del script lo detectó correctamente) y una ubicación real, con `--predict-next-pass`: los pases predichos (AOS/culminación/LOS, azimuts y elevaciones máximas de 10°-54° a lo largo de varios pases) son físicamente coherentes con el comportamiento real de un satélite en órbita heliosíncrona — no se han inventado estos números, son la salida real de Skyfield para esos datos de entrada.

### Limitaciones honestas

- No sustituye una prueba con hardware real: todo lo anterior verifica la lógica de software (orbital + protocolo), no el error angular real del rotor físico ni la latencia de un Arduino real respondiendo a estos comandos.
- El TLE de NOAA 19 usado en las pruebas está desactualizado (ver aviso automático del propio script) — antes de un pase real hay que obtener uno fresco.
- `--interval` de pocos segundos asume que el enlace serie del Arduino responde con la latencia suficiente; no se ha medido esa latencia con hardware real todavía.

## Homing y finales de carrera

**Por qué esto no es opcional en un rotor real (y por qué la revisión anterior de este documento estaba incompleta)**: el firmware original asumía que el rotor arrancaba siempre en AZ=0°/EL=0°. Eso es válido exactamente una vez — la primera vez que se enciende, si además alguien lo colocó a mano en esa posición exacta. Tras cualquier apagado, reset, o simplemente empujar la antena sin querer, esa asunción es falsa, y un motor paso a paso en lazo abierto (sin realimentación) no tiene ninguna forma de saberlo por sí mismo. Un sistema que se autodenomine "profesional" no puede basar el seguimiento de un pase real en una posición que nadie ha verificado.

**Solución implementada**: finales de carrera (microswitch) en cada eje, con una secuencia de homing en el firmware:

1. Al recibir el comando `HOME` (nuevo en esta revisión, ver [`firmware/rotor_firmware.ino`](firmware/rotor_firmware.ino)), cada eje gira lentamente (velocidad reducida respecto a la operación normal, para no pasarse del switch) hacia su referencia física.
2. Si el switch ya estaba pulsado al empezar (el eje se quedó justo sobre la referencia), se retrocede primero para no dar un falso positivo sin haber buscado el límite de verdad.
3. Al activarse el switch, la posición de ese eje se pone a 0.00° — **esa es la única fuente de verdad real de posición de todo el sistema**, no el conteo de pasos desde el encendido.
4. Si no se encuentra el switch dentro de un número máximo de pasos de seguridad (proporcional al recorrido máximo del eje, con margen), el firmware reporta `ERR HOMING_TIMEOUT <eje>` en vez de asumir una posición — falla de forma visible, no en silencio.

`rotctld_bridge.py` dispara el homing automáticamente al conectar con hardware real (parámetro `home_on_start`, activado por defecto) y **bloquea el arranque del servidor rotctld hasta que termina**: no tiene sentido que Gpredict empiece a mandar posiciones a un rotor que todavía no sabe dónde está. Si el homing falla, el puente avisa claramente por consola y sigue funcionando (para poder depurar por serie) pero marcando internamente `homed=False`; el firmware, a su vez, antepone `WARN UNHOMED` a cada respuesta mientras esa condición se mantenga, así que un operador que mire los logs no puede pasarlo por alto fácilmente.

### Estado real de esta pieza (honestidad sobre lo que falta)

- **Azimut: resuelto por completo**, mecánica incluida. El soporte del microswitch está en la base fija (`azimuth_base()`, no gira) y el taco que lo acciona está en el plato giratorio (`turntable()`), en la posición que define AZ=0°. Ver [`rotor_mount.scad`](rotor_mount.scad).
- **Elevación: resuelta la pieza que faltaba.** El soporte del microswitch está en la horquilla (`elevation_fork()`); el taco que lo acciona vive ahora en [`elevation_antenna_mount.scad`](elevation_antenna_mount.scad) — el acoplador eje-mástil que también sirve para montar la antena QFH sobre el eje del motor de elevación. Es una **pieza independiente** (no fundida con `rotor_mount.scad`), a propósito: su posición axial exacta sobre el eje del motor depende de cuánto sobresale realmente el eje del 28BYJ-48 más allá de `elevation_motor_bracket()`, dato no verificado contra el motor físico. En vez de asumir una cifra no comprobada, se monta a presión y se calibra en campo (aflojar el tornillo prisionero, girar hasta que el taco presione el switch con el rotor en EL=0 real, apretar). No es una chapuza: es el mismo principio que un acoplador de eje comercial.
- El firmware asociado (`rotor_firmware.ino` v2) ya implementa el homing de **ambos** ejes de forma simétrica (mismo código, distinto pin) — con esta pieza montada y calibrada en campo, el homing de elevación queda operativo sin tocar el firmware.
- **El sentido de giro de homing (`direction = -1` en ambos ejes) es una convención de partida, no verificada.** Depende del cableado real del motor y de en qué lado se monte el switch; si el eje se aleja del switch en vez de acercarse, invertir el signo es la primera comprobación a hacer con hardware real.
- **El footprint del microswitch modelado (20×6×10mm, tornillos M2 a 15.5mm) es una medida genérica, no verificada contra el componente real** — mismo tipo de limitación ya documentada para el conector SMA en otras piezas del portfolio; confirmar antes de imprimir.
- **`shaft_bore_len` (16mm) en `elevation_antenna_mount.scad` es una suposición razonable sobre cuánto sobresale el eje del 28BYJ-48, no verificada** contra el motor físico (varía entre fabricantes). Ajustar/recortar antes de la impresión final si no coincide.
- **`mast_od` (25mm) debe coincidir entre `elevation_antenna_mount.scad` y `antenna/qfh_support.scad`** — son parámetros independientes en cada fichero (no hay un `include` compartido todavía); si cambia el mástil real, actualizar los dos.

### Verificación hecha en esta sesión (sin hardware, pero sin fabricar el resultado)

- **Geometría**: las 4 piezas del rotor (`azimuth_base`, `turntable`, `elevation_fork`, `elevation_motor_bracket`) y ahora también `elevation_antenna_mount` se han renderizado a STL con OpenSCAD y se ha comprobado su conectividad real con `trimesh`, no solo que "compile sin error". Esto encontró **dos fallos reales, nunca detectados antes de esta sesión**: (1) los dos brazos de `elevation_fork()` no estaban conectados entre sí (habrían impreso como 2 piezas sueltas); (2) en `elevation_antenna_mount.scad`, el hub del eje y el zócalo del mástil resultaron estar ambos huecos justo en el punto donde sus ejes se cruzan (el taladro del eje y el taladro del mástil coinciden exactamente ahí), así que un primer diseño con "unión por solape de cajas delimitadoras" en realidad no tocaba ningún material sólido — corregido con una pieza de unión explícita, y **verificado que esa misma pieza de unión no tocaba tampoco la pared real del tubo del mástil en un primer intento** (se quedaba dentro de su hueco interior), señal de que las intuiciones geométricas rápidas fallan más de lo que parece y de por qué merece la pena verificar siempre con STL+conectividad real, no solo revisar el código a ojo. Todas las piezas, tras corregir, dan 1 único componente de volumen positivo.
- **Firmware**: no ha sido posible compilarlo en este entorno (el toolchain de Arduino necesita descargar el core AVR desde un dominio no permitido por la configuración de red de este entorno — se intentó honestamente, no se asumió sin comprobar, ver notas en el propio `.ino`). Revisado a mano con cuidado; **queda pendiente compilarlo con el IDE/`arduino-cli` real antes de flashear**, paso obligatorio no opcional.
- **Lógica de homing del puente** (`rotctld_bridge.py`): probada con un puerto serie simulado (mock) cubriendo el caso de éxito, el caso de timeout, y el parseo del nuevo formato de respuesta con el prefijo `WARN UNHOMED` — los tres casos pasan. Esto no sustituye la prueba con hardware real, pero verifica que la máquina de estados en Python hace lo que se pretende antes de conectarla a un Arduino de verdad.

## Limitación importante: par motor

El 28BYJ-48 tiene un par de sujeción modesto (~34 mN·m). Es suficiente para una antena ligera impresa en 3D (QFH/turnstile del Proyecto 03, unos 100-200 g), **pero no para la antena direccional de 600$** si esta resulta ser grande/pesada — esa antena, si se motoriza en el futuro, necesitará motores NEMA17 + driver A4988/DRV8825 (~10-15€ el conjunto), no este rotor barato. Este diseño se limita explícitamente al caso de uso "antena ligera de estación de satélites".

*(Nota relacionada, discutida con el usuario a título informativo: si el objetivo fuera maximizar ganancia sin límite de presupuesto y aceptando rediseñar el rotor para más par, un Yagi cruzado de polarización circular daría más SNR que la QFH precisamente porque este rotor ya existe y funciona — pero eso es una antena más pesada, y cambiar de antena implicaría rediseñar toda esta cadena de par/motor, no es un simple cambio de pieza. Ver `PROJECT_STATE.md` para la nota completa. La decisión de arquitectura vigente sigue siendo QFH + este rotor ligero.)*

## Piezas mecánicas

Ver [`rotor_mount.scad`](rotor_mount.scad): base giratoria de azimut (plato + eje + soporte de microswitch de home), horquilla de elevación (ahora con base de unión entre brazos + soporte de microswitch de home), diseño paramétrico para poder ajustar según el motor y el microswitch exactos que consigas. Ver también [`elevation_antenna_mount.scad`](elevation_antenna_mount.scad): acoplador eje-mástil que monta la antena sobre el eje de elevación y porta el taco de homing correspondiente (pieza independiente, calibrada en campo — ver sección de Homing). Validado geométricamente (ver sección de Homing arriba).

<img src="elevation_antenna_mount_preview.png" width="450" alt="Render del acoplador eje-mástil de la antena">

## Estado

🟡 Diseño, cálculos y geometría de fabricación completos y **validados geométricamente** (no solo descritos) para ambos ejes, incluido el homing completo de azimut y elevación (mecánica). Firmware v2 con homing implementado, revisado a mano, pendiente de compilación real (no fue posible en este entorno) y de todas las pruebas que solo el hardware físico puede dar: impresión, montaje, calibración en campo del acoplador de elevación, y prueba con Gpredict real.
