// ============================================================
// Marco del reflector físico de la biquad de 2.4GHz
// Proyecto 02 - Portfolio de Telecomunicaciones
//
// Pieza mecánica que faltaba tras simular el reflector en NEC2 (ver
// ../antenna/biquad_design.md, sección "Reflector: modelado con malla
// NEC2 correcta"). La malla de hilos de esa simulación es SOLO un
// artefacto de modelado -- aquí se diseña el marco para sujetar una
// LÁMINA CONTINUA real (cobre-clad de PCB sin grabar, o aluminio),
// tal y como se documenta como práctica de construcción en ese mismo
// fichero.
//
// ⚠️ DEPENDENCIA CRUZADA: plate_margin, side_len y feed_gap deben
// coincidir con los mismos parámetros de ../antenna/biquad_support.scad
// (no hay un include compartido todavía) -- si cambias uno, cambia el
// otro. La distancia y el tamaño del reflector deben coincidir con
// sim/biquad_reflector_final.json.
//
// Uso: abrir en OpenSCAD, ajustar sheet_thickness a tu material real
// (cobre-clad de PCB ~1.6mm, chapa de aluminio puede variar),
// exportar a STL.
// ============================================================

// --- Parámetros del radiador (deben coincidir con biquad_support.scad) ---
side_len   = 33.07;
feed_gap   = 3.0;
plate_margin = 12;
plate_w = 2*side_len + 2*plate_margin;   // igual que en biquad_support.scad
plate_h = 2*(feed_gap/2 + 2*side_len) + 2*plate_margin;

// --- Parámetros del reflector (del barrido simulado, ver biquad_design.md) ---
reflector_distance = 34.4;   // 0.28 lambda, ver sim/biquad_reflector_final.json
reflector_w        = 85;
reflector_h         = 145;
sheet_thickness     = 1.6;   // cobre-clad de PCB sin grabar es un valor tipico;
                              // AJUSTAR si usas aluminio u otro grosor real

// --- Parámetros mecánicos del marco ---
standoff_d     = 8;     // diametro de cada pata separadora [mm]
standoff_hole_d = 3.4;  // agujero pasante para tornillo M3 en cada pata [mm]
frame_wall     = 6;     // grosor del marco que sujeta la lamina [mm]
lip_depth      = 2.5;   // profundidad del rebaje donde se apoya la lamina [mm]
lip_overlap    = 3;     // cuanto rebaje cubre el borde de la lamina [mm]

$fn = 32;

// Posiciones de las 4 patas separadoras, en las esquinas del área útil
// (dentro del margen de la placa del radiador, para que ambas piezas
// se puedan atornillar con los mismos 4 tornillos si se desea)
standoff_positions = [
    [ (plate_w/2 - 10), (plate_h/2 - 10)],
    [-(plate_w/2 - 10), (plate_h/2 - 10)],
    [ (plate_w/2 - 10), -(plate_h/2 - 10)],
    [-(plate_w/2 - 10), -(plate_h/2 - 10)],
];

module standoff(y, z) {
    // Pata separadora hueca (para pasar un tornillo M3 de extremo a
    // extremo y atornillar contra la placa del radiador por un lado y
    // el marco del reflector por el otro)
    translate([y, z, 0])
        difference() {
            cylinder(d = standoff_d, h = reflector_distance);
            translate([0, 0, -1])
                cylinder(d = standoff_hole_d, h = reflector_distance + 2);
        }
}

module reflector_frame() {
    // Marco rectangular con un rebaje (lip) donde apoya la lámina
    // metálica, más un respaldo que cierra por detrás (para que la
    // lámina no se salga y para dar rigidez al conjunto)
    outer_w = reflector_w + 2*frame_wall;
    outer_h = reflector_h + 2*frame_wall;
    difference() {
        union() {
            // Marco exterior (grosor total = lip_depth + respaldo)
            cube([outer_w, outer_h, lip_depth + 3], center = true);
        }
        // Rebaje frontal donde entra la lámina (deja un labio de
        // lip_overlap en todo el perímetro para retenerla)
        translate([0, 0, (lip_depth + 3)/2 - lip_depth/2])
            cube([reflector_w - 2*lip_overlap + 0.4, reflector_h - 2*lip_overlap + 0.4, lip_depth + 0.1], center = true);
        // Ventana pasante central (solo queda el marco perimetral +
        // el labio de retención, para ahorrar material y para poder
        // ver/soldar la lámina si hiciera falta un punto de tierra)
        cube([reflector_w - 2*lip_overlap - 4, reflector_h - 2*lip_overlap - 4, outer_w], center = true);
    }
    // Agujeros de fijación de las patas separadoras, en las mismas
    // posiciones relativas que en el radiador
    for (p = standoff_positions) {
        translate([p[0], p[1], 0])
            difference() {
                cylinder(d = standoff_d + 4, h = lip_depth + 3, center = false, $fn=32);
                translate([0,0,-1])
                    cylinder(d = standoff_hole_d, h = lip_depth + 5, $fn=32);
            }
    }
}

module biquad_reflector_assembly() {
    // Patas separadoras, ancladas al plano z=0 (cara trasera de la
    // placa del radiador) y extendiendose hacia -Z (detrás, en la
    // direccion opuesta al boresight -- coherente con el sistema de
    // coordenadas de biquad_support.scad, donde los postes de los
    // lazos se extienden hacia +Z)
    mirror([0,0,1])
        for (p = standoff_positions)
            standoff(p[0], p[1]);

    // Marco del reflector, al final de las patas separadoras
    translate([0, 0, -(reflector_distance + (lip_depth+3)/2)])
        reflector_frame();
}

biquad_reflector_assembly();

// ============================================================
// Notas de fabricación:
// - 3 piezas independientes: patas separadoras (4x, o imprimibles
//   integradas si tu impresora tiene cama suficiente) + marco del
//   reflector + la lámina metálica en sí (NO impresa: cobre-clad de
//   PCB sin grabar cortado a medida, o aluminio).
// - Montaje: tornillos M3 desde la cara trasera de la placa del
//   radiador (biquad_support.scad), atravesando las patas separadoras,
//   hasta las tuercas/insertos en el marco del reflector.
// - La lámina se desliza en el rebaje (lip) del marco antes de montar
//   el conjunto; el labio de 3mm la retiene sin necesidad de pegamento.
// - ⚠️ El grosor de lámina asumido (1.6mm, cobre-clad de PCB estándar)
//   debe verificarse contra el material real elegido -- si es distinto,
//   ajustar lip_depth.
// - ⚠️ La lámina metálica debe conectarse a la malla del coaxial
//   (referencia de tierra) según práctica estándar de biquads con
//   reflector -- no modelado aquí (es una conexión eléctrica, no una
//   pieza mecánica), documentar en biquad_design.md antes de fabricar.
// ============================================================
