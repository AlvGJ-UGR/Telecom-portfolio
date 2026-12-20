// ============================================================
// Rotor Az/El de dos ejes para antena ligera de estación de
// satélites (QFH/turnstile, Proyecto 03)
// Motores: 28BYJ-48 + driver ULN2003
//
// REVISION 2: añadidos finales de carrera (limit switches) + puntos
// de referencia de homing en azimut y elevación -- ver rotor_design.md,
// seccion "Homing y finales de carrera", y MASTER_PLAN.md Fase C
// (este punto estaba explicitamente listado como pendiente).
//
// Uso: abrir en OpenSCAD, ajustar motor_shaft_d y demas medidas
// a tu motor real (hay variantes con eje de 5mm "D-shaft" muy
// comunes), exportar a STL.
// ============================================================

// --- Parámetros ajustables ---
motor_body_d      = 28;    // diámetro del cuerpo del 28BYJ-48 [mm]
motor_body_h      = 19;    // altura del cuerpo del motor [mm]
motor_shaft_d     = 5;     // diámetro del eje (tipo "D-shaft") [mm]
motor_mount_holes_spacing = 35; // separación de los tornillos de fijación del 28BYJ-48 [mm]

base_d            = 90;    // diámetro de la base de azimut [mm]
base_h            = 8;     // altura de la base [mm]

turntable_d       = 80;    // diámetro del plato giratorio [mm]
turntable_h       = 6;     // altura del plato giratorio [mm]

fork_height       = 60;    // altura de la horquilla de elevación [mm]
fork_arm_width    = 12;    // ancho de cada brazo de la horquilla [mm]
fork_arm_thick    = 6;     // grosor de cada brazo [mm]

// --- Parámetros de finales de carrera (limit switches) ---
// Footprint genérico de microinterruptor de palanca (tipo Omron V-15/V-156
// o equivalente generico de bajo coste) -- ⚠️ NO VERIFICADO contra el
// microswitch real que compres: confirmar medidas exactas (cuerpo y
// separación de tornillos) antes de imprimir, igual que se hace con el
// footprint del conector SMA en otras piezas de este portfolio.
switch_body_l      = 20;   // largo del cuerpo del microswitch [mm]
switch_body_w      = 6;    // ancho del cuerpo del microswitch [mm]
switch_body_h      = 10;   // alto del cuerpo del microswitch [mm]
switch_hole_spacing = 15.5; // separación entre los 2 tornillos M2 de fijación [mm]
switch_hole_d      = 2.2;  // diámetro de agujero para tornillo M2 (paso libre) [mm]
switch_lever_clear = 3;    // hueco extra sobre el cuerpo para que la palanca se mueva libre [mm]

striker_w          = 6;    // ancho del taco que acciona el microswitch [mm]
striker_len         = 10;  // cuanto sobresale el taco hacia el switch [mm]
striker_h           = 4;   // grosor del taco [mm]

$fn = 64;

module motor_mount_holes() {
    for (a = [45, 135, 225, 315])
        rotate([0,0,a])
            translate([motor_mount_holes_spacing/2, 0, -1])
            cylinder(d = 3.2, h = 20); // tornillos M3
}

module microswitch_mount(base_extra_h = 4) {
    // Placa de montaje para un microswitch generico: base atornillable
    // (2 agujeros M2) + un pequeño reborde guia a los lados del cuerpo
    // (no rodea el switch por completo, para poder insertarlo/retirarlo
    // sin desatornillar la pieza entera).
    plate_w = switch_hole_spacing + 8;
    plate_l = switch_body_l + 6;
    difference() {
        union() {
            cube([plate_l, plate_w, base_extra_h]);
            // rebordes guía laterales (dejan el centro libre para el
            // cuerpo del switch y su tornillo de fijación pasante)
            translate([0, 0, base_extra_h])
                cube([plate_l, 2, switch_body_h/2]);
            translate([0, plate_w - 2, base_extra_h])
                cube([plate_l, 2, switch_body_h/2]);
        }
        for (dx = [(plate_l - switch_hole_spacing)/2, (plate_l + switch_hole_spacing)/2])
            translate([dx, plate_w/2, -1])
                cylinder(d = switch_hole_d, h = base_extra_h + 2);
    }
}

module azimuth_base() {
    difference() {
        union() {
            cylinder(d = base_d, h = base_h);
            // Soporte del microswitch de home de azimut, en el borde de
            // la base (parte FIJA, no gira). El taco que lo acciona va
            // en el plato giratorio (turntable), ver az_home_striker().
            translate([base_d/2 - 4, -(switch_hole_spacing + 8)/2, base_h])
                microswitch_mount();
        }
        // hueco central para el eje del motor de azimut (pasa a traves)
        translate([0,0,-1])
            cylinder(d = motor_shaft_d + 0.6, h = base_h + 2);
        // tornillos de fijacion del motor de azimut (montado por debajo)
        motor_mount_holes();
    }
}

module az_home_striker() {
    // Taco que sobresale del borde INFERIOR del plato giratorio y
    // acciona el microswitch de azimut al pasar por la posición de
    // referencia (az = 0°, alineado con el switch de azimuth_base()).
    // Es el mismo principio que una leva de referencia en cualquier
    // eje motorizado con homing real.
    translate([turntable_d/2 - striker_len, -striker_w/2, -striker_h])
        cube([striker_len + 4, striker_w, striker_h]);
}

module turntable() {
    difference() {
        union() {
            cylinder(d = turntable_d, h = turntable_h);
            az_home_striker();
        }
        translate([0,0,-1])
            cylinder(d = motor_shaft_d + 0.6, h = turntable_h + 2);
    }
}

module elevation_fork() {
    // Dos brazos verticales sobre el plato giratorio, sujetando el
    // motor de elevacion entre ellos (a modo de horquilla), unidos por
    // una base comun para que sea UNA sola pieza imprimible.
    //
    // ⚠️ CORRECCION (esta revision): en la version anterior de este
    // fichero, los dos brazos NO estaban conectados entre si (solo
    // tocaban el turntable por separado) -- validado con render STL +
    // comprobacion de conectividad real (trimesh), no detectado antes
    // porque esta pieza nunca se habia verificado geometricamente. Sin
    // esta base, "elevation_fork()" habria impreso 2 piezas sueltas en
    // vez de 1 horquilla, pese a que las notas de fabricacion ya
    // asumian que era una unica pieza. Corregido anadiendo una base
    // rectangular que une ambos brazos por abajo.
    gap = motor_body_d + 6; // separacion interior entre brazos
    fork_base_h = 4;        // grosor de la base que une los brazos [mm]

    union() {
        // Base de union (tambien sirve de superficie de atornillado al turntable)
        translate([-(gap/2 + fork_arm_thick), -fork_arm_width/2, turntable_h])
            cube([2*(gap/2 + fork_arm_thick), fork_arm_width, fork_base_h]);
        for (side = [-1, 1])
            translate([side * (gap/2 + fork_arm_thick/2), 0, turntable_h + fork_base_h + fork_height/2])
                cube([fork_arm_thick, fork_arm_width, fork_height], center = true);
    }

    // Soporte del microswitch de home de elevacion, en la cara interior
    // de un brazo de la horquilla, cerca de la base (el. = 0 = horizonte).
    // ⚠️ PIEZA A MEDIAS -- ver rotor_design.md, sección de homing: este
    // soporte sí está resuelto (montado sobre una pieza ya existente y
    // fija respecto al eje de elevación), pero el taco que lo acciona
    // debe ir en el soporte de la antena/eje de elevación, que NO forma
    // parte de este fichero todavía (no se ha diseñado esa pieza). No
    // se fabrica un taco "de mentira" sin la pieza que lo porta de
    // verdad -- se deja documentado como pendiente real, no simulado.
    translate([-(gap/2 + fork_arm_thick) + 3, -switch_hole_spacing/2 - 4, turntable_h + fork_base_h + 4])
        rotate([0, 0, 90])
        microswitch_mount();
}

module elevation_motor_bracket() {
    // Soporte del motor de elevacion, atornillado a la cara interior
    // de un brazo de la horquilla
    difference() {
        cylinder(d = motor_body_d + 6, h = 6);
        translate([0,0,-1])
            cylinder(d = motor_shaft_d + 0.6, h = 8);
        motor_mount_holes();
    }
}

module rotor_assembly() {
    azimuth_base();
    translate([0, 0, base_h + 2])
        turntable();
    translate([0, 0, base_h + 2])
        elevation_fork();
    // Soporte del motor de elevacion: se coloca girado 90 grados sobre
    // el eje Y para que su eje de rotacion quede horizontal (perpendicular
    // al eje de azimut), encajado en el interior de un brazo de la
    // horquilla, cerca de su extremo superior. Este bloque faltaba en
    // una version anterior de este archivo (el modulo estaba definido
    // pero nunca se llamaba).
    gap = motor_body_d + 6;
    fork_base_h = 4;
    translate([-(gap/2 + fork_arm_thick), 0, base_h + 2 + turntable_h + fork_base_h + fork_height - motor_body_d/2 - 5])
        rotate([0, 90, 0])
        elevation_motor_bracket();
}

rotor_assembly();

// ============================================================
// Notas de fabricación:
// - La base de azimut se atornilla al motor de azimut (28BYJ-48)
//   montado por debajo, con su eje pasando por el agujero central.
// - El plato giratorio (turntable) va acoplado al eje del motor de
//   azimut con un acoplador de eje impreso o un tubo termorretráctil
//   a presión (el eje "D-shaft" de 5mm evita que resbale).
// - Sobre el plato giratorio se imprime la horquilla de elevación;
//   el motor de elevación va atornillado dentro de la horquilla con
//   elevation_motor_bracket(), con su eje perpendicular al de azimut.
// - Imprimir azimuth_base + turntable + elevation_fork como piezas
//   separadas (ya lo son en este ensamblaje) para poder insertar los
//   rodamientos/ejes antes de unir.
//
// --- Finales de carrera (nuevo en esta revisión) ---
// - AZIMUT: resuelto por completo. El microswitch se atornilla al
//   soporte de azimuth_base() (pieza fija); el taco de az_home_striker()
//   en el borde del turntable lo acciona una vez por vuelta, en la
//   posición que define AZ=0° para el homing del firmware.
// - ELEVACIÓN: resuelto solo a medias. El soporte del microswitch está
//   en elevation_fork() (pieza fija respecto al eje de elevación), pero
//   el taco que debe accionarlo tiene que ir en la pieza que sí gira en
//   elevación (el soporte de la antena/QFH sobre el eje del motor de
//   elevación) -- esa pieza no existe todavía en este archivo. Pendiente
//   real, no fabricado como aproximación.
// - El footprint del microswitch (20x6x10mm, tornillos M2 a 15.5mm) es
//   una medida generica de catálogo, NO verificada contra el componente
//   real. Confirmar antes de imprimir, igual que con el conector SMA.
// ============================================================
