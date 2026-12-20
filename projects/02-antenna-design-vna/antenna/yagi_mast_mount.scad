// ============================================================
// Montaje al mástil para la Yagi de 868MHz -- PIEZA SEPARADA
// Proyecto 02 - Portfolio de Telecomunicaciones
//
// Se diseña deliberadamente como pieza independiente (no fundida con
// el boom): un primer intento de integrarlo como corte de apriete a
// presión sobre el propio boom (ver antenna/yagi_support.scad) arriesgaba
// seccionar el boom estructuralmente. Esta pieza se atornilla al boom
// por debajo con dos tornillos M3, sin cortar ninguna sección portante.
//
// Uso: exportar a STL, imprimir por separado, atornillar bajo el boom
// (agujeros pasantes, sin rosca impresa -- usar tuercas M3 o autorroscar).
// ============================================================

mast_hole_d      = 22;   // diámetro del mástil/tubo de montaje [mm] - AJUSTAR a tu mástil real
clamp_wall       = 8;    // grosor de pared de la abrazadera [mm]
clamp_height     = 30;   // altura de la abrazadera a lo largo del mástil [mm]
plate_w          = 40;   // ancho de la placa de fijación al boom [mm]
plate_l          = 40;   // longitud de la placa de fijación al boom [mm]
plate_h          = 6;    // grosor de la placa [mm]
screw_hole_d     = 3.4;  // diámetro de agujero para tornillo M3 (paso libre) [mm]
screw_inset      = 6;    // distancia del agujero al borde de la placa [mm]

$fn = 48;

module mast_clamp_ring() {
    difference() {
        cylinder(d = mast_hole_d + 2*clamp_wall, h = clamp_height);
        translate([0, 0, -1])
            cylinder(d = mast_hole_d, h = clamp_height + 2);
        // corte de apriete a presión -- SOLO atraviesa el anillo de la
        // abrazadera, no ninguna pieza estructural del boom (a
        // diferencia del primer intento descartado en yagi_support.scad)
        translate([-1, -(mast_hole_d/2 + clamp_wall + 2), -1])
            cube([2, mast_hole_d/2 + clamp_wall + 4, clamp_height + 2]);
    }
}

module fixing_plate() {
    difference() {
        translate([-plate_w/2, -plate_l/2, 0])
            cube([plate_w, plate_l, plate_h]);
        for (dx = [-1, 1])
            for (dy = [-1, 1])
                translate([dx * (plate_w/2 - screw_inset), dy * (plate_l/2 - screw_inset), -1])
                    cylinder(d = screw_hole_d, h = plate_h + 2);
    }
}

module mast_mount_assembly() {
    fixing_plate();
    translate([0, 0, plate_h])
        mast_clamp_ring();
}

mast_mount_assembly();

// ============================================================
// Notas de fabricación:
// - Pieza independiente: imprimir aparte del boom principal.
// - Fijación al boom: 4 tornillos M3 pasantes por la placa hacia la
//   cara inferior del boom (taladrar el boom impreso o dejar insertos
//   roscados si se prefiere una unión desmontable más robusta).
// - Posición recomendada a lo largo del boom: entre el reflector y el
//   driven element, cerca del punto de equilibrio del conjunto -- pesar
//   los elementos reales una vez fabricados y ajustar si hace falta.
// - mast_hole_d asume ~22mm (PVC 3/4" es un valor típico); AJUSTAR antes
//   de imprimir si el mástil real difiere.
// ============================================================
