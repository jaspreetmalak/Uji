"""Kyoto-mini frame v2: smallest frame around the 38 x 38 mm drone-mini board.

Run:  python frame.py [outdir]      (needs: pip install cadquery shapely)
Axes: X right, Y forward (nose), Z up, mm. Plate top surface is Z = 0.

The board sits rotated 45 deg (a board corner points at the nose), so each board edge
faces a motor and a prop only has to clear the edge (19 mm), not the corner (26.9 mm).
Set the flight controller's board yaw alignment to match (see README).
"""
import math, json, os, sys
import cadquery as cq
from shapely.geometry import Point, Polygon, LineString, box as sbox
from shapely.affinity import rotate as srot, translate as stra
from shapely.ops import unary_union

# ---------------- parameters ----------------
BOARD, BOARD_HOLE_SQ, BOARD_T = 38.0, 29.0, 1.6
STANDOFF = 5.0                    # gap under the board (bottom parts + motor wire joints)
PROP_D = float(os.environ.get("PROP_D", 55.9))  # Gemfan 2218 tri-blade disk
PROP_CLR = 2.5                    # prop tip to board edge (and to canopy)
MOTOR_PAD_R = 8.0
MOTOR_SLOT = (3.15, 4.75)         # radial slots: 4-hole pattern on a 6.3-9.5 mm circle
MOTOR_HOLES, MOTOR_SCREW_D, MOTOR_CENTER_D = 4, 1.6, 3.2
ARM_ROOT_W, ARM_TIP_W = 11.5, 7.5
BLEND_R = 7.0                     # fillet where arms meet body and pads
EDGE_R = 1.2                      # rounding of outside corners in plan
PLATE_T_PRINT, PLATE_T_CF = 3.0, 2.0
EDGE_CHAMFER = 0.5
BATT = (17.0, 61.0, 14.0)         # GNB 2S 450 mAh: 17 x 61 x 14
STRAP_W = 11.0
RES = 48                          # arc segments per quarter circle

R_MOTOR = BOARD / 2 + PROP_D / 2 + PROP_CLR
DIAG = 2 * R_MOTOR
HOLE_R = BOARD_HOLE_SQ / 2 * math.sqrt(2)      # board holes land on the X/Y axes
HOLES = [(HOLE_R, 0), (-HOLE_R, 0), (0, HOLE_R), (0, -HOLE_R)]
MOTOR_ANGLES = [45, 135, 225, 315]             # FR, FL, RL, RR
Z_BOARD_TOP = STANDOFF + BOARD_T


def polar(r, a):
    return (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))


def circ(x, y, r):
    return Point(x, y).buffer(r, RES)


def frame_2d():
    body = srot(sbox(-13, -13, 13, 13), 45, origin=(0, 0)).buffer(5.2, RES)
    parts = [body]
    for a in MOTOR_ANGLES:
        r0, r1 = 6.0, R_MOTOR
        arm = Polygon([(r0, -ARM_ROOT_W / 2), (r1, -ARM_TIP_W / 2), (r1, ARM_TIP_W / 2), (r0, ARM_ROOT_W / 2)])
        parts += [srot(arm, a, origin=(0, 0)), circ(*polar(R_MOTOR, a), MOTOR_PAD_R)]
    o = unary_union(parts)
    o = o.buffer(BLEND_R, RES).buffer(-BLEND_R, RES)          # concave fillets
    o = o.buffer(-EDGE_R, RES).buffer(EDGE_R, RES)            # round convex corners
    cuts = []
    cuts += [circ(x, y, 1.1) for x, y in HOLES]                # M2 board mount
    for sx in (-1, 1):                                          # battery strap slots (stadium)
        x = sx * (BATT[0] / 2 + 2.4)
        cuts.append(LineString([(x, -STRAP_W / 2 + 1.2), (x, STRAP_W / 2 - 1.2)]).buffer(1.2, RES))
    cuts.append(circ(0, 0, 4.5))                                # centre lightening
    for sy in (-1, 1):                                          # nose/tail lightening teardrops
        cuts.append(unary_union([circ(0, sy * 8.6, 2.6), circ(0, sy * 14.3, 1.4)]).convex_hull)
    for a in MOTOR_ANGLES:
        cx, cy = polar(R_MOTOR, a)
        # tapered arm slot
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        p0, p1 = (24.5, 0), (R_MOTOR - 12.0, 0)
        slot = unary_union([circ(*p0, 1.9), circ(*p1, 1.15)]).convex_hull
        cuts.append(srot(slot, a, origin=(0, 0)))
        cuts.append(circ(cx, cy, MOTOR_CENTER_D / 2))
        for i in range(MOTOR_HOLES):
            ang = a + 45 + 360 / MOTOR_HOLES * i
            l = LineString([polar(MOTOR_SLOT[0], ang), polar(MOTOR_SLOT[1], ang)])
            cuts.append(stra(l.buffer(MOTOR_SCREW_D / 2, RES), cx, cy))
    return o.difference(unary_union(cuts))


def _ring_wire(r, z0, step=0.35):
    """Uniformly resample a shapely ring and fit one smooth periodic spline (so fillets/chamfers work)."""
    L = r.length
    n = max(24, int(L / step))
    pts = [r.interpolate(L * i / n) for i in range(n)]
    vs = [cq.Vector(p.x, p.y, z0) for p in pts]
    return cq.Wire.assembleEdges([cq.Edge.makeSpline(vs, periodic=True)])


def _extrude_ring(ring, z0, t, step=0.35):
    f = cq.Face.makeFromWires(_ring_wire(ring, z0, step))
    return cq.Workplane("XY").add(cq.Solid.extrudeLinear(f, cq.Vector(0, 0, t)))


def poly_to_wp(poly, z0, t, chamfer=None):
    s = _extrude_ring(poly.exterior, z0, t)
    if chamfer:
        try:
            s = s.faces(">Z").edges().chamfer(chamfer[0]).faces("<Z").edges().chamfer(chamfer[1])
        except Exception as e:
            print("chamfer skipped:", e)
    if poly.interiors:
        holes = [_extrude_ring(i, z0 - 1, t + 2, 0.25).val() for i in poly.interiors]
        s = s.cut(cq.Workplane("XY").add(cq.Compound.makeCompound(holes)))
    return s


def plate(t):
    f2 = frame_2d()
    solid = poly_to_wp(f2, -t, t, chamfer=(EDGE_CHAMFER, EDGE_CHAMFER * 0.6))
    # engraved nose arrow on top, 0.4 mm deep
    arrow = (cq.Workplane("XY").workplane(offset=-0.4)
             .polyline([(0, 19.0), (-2.2, 16.6), (-0.8, 16.6), (-0.8, 15.4), (0.8, 15.4), (0.8, 16.6), (2.2, 16.6)])
             .close().extrude(1))
    return solid.cut(arrow)


# ---------------- canopy ----------------
CAN_GAP = 2.0          # skirt sits this far above the board top (cable / airflow gap)
CAN_WALL = 1.3
H_NOSE, H_TAIL = 13.0, 7.2   # canopy top above board top
CAM_TILT = 20.0
CAM_Y, CAM_Z = 23.6, 7.6     # camera centre (Z above board top)


def canopy_2d():
    body = srot(sbox(-13, -13, 13, 13), 45, origin=(0, 0)).buffer(4.5, RES)
    nose = circ(0, CAM_Y - 0.6, 6.2)
    o = unary_union([body, nose]).buffer(6, RES).buffer(-6, RES)
    return o


def _ring_wire_z(r, zfun, step=0.35):
    L = r.length
    n = max(24, int(L / step))
    pts = [r.interpolate(L * i / n) for i in range(n)]
    return cq.Wire.assembleEdges([cq.Edge.makeSpline([cq.Vector(p.x, p.y, zfun(p.y)) for p in pts], periodic=True)])


def _shell_solid(poly, z0, hn, ht, inset):
    """Smooth lofted pod: flat base, sloped top (high at the nose), sides rolling in by `inset`."""
    h = lambda y: ht + (hn - ht) * (y + 25.0) / 55.0
    secs = [(0.0, 0.0), (0.55, 0.15 * inset), (0.85, 0.45 * inset), (1.0, inset)]
    def sec(d):
        q = poly.buffer(-d, RES)
        return q.buffer(-2.0, RES).buffer(2.0, RES) if d > 0.5 else q   # keep inset sections free of necks
    wires = [_ring_wire_z(sec(d).exterior, (lambda y, k=k: z0 + k * h(y))) for k, d in secs]
    return cq.Workplane("XY").add(cq.Solid.makeLoft(wires, ruled=False))


def _cut(a, b):
    r = a.cut(b, tol=0.003)
    return r if len(r.solids().vals()) else a.cut(b)


def canopy():
    z0 = Z_BOARD_TOP + CAN_GAP
    out2 = canopy_2d()
    outer = _shell_solid(out2, z0, H_NOSE - CAN_GAP, H_TAIL - CAN_GAP, 5.0)
    inner = _shell_solid(out2.buffer(-CAN_WALL, RES), z0 - 0.01, H_NOSE - CAN_GAP - CAN_WALL,
                         H_TAIL - CAN_GAP - CAN_WALL, 5.0 - CAN_WALL * 0.6)
    c = _cut(outer, inner)
    # posts: from board top up into the roof, clipped to the outer skin
    P3 = [h for h in HOLES if h[1] < HOLE_R - 1]   # nose hole sits under the camera: plain M2x8 screw there
    posts = cq.Workplane("XY").workplane(offset=Z_BOARD_TOP).pushPoints(P3).circle(3.2).extrude(20)
    clip = _shell_solid(out2, z0, H_NOSE - CAN_GAP, H_TAIL - CAN_GAP, 5.0).union(
        poly_to_wp(out2, Z_BOARD_TOP, CAN_GAP + 0.01))
    c = c.union(posts.intersect(clip), tol=0.003)
    # camera: flat bezel tilted up, lens bore, module pocket, FPC slot
    cz = Z_BOARD_TOP + CAM_Z
    tilt = lambda w: w.rotate((0, 0, 0), (1, 0, 0), CAM_TILT).translate((0, CAM_Y, cz))
    camblock = tilt(cq.Workplane("XY").box(12.6, 10.0, 12.6).translate((0, -1.0, 0)))
    c = c.union(camblock.intersect(outer), tol=0.003)
    c = _cut(c, tilt(cq.Workplane("XY").box(30, 20, 30).translate((0, 4.6 + 10, 0))))   # flat bezel
    c = _cut(c, tilt(cq.Workplane("XZ").circle(3.7).extrude(-12)))                      # lens bore (+Y)
    c = _cut(c, tilt(cq.Workplane("XZ").workplane(offset=-4.0).circle(5.0).extrude(-2)))  # bezel ring recess
    c = _cut(c, tilt(cq.Workplane("XY").box(8.9, 4.2, 8.9).translate((0, 0.5, 0))))      # module pocket
    c = _cut(c, tilt(cq.Workplane("XY").box(8.4, 8.0, 1.2).translate((0, -4.0, -3.4))))  # FPC slot out the back
    # antenna fin at the tail with an internal channel for a pigtail dipole
    ft = 3.6
    fin_pts = [(-12.0, -2.0), (-25.0, -2.0), (-30.5, 15.0), (-27.0, 15.6), (-15.0, 3.0)]
    fin = (cq.Workplane("YZ").workplane(offset=-ft / 2).polyline(fin_pts).close().extrude(ft)
           .translate((0, 0, Z_BOARD_TOP + H_TAIL - 2.0)))
    try:
        fin = fin.edges("|X").fillet(1.2)
    except Exception as e:
        print("fin fillet skipped:", e)
    ch_pts = [(-18.5, -4), (-22.5, -4), (-28.0, 13.0), (-26.8, 13.2), (-20.0, 0.5)]
    channel = (cq.Workplane("YZ").workplane(offset=-0.9).polyline(ch_pts).close().extrude(1.8)
               .translate((0, 0, Z_BOARD_TOP + H_TAIL - 2.0)))
    c = _cut(c.union(_cut(fin, inner), tol=0.003), channel)
    # screw holes + counterbores (all screws M2x10)
    c = _cut(c, cq.Workplane("XY").workplane(offset=Z_BOARD_TOP - 1).pushPoints(P3).circle(1.1).extrude(30))
    c = _cut(c, cq.Workplane("XY").workplane(offset=Z_BOARD_TOP + 5.0).pushPoints(P3).circle(2.1).extrude(30))
    # notches in the skirt for the USB plug and the battery leads
    def notch(x, y, w, h):
        ang = math.degrees(math.atan2(-1, 1))   # rear-right edge normal
        return (cq.Workplane("XY").box(12, w, h).rotate((0, 0, 0), (0, 0, 1), ang)
                .translate((x, y, Z_BOARD_TOP + h / 2 - 0.5)))
    for (x, y, w, h) in [(10.1, -10.1, 8.5, 5.0), (3.7, -18.1, 5.5, 4.2), (18.1, -3.7, 5.5, 4.2)]:
        c = _cut(c, notch(x + 4, y - 4, w, h))
    return c


def main(out):
    os.makedirs(out, exist_ok=True)
    fp, fc, cn = plate(PLATE_T_PRINT), plate(PLATE_T_CF), canopy()
    ex = cq.exporters.export
    ex(fp, f"{out}/frame_printed_PA12.stl", tolerance=0.01, angularTolerance=0.1)
    ex(fp, f"{out}/frame_printed_PA12.step")
    ex(fc, f"{out}/frame_carbon_2mm.step")
    ex(poly_to_wp(frame_2d(), -1, 1).section(-0.5), f"{out}/frame_carbon_2mm.dxf")
    ex(cn, f"{out}/canopy_TPU.stl", tolerance=0.01, angularTolerance=0.1)
    ex(cn, f"{out}/canopy_TPU.step")
    try:   # tidy tessellation seams so slicers see clean, watertight meshes
        import trimesh
        for f in ("frame_printed_PA12.stl", "canopy_TPU.stl"):
            m = trimesh.load(f"{out}/{f}"); m.merge_vertices(); trimesh.repair.fill_holes(m); trimesh.repair.fix_normals(m)
            m.export(f"{out}/{f}")
    except ImportError:
        pass
    v = lambda w: w.val().Volume() / 1000.0
    info = dict(prop_d=PROP_D, r_motor=round(R_MOTOR, 2), diag=round(DIAG, 2),
                g_printed_PA12=round(v(fp) * 1.01, 2), g_cf_2mm=round(v(fc) * 1.55, 2),
                g_canopy_TPU=round(v(cn) * 1.21, 2))
    json.dump(info, open(f"{out}/frame_info.json", "w"), indent=1)
    print(json.dumps(info))
    return fp, fc, cn


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "outputs"))
