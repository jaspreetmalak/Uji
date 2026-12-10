"""Photo-style renders of the Kyoto-mini frame (Mitsuba 3 path tracer).
Run: python render.py [outdir]     (needs: pip install cadquery shapely trimesh mitsuba)"""
import math, os, sys, tempfile
import numpy as np, cadquery as cq, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frame as F
import mitsuba as mi
mi.set_variant("llvm_ad_rgb")

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "outputs")
TMP = tempfile.mkdtemp(prefix="kyoto_render_")
SPP = int(os.environ.get("SPP", 256))


def to_mesh(wp, tol=0.02, ang=0.12):
    v, t = (wp.val() if hasattr(wp, "val") else wp).tessellate(tol, ang)
    return trimesh.Trimesh(np.array([(p.x, p.y, p.z) for p in v]), np.array(t), process=True)


def write_ply(m, name, uv_scale=None, crease=35):
    m = trimesh.graph.smooth_shade(m, angle=math.radians(crease))
    v, f, n = m.vertices, m.faces, m.vertex_normals
    uv = None if uv_scale is None else v[:, :2] / uv_scale
    path = os.path.join(TMP, name + ".ply")
    props = ["x", "y", "z", "nx", "ny", "nz"] + (["u", "v"] if uv is not None else [])
    data = np.hstack([v, n] + ([uv] if uv is not None else [])).astype("<f4")
    with open(path, "wb") as fh:
        fh.write(("ply\nformat binary_little_endian 1.0\nelement vertex %d\n" % len(v)).encode())
        for p in props: fh.write(f"property float {p}\n".encode())
        fh.write(("element face %d\nproperty list uchar int vertex_indices\nend_header\n" % len(f)).encode())
        fh.write(data.tobytes())
        fc = np.hstack([np.full((len(f), 1), 3, "<u1").view("<u1"), f.astype("<i4").view("<u1").reshape(len(f), -1)])
        fh.write(fc.tobytes())
    return path


def twill_texture(path, n=1024, tow=16):
    """2x2 twill carbon weave, procedural."""
    y, x = np.mgrid[0:n, 0:n]
    cx, cy = (x // tow), (y // tow)
    warp = ((cx + cy) // 2) % 2 == 0
    fx, fy = (x % tow) / tow, (y % tow) / tow
    s = np.where(warp, np.sin(np.pi * fy), np.sin(np.pi * fx))
    streak = np.where(warp, np.sin(x * 2.1) * 0.5 + 0.5, np.sin(y * 2.1) * 0.5 + 0.5)
    g = 0.018 + 0.05 * s ** 2 * (0.75 + 0.25 * streak)
    img = np.repeat(g[:, :, None], 3, axis=2).astype(np.float32)
    mi.util.write_bitmap(path, img)
    return path


R = F.R_MOTOR
shapes = {}
def add(name, wp_or_mesh, bsdf, **kw):
    m = wp_or_mesh if isinstance(wp_or_mesh, trimesh.Trimesh) else to_mesh(wp_or_mesh)
    shapes[name] = {"type": "ply", "filename": write_ply(m, name, **kw), "bsdf": {"type": "twosided", "material": bsdf}}

def principled(rgb, rough=0.4, metallic=0.0, spec=0.5, clearcoat=0.0, tex=None):
    d = {"type": "principled", "roughness": rough, "metallic": metallic, "specular": spec}
    d["base_color"] = {"type": "bitmap", "filename": tex, "filter_type": "bilinear"} if tex else {"type": "rgb", "value": rgb}
    if clearcoat: d["clearcoat"] = clearcoat; d["clearcoat_gloss"] = 0.9
    return d

def build(variant):
    shapes.clear()
    if variant == "carbon":
        tex = twill_texture(os.path.join(TMP, "twill.png"))
        add("frame", F.plate(F.PLATE_T_CF), principled(None, 0.32, clearcoat=0.8, tex=tex), uv_scale=24.0, crease=25)
        zoff = 0.0
    else:
        add("frame", F.plate(F.PLATE_T_PRINT), principled([0.035, 0.035, 0.038], 0.65, spec=0.3), crease=25)
    # board (rotated 45 deg) with a few parts
    zb = F.STANDOFF
    brd = (cq.Workplane("XY").workplane(offset=zb).rect(F.BOARD, F.BOARD).extrude(F.BOARD_T)
           .edges("|Z").fillet(1.5).rotate((0, 0, 0), (0, 0, 1), 45))
    add("board", brd, principled([0.01, 0.06, 0.035], 0.35, spec=0.6))
    chips = cq.Workplane("XY")
    for (x, y, w, h) in [(-6, 4, 7, 7), (7, -5, 6, 6), (-9, -9, 5, 7), (10, 9, 4, 4), (0, 13, 9, 3)]:
        chips = chips.union(cq.Workplane("XY").workplane(offset=zb + F.BOARD_T).center(x, y).rect(w, h).extrude(0.9))
    add("chips", chips.rotate((0, 0, 0), (0, 0, 1), 45), principled([0.02, 0.02, 0.02], 0.5))
    st = cq.Workplane("XY").pushPoints(F.HOLES).circle(1.8).extrude(zb)
    add("standoffs", st, principled([0.85, 0.83, 0.78], 0.5))
    add("canopy", F.canopy(), principled([0.92, 0.30, 0.04], 0.55, spec=0.35), crease=40)
    # camera lens in the bezel
    cz = F.Z_BOARD_TOP + F.CAM_Z
    lens = (cq.Workplane("XZ").circle(3.4).extrude(-2.6).faces(">Y").workplane().circle(2.2).cutBlind(-0.6)
            .rotate((0, 0, 0), (1, 0, 0), F.CAM_TILT).translate((0, F.CAM_Y + 2.2 * math.cos(math.radians(F.CAM_TILT)), cz + 0.8)))
    add("lens", lens, principled([0.01, 0.01, 0.012], 0.08, spec=0.9))
    glass = (cq.Workplane("XZ").workplane(offset=-4.6).circle(2.2).extrude(-0.15)
             .rotate((0, 0, 0), (1, 0, 0), F.CAM_TILT).translate((0, F.CAM_Y, cz)))
    add("glass", glass, principled([0.03, 0.05, 0.12], 0.02, spec=1.0))
    # motors + props
    for i, a in enumerate(F.MOTOR_ANGLES):
        cx, cy = F.polar(R, a)
        base = cq.Workplane("XY").center(cx, cy).circle(6.6).extrude(1.6).edges(">Z").chamfer(0.4)
        bell = (cq.Workplane("XY").workplane(offset=1.9).center(cx, cy).circle(6.75).extrude(7.4)
                .edges(">Z").fillet(1.2))
        vents = cq.Workplane("XY").workplane(offset=8.6).center(cx, cy)
        for k in range(5):
            th = 72 * k + 18
            vents = vents.union(cq.Workplane("XY").workplane(offset=8.0)
                                .center(cx + 3.9 * math.cos(math.radians(th)), cy + 3.9 * math.sin(math.radians(th)))
                                .slot2D(3.2, 1.6, th + 90).extrude(3))
        bell = bell.cut(vents)
        ring = cq.Workplane("XY").workplane(offset=1.9).center(cx, cy).circle(6.8).circle(6.0).extrude(1.2)
        add(f"mbase{i}", base, principled([0.02, 0.02, 0.02], 0.5))
        add(f"bell{i}", bell, principled([0.42, 0.43, 0.46], 0.28, metallic=1.0), crease=50)
        add(f"ring{i}", ring, principled([0.85, 0.28, 0.05], 0.35, metallic=1.0))
        add(f"prop{i}", prop(cx, cy, 9.6, ccw=(a in (45, 225))), principled([0.06, 0.065, 0.075], 0.18, spec=0.6), crease=60)
    # battery + XT30 + strap
    bw, bl, bh = F.BATT
    zt = -(F.PLATE_T_CF if variant == "carbon" else F.PLATE_T_PRINT)
    batt = cq.Workplane("XY").box(bw, bl, bh).edges().fillet(1.6).translate((0, -2, zt - 0.6 - bh / 2))
    add("battery", batt, principled([0.03, 0.03, 0.035], 0.45, spec=0.4))
    label = cq.Workplane("XY").box(bw + 0.1, bl * 0.55, bh * 0.6).translate((0, -2, zt - 0.6 - bh / 2))
    add("label", label.intersect(batt.shell(0.05) if False else label), principled([0.05, 0.35, 0.12], 0.5))
    xt = cq.Workplane("XY").box(8.2, 5.6, 5.6).edges("|Y").fillet(0.8).translate((0, -2 - bl / 2 - 3.2, zt - 0.6 - bh / 2))
    add("xt30", xt, principled([0.95, 0.72, 0.05], 0.4))
    strap = (cq.Workplane("XY").rect(bw + 5.6, 10).rect(bw + 4.4, 10).extrude(1)
             .rotate((0, 0, 0), (1, 0, 0), 90).translate((0, 5, 0)))
    strap = cq.Workplane("XY").box(bw + 6.0, 9.6, bh + 2.2).cut(cq.Workplane("XY").box(bw + 4.0, 12, bh + 0.2)) \
        .translate((0, 0, zt - 0.6 - bh / 2 + 0.6))
    add("strap", strap, principled([0.02, 0.02, 0.02], 0.8, spec=0.2))


def prop(cx, cy, z, ccw=False):
    """3-blade 55.9 mm prop: smooth swept planform, thin section, pitched blade."""
    from shapely.geometry import Polygon
    rt = F.PROP_D / 2
    chord = [(2.0, 3.4), (5.0, 5.6), (9.0, 6.9), (14.0, 7.3), (19.0, 6.6), (23.0, 5.2), (rt - 1.2, 3.2)]
    lead = [(0.62 * c - 0.04 * (r - 2) ** 1.2, r) for r, c in chord]
    trail = [(-0.38 * c - 0.04 * (r - 2) ** 1.2, r) for r, c in chord]
    poly = Polygon(lead + trail[::-1]).buffer(1.4, resolution=32).buffer(-1.4, resolution=32)
    poly = poly.buffer(-0.6, resolution=32).buffer(0.6, resolution=32)
    f = cq.Face.makeFromWires(F._ring_wire(poly.exterior, -0.35, 0.3))
    blade = cq.Workplane("XY").add(cq.Solid.extrudeLinear(f, cq.Vector(0, 0, 0.7)))
    try:
        blade = blade.edges().fillet(0.3)
    except Exception:
        pass
    blade = blade.rotate((0, 0, 0), (0, 1, 0), -16 if ccw else 16)
    if ccw:
        blade = blade.mirror("YZ")
    p = cq.Workplane("XY").circle(2.9).extrude(4.6).translate((0, 0, -2.0)).edges().fillet(0.6)
    for k in range(3):
        p = p.union(blade.rotate((0, 0, 0), (0, 0, 1), 120 * k + 15))
    return p.translate((cx, cy, z + 2.0))


def scene(cam_origin, target, fov=30, w=1800, h=1200):
    d = {"type": "scene",
         "integrator": {"type": "path", "max_depth": 8},
         "sensor": {"type": "perspective", "fov": fov,
                    "to_world": mi.ScalarTransform4f().look_at(origin=cam_origin, target=target, up=[0, 0, 1]),
                    "film": {"type": "hdrfilm", "width": w, "height": h, "rfilter": {"type": "gaussian"}},
                    "sampler": {"type": "independent", "sample_count": SPP}},
         "env": {"type": "constant", "radiance": {"type": "rgb", "value": [0.38, 0.40, 0.43]}},
         "key": {"type": "rectangle", "to_world": mi.ScalarTransform4f().look_at(origin=[-70, 110, 210], target=[0, 0, 0], up=[0, 0, 1]) @ mi.ScalarTransform4f().scale([70, 70, 1]),
                 "emitter": {"type": "area", "radiance": {"type": "rgb", "value": [5.5, 5.4, 5.2]}}},
         "rim": {"type": "rectangle", "to_world": mi.ScalarTransform4f().look_at(origin=[-160, -150, 110], target=[0, 0, 0], up=[0, 0, 1]) @ mi.ScalarTransform4f().scale([40, 40, 1]),
                 "emitter": {"type": "area", "radiance": {"type": "rgb", "value": [3.0, 3.1, 3.3]}}},
         "floor": {"type": "rectangle", "to_world": mi.ScalarTransform4f().translate([0, 0, -18.5]) @ mi.ScalarTransform4f().scale([2000, 2000, 1]),
                   "bsdf": {"type": "principled", "base_color": {"type": "rgb", "value": [0.82, 0.83, 0.85]}, "roughness": 0.6, "specular": 0.25}}}
    d.update(shapes)
    return d


def shoot(name, origin, target, fov, up=(0, 0, 1)):
    sc = scene(origin, target, fov)
    sc["sensor"]["to_world"] = mi.ScalarTransform4f().look_at(origin=origin, target=target, up=list(up))
    img = mi.render(mi.load_dict(sc))
    arr = np.array(img)
    arr = arr / (1.0 + arr)                 # Reinhard tone map
    arr = np.clip(arr * 1.45, 0, 1) ** (1 / 2.2)
    mi.util.write_bitmap(os.path.join(OUT, name), (arr * 255).astype(np.uint8))
    print("wrote", name)


if __name__ == "__main__":
    which = sys.argv[2:] or ["carbon", "printed"]
    for v in which:
        build(v)
        shoot(f"render_{v}_hero.png", [150, 175, 115], [0, 4, 2], 26)
        if v == "carbon":
            shoot("render_carbon_front.png", [0, 230, 42], [0, 0, 4], 25)
            shoot("render_carbon_top.png", [0, 0, 330], [0, 0, 0], 25.5, up=(0, 1, 0))
