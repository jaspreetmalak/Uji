"""Free the trapped ESC2/ESC4 gate lines.

ESC4: trim U1's west-column pad toes to 0.6 mm, slide the DRV U24 0.75 mm west (and C165/C162 0.1 mm) dragging
      the copper that touches it, then put vias in DRV pads 28/30 just outside U1's shadow.
ESC2: rip the ESC2 gate lines, NRST and anything in the way, then hand-place straight high-side lines, short
      stubs to vias in U5's pad-ring gap for the low sides and via-in-pad on U12 pins 13-15.
Hand-placed items are locked so the router routes around them.

usage: python3 fixgates.py in.kicad_pcb out.kicad_pcb
"""
import sys
import pcbnew
from shapely.geometry import LineString, Point

MM = 1e6
b = pcbnew.LoadBoard(sys.argv[1])
V = pcbnew.VECTOR2I


def mm(v):
    return v / MM


def vec(x, y):
    return V(int(round(x * MM)), int(round(y * MM)))


# ---------------------------------------------------------------- U1 west toe trim
U1 = [f for f in b.GetFootprints() if f.GetReference() == "U1"][0]
for p in U1.Pads():
    if mm(p.GetPosition().x) < -9.0 and p.GetSize().x > 0.8e6:
        p.SetSize(V(int(0.6e6), p.GetSize().y))
        p.SetPosition(V(int(-9.398e6), p.GetPosition().y))
        p.SetLocalCoord()


# ---------------------------------------------------------------- drag footprints
def drag(ref, dx):
    fp = [f for f in b.GetFootprints() if f.GetReference() == ref][0]
    pads = list(fp.Pads())
    cy = fp.GetCourtyard(pcbnew.B_CrtYd if fp.GetLayer() == pcbnew.B_Cu else pcbnew.F_CrtYd).BBox()
    moves = []           # (item, which, newpos)
    vias = []
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            pos = t.GetPosition()
            if cy.Contains(pos) and t.GetNetname() in [p.GetNetname() for p in pads]:
                vias.append(t)
    vpos = [(v.GetPosition(), v.GetWidth() / 2) for v in vias]
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            continue
        for which in ("s", "e"):
            pt = t.GetStart() if which == "s" else t.GetEnd()
            hit = any(p.IsOnLayer(t.GetLayer()) and p.GetNetname() == t.GetNetname() and p.HitTest(pt)
                      for p in pads)
            hit = hit or any((pt.x - q.x) ** 2 + (pt.y - q.y) ** 2 <= r * r and v.GetNetname() == t.GetNetname()
                             for (q, r), v in zip(vpos, vias))
            if hit:
                moves.append((t, which, V(pt.x + int(dx * MM), pt.y)))
    fp.SetPosition(V(fp.GetPosition().x + int(dx * MM), fp.GetPosition().y))
    for v in vias:
        v.SetPosition(V(v.GetPosition().x + int(dx * MM), v.GetPosition().y))
    for t, which, np_ in moves:
        (t.SetStart if which == "s" else t.SetEnd)(np_)
    print(f"dragged {ref} {dx:+.2f}: {len(vias)} vias, {len(moves)} track ends")


drag("C164", -0.06)
drag("C165", -0.26)
drag("C162", -0.20)
drag("R161", -0.10)
drag("U24", -0.75)
U24 = [f for f in b.GetFootprints() if f.GetReference() == "U24"][0]
PADXY = {p.GetNumber(): (mm(p.GetPosition().x), mm(p.GetPosition().y)) for p in U24.Pads()}

# ---------------------------------------------------------------- rip ESC2 gate copper + NRST
rip_nets = {"ESC2_INHA", "ESC2_INHB", "ESC2_INHC", "ESC2_INLA", "ESC2_INLB", "ESC2_INLC", "ESC2_NRST"}
n = 0
TOREMOVE = []
ALL = list(b.GetTracks())
for t in list(ALL):
    if t.GetNetname() in rip_nets:
        TOREMOVE.append(t); ALL.remove(t); n += 1
print("ripped", n, "ESC2 gate/NRST items")

# ---------------------------------------------------------------- new locked items
class _N(dict):
    def __missing__(self, k):
        return b.FindNet(k)
nets = _N()
new = []          # (kind, geom-args)


def add_via(x, y, net):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(vec(x, y)); v.SetWidth(int(0.4e6)); v.SetDrill(int(0.2e6))
    v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetNet(nets[net]); v.SetLocked(True)
    b.Add(v); new.append(("via", None, Point(x, y).buffer(0.2), net))


def add_path(pts, net, w=0.1, layer=pcbnew.B_Cu):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(vec(*a)); t.SetEnd(vec(*c)); t.SetWidth(int(w * MM)); t.SetLayer(layer)
        t.SetNet(nets[net]); t.SetLocked(True); b.Add(t)
    new.append(("track", layer, LineString(pts).buffer(w / 2), net))


# ESC4: vias in DRV pads 28 / 30, 0.34 mm west of U1's trimmed toe
for num, net in (("28", "ESC4_INLA"), ("30", "ESC4_INLB")):
    px, y = PADXY[num]
    add_via(-10.035, y, net)
    add_path([(-10.035, y), (px, y)], net)

# ESC2 (DRV U22 pads at y=-8.867, MCU U12 pins at y=-5.16 / x=3.80)
YD, YM = -8.867, -5.16
add_path([(6.32, YD), (6.32, -7.30), (5.98, -6.96), (5.98, YM)], "ESC2_INHA")
add_path([(5.32, YD), (5.32, -7.30), (5.48, -7.14), (5.48, YM)], "ESC2_INHB")
add_path([(4.32, YD), (4.32, -7.30), (4.98, -6.64), (4.98, YM)], "ESC2_INHC")
add_path([(5.82, YD), (5.82, -7.74)], "ESC2_INLA"); add_via(5.82, -7.74, "ESC2_INLA")
add_path([(4.82, YD), (4.82, -7.74)], "ESC2_INLB"); add_via(4.82, -7.74, "ESC2_INLB")
for y, net in ((-2.92, "ESC2_INLC"), (-3.47, "ESC2_INLB"), (-3.97, "ESC2_INLA")):
    add_via(4.17, y, net)
    add_path([(4.17, y), (3.80, y)], net)

# ---------------------------------------------------------------- clear other nets out of the way
CLR = 0.1
removed = {}
for t in list(ALL):
    if t.IsLocked():
        continue
    nm = t.GetNetname()
    if t.GetClass() == "PCB_VIA":
        g = Point(mm(t.GetPosition().x), mm(t.GetPosition().y)).buffer(t.GetWidth() / 2 / MM)
        lays = None
    else:
        a = (mm(t.GetStart().x), mm(t.GetStart().y)); c = (mm(t.GetEnd().x), mm(t.GetEnd().y))
        g = (LineString([a, c]) if a != c else Point(a)).buffer(t.GetWidth() / 2 / MM)
        lays = t.GetLayer()
    for kind, layer, geo, net in new:
        if net == nm:
            continue
        if kind == "track" and lays is not None and lays != layer:
            continue
        lim = CLR + (0.2 if (kind == "via" or lays is None) else 0.0)   # + hole clearance margin for vias
        if g.distance(geo) < lim:
            TOREMOVE.append(t); removed[nm] = removed.get(nm, 0) + 1
            break
print("cleared:", removed)
for t in TOREMOVE:
    b.Remove(t)
b.Save(sys.argv[2])
