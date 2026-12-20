// ============================================================
// Soporte de boom + elementos para Yagi-Uda de 3 elementos, 868MHz
// Proyecto 02 - Portfolio de Telecomunicaciones
//
// Dimensiones tomadas directamente del diseño final simulado en
// NEC2 (ver ../antenna/yagi_design.md y ../sim/yagi_868_final_results.json).
// No son valores de ejemplo/placeholder: son el resultado de la
// simulación ya documentada, pendientes de contrastar con el ROE
// medido en el NanoVNA real una vez fabricada la antena.
//
// Uso: abrir en OpenSCAD, ajustar wire_channel_d y connector_hole a
// tu hilo/conector real si difieren de los supuestos (hilo 2mm,
// SMA panel-mount genérico), exportar a STL.
// ============================================================

// --- Parámetros del diseño eléctrico (de yagi_design.md, NO editar
//     sin volver a simular: cambiar estas longitudes/separaciones
//     cambia el comportamiento eléctrico real de la antena) ---
refl_len        = 171.53;  // longitud del reflector [mm]
driven_len      = 149.20;  // longitud del driven element [mm]
dir_len         = 155.20;  // longitud del director [mm]
element_spacing = 86.35;   // separación entre elementos consecutivos [mm]

// --- Parámetros mecánicos (libres de ajustar según tu material real) ---
wire_d          = 2.0;     // diámetro del hilo/varilla de cobre de los elementos [mm]
connector_hole  = 8;       // diámetro del taladro para el conector SMA panel-mount [mm] - AJUSTAR a tu conector real

boom_margin     = 20;      // margen de boom más allá del primer/último elemento, para poder sujetar/manipular [mm]
boom_width      = 15;      // ancho de la sección del boom [mm]
boom_height     = 12;      // alto de la sección del boom [mm]

holder_width    = 16;      // ancho de cada soporte de elemento a lo largo del boom [mm]
holder_extra_h  = 6;       // cuánto sobresale el soporte por encima/debajo del boom para alojar el canal del hilo [mm]

mast_hole_d     = 22;      // diámetro del taladro para el mástil de montaje (tubo PVC/aluminio) [mm] - AJUSTAR a tu mástil real
mast_clamp_w    = 30;      // ancho de la abrazadera de mástil [mm]

$fn = 48;

boom_length = 2 * element_spacing + 2 * boom_margin;

// Posiciones de cada elemento a lo largo del boom, con origen en el
// extremo del margen inicial (reflector = primer elemento)
x_refl   = boom_margin;
x_driven = boom_margin + element_spacing;
x_dir    = boom_margin + 2 * element_spacing;

module boom() {
    // Boom macizo: el aligerado se delega en el relleno (infill) del
    // laminador. Un hueco cerrado dentro de la pieza (version anterior)
    // no aporta nada en FDM y deja una cavidad sellada sin acceso.
    cube([boom_length, boom_width, boom_height]);
}

module element_holder(element_length_mm) {
    // Pieza fundida directamente con el boom (se imprimen como una sola
    // pieza, no se ensambla después): un bloque que se solapa con el
    // volumen del boom en X/Y/Z (no un anillo con hueco de inserción,
    // que solo tendría sentido si fuera una pieza suelta a enhebrar,
    // como en mount.scad/qfh_support.scad). El canal en V para el hilo
    // se talla sobre ese bloque ya fundido, mismo principio de
    // fabricación que el soporte de antena ground-plane del Proyecto 01
    // (antenna/mount.scad).
    half_len = element_length_mm / 2;
    union() {
        // Bloque de soporte: se solapa con el boom (mismo rango Y que
        // el boom + margen de fusión, Z desde -holder_extra_h hasta
        // boom_height+holder_extra_h) para garantizar unión manifold
        translate([-holder_width/2, -2, -holder_extra_h])
            cube([holder_width, boom_width + 4, boom_height + 2*holder_extra_h]);
        // Canal del elemento, perpendicular al boom (a lo largo de Y),
        // centrado en altura sobre el boom
        translate([-wire_d/2 - 1.5, -half_len, boom_height/2 - wire_d/2 - 1.5])
            difference() {
                cube([wire_d + 3, element_length_mm, wire_d + 3]);
                translate([1.5, 0, 1.5])
                    cube([wire_d, element_length_mm + 0.1, wire_d]);
            }
    }
}

module feed_point_mount() {
    // Bajo el boom (no atravesándolo por el centro, para no chocar con
    // el canal horizontal del driven element): hueco pasante para el
    // conector SMA panel-mount, con un cuello corto que sube a fundirse
    // con la cara inferior del boom junto al driven element.
    // ⚠️ El footprint exacto de un SMA panel-mount real no se ha
    // verificado aquí (ver antenna/yagi_design.md) -- confirmar medidas
    // contra el conector físico antes de imprimir la pieza final.
    translate([x_driven, boom_width/2, -connector_hole/2 - 4])
        difference() {
            union() {
                cylinder(d = connector_hole + 6, h = connector_hole/2 + 4 + 2, $fn = 32);
                // cuello de fusión con el boom
                translate([-(connector_hole+6)/2, -(connector_hole+6)/2, connector_hole/2 + 4])
                    cube([connector_hole + 6, connector_hole + 6, 6]);
            }
            translate([0, 0, -1])
                cylinder(d = connector_hole, h = connector_hole/2 + 4 + 10, $fn = 32);
        }
}

// NOTA: el montaje al mástil (abrazadera bajo el boom) se ha dejado
// fuera de esta pasada del modelo. Un primer intento de integrarlo
// como corte de apriete a presión resultó en un riesgo real de
// seccionar el boom por completo en ese punto (la ranura de apriete
// atravesaba toda la sección) -- un fallo estructural, no solo
// estético, detectado al revisar la geometría antes de dar el fichero
// por bueno. Se prefiere entregar un modelo más limitado pero
// correcto que uno más completo sin validar. Pendiente: diseñar el
// montaje al mástil como pieza aparte (mismo enfoque que
// rotor_mount.sc8ad del Proyecto 03: abrazadera con corte para apriete
// a presión, pero como pieza independiente atornillada al boom, no
// fundida con un corte que atraviese la sección estructural).
module mast_clamp() {
    // Abrazadera de montaje al mástil, centrada bajo el boom, a media
    // distancia entre reflector y driven (punto de equilibrio aproximado
    // del conjunto; ajustar si el balance real difiere una vez pesados
    // los elementos reales)
    x_mount = (x_refl + x_driven) / 2;
    translate([x_mount, boom_width/2, -mast_hole_d/2 - boom_height/2])
        difference() {
            cylinder(d = mast_hole_d + 2*8, h = mast_clamp_w, $fn = 48);
            translate([0, 0, -1])
                cylinder(d = mast_hole_d, h = mast_clamp_w + 2, $fn = 48);
            // corte para apriete a presión / abrazadera con tornillo
            translate([-1, -(mast_hole_d/2 + 8 + 2), -1])
                cube([2, mast_hole_d/2 + 8 + 4, mast_clamp_w + 2]);
        }
}
// mast_clamp() no se llama desde yagi_support_assembly() en esta
// versión -- ver nota arriba.

module yagi_support_assembly() {
    boom();
    translate([x_refl, boom_width/2, 0]) element_holder(refl_len);
    translate([x_driven, boom_width/2, 0]) element_holder(driven_len);
    translate([x_dir, boom_width/2, 0]) element_holder(dir_len);
    feed_point_mount();
}

yagi_support_assembly();

// ============================================================
// Notas de fabricación:
// - Imprimir el boom en una sola pieza si la impresora tiene cama
//   suficiente (boom_length ~= 213mm con los márgenes por defecto);
//   si no, partirlo en dos mitades unidas con un empalme a solape
//   (no incluido en este modelo -- añadir si hace falta).
// - Los element_holder() se han modelado ya posicionados sobre el
//   boom (no son piezas sueltas): pensados para imprimirse integrados
//   en la misma pieza que el boom en una única impresión, evitando el
//   ensamblaje adicional del soporte del Proyecto 01/03.
// - El hilo de cobre de 2mm se pasa por el canal de cada
//   element_holder() y se fija con un punto de pegamento o una brida
//   fina; el driven element se corta en el centro para soldar el
//   conductor central del SMA a un lado y la malla al otro (con el
//   balun de choque -- ver yagi_design.md -- enrollado en el propio
//   coaxial justo después del conector, no modelado aquí).
// - Material recomendado: PETG (mejor resistencia a intemperie que
//   PLA si la antena queda expuesta en exterior, igual que en el
//   resto del portfolio).
// - mast_hole_d asume un mástil/tubo de ~22mm de diámetro exterior
//   (PVC de 3/4" es un valor típico) -- AJUSTAR antes de imprimir si
//   el mástil real que vayas a usar es distinto.
// ============================================================
