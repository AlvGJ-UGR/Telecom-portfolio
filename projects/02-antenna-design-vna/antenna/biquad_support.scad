// ============================================================
// Soporte de postes para biquad de 2.4GHz (radiador de doble lazo)
// Proyecto 02 - Portfolio de Telecomunicaciones
//
// Dimensiones del lazo tomadas del diseño simulado en NEC2 (ver
// ../antenna/biquad_design.md y ../sim/biquad_24_results.json):
// lado = 33.07mm, gap de alimentacion = 3mm. No son valores de
// ejemplo/placeholder.
//
// Enfoque mecanico: placa base plana + postes que marcan cada
// vertice del lazo (con un agujero pasante para anclar el hilo),
// igual que la construccion casera clasica de una biquad sobre
// tablero con clavos -- aqui parametrizado e impreso en 3D.
// ============================================================

// --- Parametros electricos (NO editar sin volver a simular) ---
side_len   = 33.07;  // lado de cada lazo (diamante) [mm]
feed_gap   = 3.0;    // separacion entre los dos lazos en el punto de alimentacion [mm]
wire_d     = 1.0;    // diametro del hilo de los lazos [mm]

// --- Parametros mecanicos ---
plate_margin = 12;    // margen de la placa base mas alla de los vertices extremos [mm]
plate_thick  = 3;     // grosor de la placa base [mm]
peg_d        = 5;     // diametro de los postes [mm]
peg_h        = 9;     // altura de los postes sobre la placa [mm]
peg_hole_d   = wire_d + 0.4;  // agujero pasante para anclar el hilo [mm]
peg_hole_h   = 3;     // a que altura del poste (desde la base) va el agujero [mm]

feed_boss_w  = 14;    // ancho del bloque central de alimentacion [mm]
feed_boss_h  = 10;    // alto del bloque central de alimentacion [mm]
feed_boss_d  = 6;     // profundidad (saliente) del bloque central [mm]

tie_hole_d   = 4;      // agujeros para bridas de sujeccion al mastil [mm]

$fn = 32;

// Vertices de cada lazo (coordenadas Y,Z; el poste se coloca en esa
// posicion, saliendo en +X desde la placa). Se omiten los vertices de
// alimentacion (van al bloque central, no a postes individuales).
loop1_pegs = [ [side_len, feed_gap/2 + side_len], [0, feed_gap/2 + 2*side_len], [-side_len, feed_gap/2 + side_len] ];
loop2_pegs = [ [side_len, -(feed_gap/2 + side_len)], [0, -(feed_gap/2 + 2*side_len)], [-side_len, -(feed_gap/2 + side_len)] ];

plate_w = 2*side_len + 2*plate_margin;
plate_h = 2*(feed_gap/2 + 2*side_len) + 2*plate_margin;

module backing_plate() {
    translate([-plate_w/2, -plate_h/2, 0])
        cube([plate_w, plate_h, plate_thick]);
}

module peg(y, z) {
    translate([y, z, plate_thick])
        difference() {
            cylinder(d = peg_d, h = peg_h);
            translate([-peg_d, 0, peg_hole_h])
                rotate([0, 90, 0])
                cylinder(d = peg_hole_d, h = 2*peg_d);
        }
}

module feed_boss() {
    // Bloque central que sostiene los dos extremos de alimentacion
    // (mas ancho que el gap de 3mm entre ellos: no se modelan como
    // postes individuales separados 3mm, poco robusto de imprimir;
    // el aislamiento electrico real lo da que el material es
    // plastico no conductor, no la separacion mecanica del soporte)
    translate([-feed_boss_w/2, -feed_boss_h/2, plate_thick])
        difference() {
            cube([feed_boss_w, feed_boss_h, feed_boss_d]);
            // dos agujeros de anclaje, uno por cada extremo de lazo
            translate([feed_boss_w/2, feed_boss_h/2 - 3, feed_boss_d/2])
                rotate([0, 90, 0])
                cylinder(d = peg_hole_d, h = feed_boss_w + 2, center = true);
            translate([feed_boss_w/2, -feed_boss_h/2 + 3, feed_boss_d/2])
                rotate([0, 90, 0])
                cylinder(d = peg_hole_d, h = feed_boss_w + 2, center = true);
        }
}

module tie_holes() {
    // Agujeros para bridas de sujecion al mastil (enfoque simple y
    // seguro -- sin abrazadera fundida que arriesgue seccionar la
    // placa, misma lección aplicada en yagi_support.scad)
    for (dz = [-1, 1])
        translate([0, dz * (plate_h/2 - 10), -1])
            cylinder(d = tie_hole_d, h = plate_thick + 2);
}

module biquad_support_assembly() {
    difference() {
        backing_plate();
        tie_holes();
    }
    feed_boss();
    for (p = loop1_pegs) peg(p[0], p[1]);
    for (p = loop2_pegs) peg(p[0], p[1]);
}

biquad_support_assembly();

// ============================================================
// Notas de fabricacion:
// - Pieza unica (placa + postes + bloque de alimentacion fundidos).
// - El hilo de cada lazo se pasa por el agujero de cada poste en su
//   vertice correspondiente y por el agujero del bloque central en su
//   extremo de alimentacion, tensando el hilo entre postes; fijar con
//   un punto de pegamento en cada agujero.
// - El coaxial se suelda directamente en el bloque central: vivo a un
//   extremo de lazo, malla al otro (ver antenna/biquad_design.md para
//   la asignacion exacta) -- no se modela el conector aqui, es una
//   soldadura directa como en la mayoria de biquads caseras.
// - Reflector: esta pieza NO incluye el reflector (ver
//   biquad_design.md -- no se ha simulado en NEC2 en esta pasada).
//   Diseñar como pieza separada (marco + lamina metalica) una vez
//   decidido el material real del reflector.
// - Sujecion al mastil: agujeros para brida de plastico, sin pieza
//   fundida adicional -- mismo criterio de seguridad estructural que
//   el montaje al mastil de la Yagi (yagi_mast_mount.scad), aqui
//   resuelto de forma aun mas simple al no requerir abrazadera propia.
// ============================================================
