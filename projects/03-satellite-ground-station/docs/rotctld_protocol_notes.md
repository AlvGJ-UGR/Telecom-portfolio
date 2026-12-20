# Notas del protocolo `rotctld` (Hamlib) y configuración de Gpredict

Gpredict es el único motor de predicción orbital (ver `.ai/DECISIONS.md`). El rotor se integra mediante el protocolo de texto de `rotctld`, implementado por `rotor/rotctld_bridge.py`.

## Arquitectura

```
Gpredict ──TCP :4533──► rotctld_bridge.py ──serie──► firmware (Arduino) ──► steppers
 (TLE, Az/El)           (protocolo Hamlib)           (HOME, AZ:x EL:y)
```

## Comandos que debe atender el puente

| Comando | Significado | Respuesta |
|---|---|---|
| `p` | Leer posición | `<az>\n<el>\n` |
| `P <az> <el>` | Apuntar a Az/El (grados) | `RPRT 0` |
| `S` | Parar | `RPRT 0` |
| `q` | Cerrar conexión | — |

Códigos de error: `RPRT 0` = OK; valores negativos = error (por ejemplo `RPRT -1` argumento inválido). Los comandos y formatos exactos deben contrastarse con la versión de Hamlib instalada; esta nota resume el subconjunto que usa Gpredict.

## Configuración en Gpredict

1. `Edit → Preferences → Interfaces → Rotators → Add new`.
2. Host `localhost`, puerto `4533`.
3. En la ventana de seguimiento: `Antenna Control` → seleccionar el rotor → `Engage`.
4. Elegir el satélite y pulsar `Track`.

Los nombres de menú pueden variar entre versiones de Gpredict; confirmar en la instalación real.

## Prueba sin hardware

```
python3 rotor/rotctld_bridge.py --demo
printf 'P 120.0 35.0\np\n' | nc localhost 4533
```

Esto valida el protocolo, no la mecánica. La verificación del error angular requiere el rotor físico.

## Límites conocidos
- Resolución teórica 0.088°/paso (28BYJ-48); la precisión real depende de holguras y calibración.
- Firmware sin compilar; revisión manual pendiente de verificación en el IDE.
