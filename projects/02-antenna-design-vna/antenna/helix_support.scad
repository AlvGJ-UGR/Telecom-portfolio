// ============================================================
// Soporte de la hélice axial de 2.4GHz (Proyecto 02)
// Dimensiones tomadas de la simulación NEC2 (ver ../antenna/helix_design.md
// y ../sim/helix_24_final.json): radio=20.53mm, espaciado/vuelta=28.60mm,
// 10 vueltas, longitud total=286.01mm. No son valores de ejemplo.
//
// Enfoque de construcción: 3 varillas guía no conductoras, paralelas al
// eje, a 120° entre sí, con un agujero pasante en cada vuelta para
// enhebrar el hilo de cobre -- técnica de construcción real y muy
// citada para hélices caseras (más simple y ligera que imprimir toda
// la forma helicoidal en una pieza). El hilo se enrolla a mano
// siguiendo los agujeros durante el montaje, no se imprime la hélice
// en sí.
//
// El plano de tierra real (metálico, ~85-100mm de diámetro) es una
// pieza separada, NO impresa -- ver nota en helix_design.md.
// ============================================================

helix_radius   = 20.53;   // radio de la hélice [mm]
turn_spacing   = 28.60;   // espaciado axial entre vueltas [mm]
n_turns        = 10;
wire_d         = 1.0;     // diámetro del hilo de cobre [mm]

rod_d          = 4;       // diámetro de cada varilla guía [mm]
rod_hole_d     = wire_d + 0.5; // agujero pasante para el hilo en cada vuelta [mm]
n_rods         = 3;       // varillas a 120°

base_d         = helix_radius*2 + 20;  // diametro de la base [mm]
base_h         = 4;                     // grosor de la base [mm]
rod_socket_depth = 6;                   // profundidad del alojamiento de cada varilla en la base [mm]

top_cap_d      = base_d;
top_cap_h      = 4;

$fn = 32;

module guide_rod(z_start, z_end) {
    // Varilla con un agujero pasante horizontal en cada vuelta
    // (altura = z_start + n*turn_spacing, para n=0..n_turns)
    difference() {
        cylinder(d = rod_d, h = z_end - z_start);
        for (n = [0 : n_turns]) {
            h = n * turn_spacing;
            if (h >= 0 && h <= (z_end - z_start))
                translate([0, 0, h])
                    rotate([90, 0, 0])
                    cylinder(d = rod_hole_d, h = rod_d + 2, center = true);
        }
    }
}

module base_plate() {
    difference() {
        cylinder(d = base_d, h = base_h);
        // Hueco central (para pasar el conector/cable de alimentación
        // desde el plano de tierra metálico, montado debajo)
        translate([0,0,-1])
            cylinder(d = 12, h = base_h + 2);
    }
}

module helix_support_assembly() {
    base_plate();
    for (i = [0 : n_rods - 1]) {
        angle = i * 360 / n_rods;
        rotate([0, 0, angle])
            translate([helix_radius, 0, 0])
                translate([0,0,base_h-1])
                    cylinder(d = rod_d + 3, h = rod_socket_depth); // manguito de anclaje a la base
    }
    for (i = [0 : n_rods - 1]) {
        angle = i * 360 / n_rods;
        rotate([0, 0, angle])
            translate([helix_radius, 0, base_h - 1])
                guide_rod(0, n_turns * turn_spacing + 10);
    }
}

helix_support_assembly();

// ============================================================
// Notas de fabricación:
// - 1 pieza base + 3 varillas guía, todo fundido en una sola impresión
//   (los manguitos de anclaje conectan las varillas a la base).
// - El hilo de cobre (1mm) se enrolla a mano siguiendo los agujeros de
//   las 3 varillas, vuelta a vuelta, empezando por la base.
// - El plano de tierra real (disco metálico ~85-100mm, ver
//   helix_design.md) se atornilla POR DEBAJO de esta base -- no es
//   parte de esta pieza impresa (es una lámina conductora real, no
//   plástico).
// - El punto de alimentación (base de la hélice, junto al plano de
//   tierra) se conecta con un conector SMA panel-mount en el plano de
//   tierra metálico, no modelado aquí.
// - Altura total de la pieza: ~296mm -- comprobar que cabe en el
//   volumen de impresión de tu impresora; si no, partir cada varilla
//   en 2 tramos con un empalme (no incluido en este modelo).
// ============================================================
