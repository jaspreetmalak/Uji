// LoRa adapter: rounded two-part case for the plug-in board (64 x 22 x 0.8 mm, chip antenna on the right end).
// Same numbers as scripts/render3d.py CASE. Units mm.
// Axes: X along the board, Y = -KiCad y (the plug points +Y), Z up, board top at z = 0.
// Not yet checked in OpenSCAD: open it, press F6, and export each part as STL.
// part = "top" | "bottom" | "both"
part = "both";
explode = 0;          // lift the halves apart for a preview, e.g. 10

$fn = 48;
cx = 0.0;             // case centre on X (board centre, also the plug axis)
cz = 1.0;             // centre height of the rounded profile
core = [31.0, 10.0];  // half-size of the flat core in X, Y
r_in = 2.25;          // inner radius (also inner half-height)
wall = 1.0;
face = 12.4;          // flat face that rests against the phone's bottom edge (+Y)
th = 0.8;             // board thickness
zplug = -th / 2;      // plug centre height (mid-board)
split = 0.0;          // halves meet at the board's top face

// rounded box = flat rectangle grown by a sphere (hull of 8 spheres)
module rbox(c, h, r) {
    hull() for (sx = [-1, 1], sy = [-1, 1], sz = [-1, 1])
        translate([c[0] + sx * h[0], c[1] + sy * h[1], c[2] + sz * h[2]]) sphere(r = r);
}
module flatcut(y) { translate([-200, y, -100]) cube([400, 200, 200]); }

module outer()  { difference() { rbox([cx, 0, cz], [core[0], core[1], 0], r_in + wall); flatcut(face); } }
module cavity() { difference() { rbox([cx, 0, cz], [core[0], core[1], 0], r_in);        flatcut(face - wall); } }

module holes() {
    rbox([cx, 13.0, zplug], [4.0, 5.0, 0.9], 0.7);                                   // USB-C plug opening, 9.4 x 3.2
    for (p = [[-9.4, -6.4], [-9.4, -8.0]]) translate([p[0], p[1], 2.6]) cylinder(d = 1.2, h = 5); // LED light holes
}

module shell() { difference() { outer(); cavity(); holes(); } }

module top_half() {
    intersection() {
        union() {
            shell();
            // four posts that press the board down onto the ledge
            intersection() {
                outer();
                for (p = [[-31.0, 9.5], [31.0, 5.5], [31.0, -9.5], [-31.2, -10.0]])
                    translate([p[0], p[1], 0.05]) cylinder(r = 0.7, h = 10);
            }
        }
        translate([-200, -200, split]) cube([400, 400, 100]);
    }
}

module bottom_half() {
    intersection() {
        union() {
            shell();
            // 1 mm ledge under the board edge, cut away under the plug
            difference() {
                intersection() { cavity(); translate([-200, -200, -100]) cube([400, 400, 100 - th - 0.05]); }
                offset_cavity();
                translate([cx - 5, 8, -10]) cube([10, 10, 20]);
            }
        }
        translate([-200, -200, -100]) cube([400, 400, 100 + split]);
    }
}
module offset_cavity() { rbox([cx, 0, cz], [core[0] - 1.0, core[1] - 1.0, 0], r_in); }

if (part == "top" || part == "both")    translate([0, 0, explode])  top_half();
if (part == "bottom" || part == "both") translate([0, 0, -explode]) bottom_half();
