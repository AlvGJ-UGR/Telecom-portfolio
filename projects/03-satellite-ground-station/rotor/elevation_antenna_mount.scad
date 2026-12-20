// ============================================================
// Soporte de antena sobre el eje de elevación (acoplador eje-mástil)
// Proyecto 03 - Estación terrena de satélites
//
// Pieza que faltaba para poder montar la antena QFH sobre el rotor:
// un acoplador que agarra el eje D-shaft de 5mm del motor de elevación
// por un lado, y el mástil de la QFH (tubo de 25mm OD, mismo valor que
// mast_od en antenna/qfh_support.scad -- si cambias uno, cambia el otro)
// por el otro, en perpendicular. Incluye tambien el taco que acciona el
// microswitch de home de elevacion (ver rotor/rotor_mount.scad,
// elevation_fork(), soporte ya resuelto, taco pendiente hasta esta pieza).
//
// DECISION DE DISEÑO IMPORTANTE: esta pieza NO se posiciona con
// coordenadas fijas dentro del ensamblaje de rotor_mount.scad, a
// diferencia de las demas piezas del rotor. Motivo: su posicion axial
// exacta sobre el eje del motor depende de cuanto sobresale realmente
// el eje del 28BYJ-48 mas alla de elevation_motor_bracket(), dato que
// no se ha verificado contra el motor fisico (los datasheets genericos
// dan valores de ~8-10mm pero varian entre fabricantes). En vez de
// modelar una posicion exacta con un supuesto no verificado, esta
// pieza es un acoplador de eje independiente: se monta a presion sobre
// el eje real y se fija con el tornillo prisionero, ajustando tanto la
// posicion axial como el angulo de forma manual durante el montaje.
// Esto no es una chapuza -- es el mismo principio que un acoplador de
// eje comercial: la calibracion fina se hace en campo, no en el CAD.
//
// Uso: abrir en OpenSCAD, ajustar shaft_d/mast_od a tu motor y mastil
// reales si difieren, exportar a STL.
// ============================================================

// --- Parámetros del eje del motor (ver rotor_design.md) ---
shaft_d        = 5;      // diámetro del eje D-shaft del 28BYJ-48 [mm]
shaft_bore_d   = shaft_d + 0.6; // hueco con holgura para insertar el eje [mm]
shaft_bore_len = 16;     // profundidad del hueco del eje en el cubo [mm]

// --- Parámetros del mástil de la antena (⚠️ debe coincidir con
//     mast_od en antenna/qfh_support.scad -- si cambias uno, cambia el otro) ---
mast_od        = 25;     // diámetro exterior del mástil (tubo PVC) [mm]
mast_bore_d    = mast_od + 0.6;
mast_socket_len = 35;    // profundidad del hueco del mástil [mm]

hub_wall       = 4.5;    // grosor de pared alrededor de cada hueco [mm]
set_screw_d    = 3.2;    // diametro de agujero para tornillo prisionero M3 (paso libre) [mm]

// Taco de homing de elevación (debe coincidir en tamaño con el
// microswitch modelado en rotor_mount.scad, aunque su POSICION angular
// final se ajusta en campo -- ver nota de diseño arriba)
striker_len    = 18;    // cuanto sobresale el taco desde el cubo del eje [mm]
striker_w      = 6;
striker_h      = 4;

$fn = 48;

hub_d = shaft_d + 2*hub_wall; // ~14mm

module shaft_hub() {
    difference() {
        cylinder(d = hub_d, h = shaft_bore_len);
        translate([0,0,-1])
            cylinder(d = shaft_bore_d, h = shaft_bore_len + 2);
        // tornillo prisionero M3, radial, hasta el centro del eje --
        // alinear con la cara plana ("D") del eje durante el montaje
        // para un agarre mejor que solo contra el redondo
        translate([0, 0, shaft_bore_len/2])
            rotate([90, 0, 0])
            cylinder(d = set_screw_d, h = hub_d, center = true);
    }
}

module mast_socket() {
    mast_hub_d = mast_od + 2*hub_wall;
    difference() {
        union() {
            cylinder(d = mast_hub_d, h = mast_socket_len);
        }
        translate([0,0,-1])
            cylinder(d = mast_bore_d, h = mast_socket_len + 2);
        // corte para apriete a presion del mastil (igual que
        // yagi_mast_mount.scad / qfh_support.scad::mast_clamp())
        translate([-1, -(mast_bore_d/2 + 2), mast_socket_len/2 - 5])
            cube([2, mast_bore_d/2 + 4, 10]);
        // tornillo prisionero adicional
        translate([0, 0, mast_socket_len * 0.7])
            rotate([90, 0, 0])
            cylinder(d = set_screw_d, h = mast_hub_d, center = true);
    }
}

module homing_striker() {
    // Taco de homing, en el mismo plano que la ranura de apriete del
    // mastil por defecto (angulo 0); el montaje real puede requerir
    // girar toda la pieza sobre el eje para que el taco alcance el
    // switch en la posicion EL=0 real -- eso se hace aflojando el
    // tornillo prisionero del eje y girando, no reimprimiendo la pieza.
    translate([hub_d/2 - 2, -striker_w/2, shaft_bore_len/2 - striker_h/2])
        cube([striker_len, striker_w, striker_h]);
}

module elevation_antenna_mount() {
    union() {
        shaft_hub();
        homing_striker();
        // El socket del mastil se une en perpendicular al eje del motor,
        // centrado sobre el hub del eje
        translate([0, 0, shaft_bore_len/2])
            rotate([0, 90, 0])
            translate([0, 0, -hub_d/2 - 2])
                mast_socket();
        // Pieza de union solida (sin huecos) entre el hub del eje y el
        // zocalo del mastil. NECESARIA: los ejes de ambos cilindros se
        // cruzan exactamente en su punto mas hueco (el taladro del eje
        // y el taladro del mastil coinciden ahi), asi que sin esta
        // pieza el hub y el zocalo NO se tocan en ningun material
        // solido -- detectado con el mismo procedimiento de validacion
        // (STL + trimesh) que ya encontro el fallo de elevation_fork()
        // en rotor_mount.scad. Un primer intento de esta pieza de
        // union tampoco llegaba a tocar la pared solida del tubo del
        // mastil (se quedaba dentro de su hueco interior) -- corregido
        // extendiendo el bloque hasta alcanzar el radio real de esa
        // pared (entre mast_bore_d/2 y mast_hub_d/2 desde el eje del
        // mastil, no solo hasta el mismo plano).
        translate([2, -4, -6])
            cube([8, 8, 9]);
    }
}

elevation_antenna_mount();

// ============================================================
// Notas de fabricación:
// - Pieza independiente, NO fundida con el resto del rotor (ver nota
//   de diseño al principio del fichero sobre por que no se fija a
//   coordenadas absolutas).
// - Montaje: 1) insertar el eje D-shaft del motor de elevacion en
//   shaft_hub(), alinear el tornillo prisionero con la cara plana del
//   eje y apretar; 2) insertar el mastil de la QFH en mast_socket() y
//   apretar su propio prisionero; 3) con el rotor en la posicion
//   mecanica de EL=0 real (antena apuntando al horizonte), girar todo
//   el conjunto sobre el eje del motor hasta que homing_striker()
//   presione el microswitch de rotor_mount.scad::elevation_fork(), y
//   fijar ahi definitivamente el tornillo prisionero del eje.
// - ⚠️ Todas las medidas de mast_od deben coincidir con las usadas en
//   antenna/qfh_support.scad -- son parametros independientes en cada
//   fichero (no hay un include compartido todavia), asi que si cambias
//   el mastil real hay que actualizar los dos ficheros.
// - ⚠️ shaft_bore_len (16mm) es una suposicion razonable, no verificada
//   contra cuanto sobresale realmente el eje del 28BYJ-48 que compres
//   (varia entre fabricantes, tipicamente 8-10mm de eje util pero no
//   confirmado). Si el eje real es mas corto que shaft_bore_len, recortar
//   la pieza o el hueco antes de imprimir la version final.
// ============================================================
