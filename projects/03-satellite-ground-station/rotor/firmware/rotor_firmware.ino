/*
 * rotor_firmware.ino  (REVISION 2)
 * Firmware de control de dos motores 28BYJ-48 (azimut + elevación)
 * vía driver ULN2003, recibiendo comandos por puerto serie desde
 * rotctld_bridge.py.
 *
 * Proyecto 03 - Estación terrena de satélites
 * Portfolio de Ingeniería de Telecomunicaciones
 *
 * NOVEDAD DE ESTA REVISIÓN: homing real por finales de carrera
 * (microswitch). La revisión anterior asumía que el rotor arrancaba
 * siempre en AZ=0°/EL=0°, lo cual es falso tras cualquier apagado o
 * reset -- un rotor "profesional" no puede asumir su posición, tiene
 * que calibrarla contra una referencia física. Ver rotor_design.md,
 * sección "Homing y finales de carrera", y MASTER_PLAN.md Fase C
 * (este punto ya estaba listado ahí como pendiente).
 *
 * ⚠️ NOTA DE VERIFICACIÓN: este firmware NO se ha podido compilar en
 * el entorno de esta sesión (el toolchain de Arduino requiere
 * descargar el core AVR desde un dominio -- release-assets.githubusercontent.com --
 * que la configuración de red de este entorno no permite; se
 * intentó honestamente antes de descartarlo, no se asumió sin
 * comprobar). Revisado a mano con cuidado, pero **compilar con el
 * IDE/arduino-cli real antes de flashear** es un paso obligatorio,
 * no opcional, antes de considerar este firmware terminado.
 *
 * Protocolo serie (texto, 115200 baud, terminado en '\n'):
 *   Comando entrante:  "AZ:<grados> EL:<grados>\n"   ej. "AZ:135.50 EL:42.00"
 *   Respuesta:         "OK AZ:<grados> EL:<grados>\n" cuando alcanza el objetivo
 *                       "WARN UNHOMED ..." antepuesto si aún no se ha homado
 *   Consulta:          "POS?\n" -> "AZ:<grados> EL:<grados>\n"
 *   Homing (NUEVO):    "HOME\n" -> "HOMING\n" y al terminar "HOMED AZ:0.00 EL:0.00\n"
 *                       o "ERR HOMING_TIMEOUT AZ\n" / "...EL\n" si no encuentra el switch
 *
 * Requiere la librería Stepper (incluida en el IDE de Arduino).
 */

#include <Stepper.h>

// --- Calibración geométrica (ver rotor_design.md para la justificación) ---
// IMPORTANTE: la libreria Stepper.h estandar de Arduino, con el
// constructor de 4 pines usado abajo, ejecuta secuencia de PASO
// COMPLETO (4 estados), no medio paso. Usar aqui el numero de medio
// paso (8152) haria que el motor girase el doble del angulo pedido en
// cada movimiento -- error de calibracion real, ya corregido.
const int STEPS_PER_OUTPUT_REV = 4076; // paso completo, calculado a partir de
                                        // la relación de reducción real 63.684:1
const float DEG_PER_STEP = 360.0 / STEPS_PER_OUTPUT_REV; // ~0.088 grados/paso

// --- Pines (ajustar según tu cableado real de los dos ULN2003) ---
// Motor de azimut
#define AZ_IN1 8
#define AZ_IN2 9
#define AZ_IN3 10
#define AZ_IN4 11
// Motor de elevación
#define EL_IN1 4
#define EL_IN2 5
#define EL_IN3 6
#define EL_IN4 7

// Finales de carrera (NUEVO) -- microswitch a GND, INPUT_PULLUP,
// activo en LOW. Pines libres en un Arduino Uno/Nano típico (no
// chocan con los 8 pines ya usados por los dos ULN2003).
#define AZ_LIMIT_PIN 2
#define EL_LIMIT_PIN 3

Stepper azMotor(STEPS_PER_OUTPUT_REV, AZ_IN1, AZ_IN3, AZ_IN2, AZ_IN4);
Stepper elMotor(STEPS_PER_OUTPUT_REV, EL_IN1, EL_IN3, EL_IN2, EL_IN4);

const int NORMAL_SPEED_RPM = 10;  // RPM de operación normal, conservador para no perder pasos
const int HOMING_SPEED_RPM = 5;   // más lento durante el homing: prioriza no pasarse del
                                    // switch sobre velocidad, coherente con que el homing
                                    // se hace una vez al encender, no en cada movimiento

float currentAz = 0.0;
float currentEl = 0.0;
bool homed = false;  // NUEVO: hasta que se ejecute HOME, la posición es
                       // relativa al estado de encendido, no una referencia
                       // física real -- y se avisa de ello en cada respuesta.

const float EL_MIN = 0.0;
const float EL_MAX = 90.0;
// Límite mecánico de azimut para evitar que el cableado se retuerza
// indefinidamente (sin anillo colector / slip ring):
const float AZ_MIN = 0.0;
const float AZ_MAX = 360.0;

// Límites de seguridad del homing: cuántos pasos como máximo se
// intentan antes de declarar fallo (switch no encontrado / no
// conectado / roto). Con margen sobre el recorrido máximo real de
// cada eje para tolerar que el switch no esté exactamente en el
// límite mecánico.
const long AZ_HOMING_MAX_STEPS = (long)(STEPS_PER_OUTPUT_REV * 1.1);       // ~360° + 10%
const long EL_HOMING_MAX_STEPS = (long)(STEPS_PER_OUTPUT_REV * 90.0 / 360.0 * 2.0); // 2x el recorrido de 90°

void moveAxis(Stepper &motor, float &current, float target, float axisMin, float axisMax) {
    target = constrain(target, axisMin, axisMax);
    float delta = target - current;
    long steps = round(delta / DEG_PER_STEP);
    if (steps != 0) {
        motor.step(steps);
        current += steps * DEG_PER_STEP;
    }
}

// Homing de un eje contra su final de carrera.
// direction: +1 o -1, sentido de giro (en pasos) hacia el switch.
//   ⚠️ El signo correcto depende del cableado real del motor y de
//   dónde se monte físicamente el switch -- no se puede verificar sin
//   hardware. Si el eje se aleja del switch en vez de acercarse,
//   invertir este signo es la primera cosa a probar.
// Devuelve true si homó correctamente, false si se agotó el límite de
// pasos de seguridad (switch no encontrado).
bool homeAxis(Stepper &motor, float &current, int limitPin, int direction,
              long maxSteps, const char *axisName) {
    motor.setSpeed(HOMING_SPEED_RPM);

    // Si el switch ya está pulsado al empezar (el eje se quedó justo
    // sobre la referencia), retroceder primero para no dar un falso
    // positivo inmediato sin haber buscado el límite de verdad.
    long backoffSteps = 0;
    while (digitalRead(limitPin) == LOW && backoffSteps < maxSteps) {
        motor.step(-direction);
        backoffSteps++;
    }

    long steps = 0;
    while (digitalRead(limitPin) == HIGH) {
        motor.step(direction);
        steps++;
        if (steps >= maxSteps) {
            motor.setSpeed(NORMAL_SPEED_RPM);
            Serial.print(F("ERR HOMING_TIMEOUT "));
            Serial.println(axisName);
            return false;
        }
    }

    current = 0.0;
    motor.setSpeed(NORMAL_SPEED_RPM);
    return true;
}

void doHoming() {
    Serial.println(F("HOMING"));
    bool okAz = homeAxis(azMotor, currentAz, AZ_LIMIT_PIN, -1, AZ_HOMING_MAX_STEPS, "AZ");
    bool okEl = homeAxis(elMotor, currentEl, EL_LIMIT_PIN, -1, EL_HOMING_MAX_STEPS, "EL");
    homed = okAz && okEl;
    if (homed) {
        Serial.println(F("HOMED AZ:0.00 EL:0.00"));
    }
    // Si alguno falló, homeAxis() ya imprimió el ERR correspondiente;
    // homed queda en false y las siguientes respuestas seguirán
    // avisando con WARN UNHOMED hasta que se repita HOME con éxito.
}

void setup() {
    Serial.begin(115200);
    pinMode(AZ_LIMIT_PIN, INPUT_PULLUP);
    pinMode(EL_LIMIT_PIN, INPUT_PULLUP);
    azMotor.setSpeed(NORMAL_SPEED_RPM);
    elMotor.setSpeed(NORMAL_SPEED_RPM);
    Serial.println(F("READY rotor_firmware v2 (sin homar -- envia HOME antes de fiarte de la posicion)"));
}

void reportPosition(const char *prefix) {
    if (!homed) {
        Serial.print(F("WARN UNHOMED "));
    }
    Serial.print(prefix);
    Serial.print(F(" AZ:"));
    Serial.print(currentAz, 2);
    Serial.print(F(" EL:"));
    Serial.println(currentEl, 2);
}

void handleCommand(String line) {
    line.trim();

    if (line == "HOME") {
        doHoming();
        return;
    }

    if (line == "POS?") {
        reportPosition("POS");
        return;
    }

    int azIdx = line.indexOf("AZ:");
    int elIdx = line.indexOf("EL:");
    if (azIdx == -1 || elIdx == -1) {
        Serial.println(F("ERR formato esperado: AZ:<num> EL:<num> | HOME | POS?"));
        return;
    }

    int spaceIdx = line.indexOf(' ', azIdx);
    if (spaceIdx == -1) {
        // Formato inesperado (falta el separador entre AZ y EL) -- no
        // asumir nada, avisar en vez de parsear basura silenciosamente.
        Serial.println(F("ERR formato esperado: AZ:<num> EL:<num>"));
        return;
    }

    float targetAz = line.substring(azIdx + 3, spaceIdx).toFloat();
    float targetEl = line.substring(elIdx + 3).toFloat();

    moveAxis(azMotor, currentAz, targetAz, AZ_MIN, AZ_MAX);
    moveAxis(elMotor, currentEl, targetEl, EL_MIN, EL_MAX);

    reportPosition("OK");
}

void loop() {
    if (Serial.available()) {
        String line = Serial.readStringUntil('\n');
        handleCommand(line);
    }
}
