"""Rip every unlocked track/via named in a DRC report's clearance-type violations.
usage: python3 ripdrc.py in.kicad_pcb drc.rpt out.kicad_pcb"""
import sys, re
import pcbnew
from shapely.geometry import LineString, Point
b = pcbnew.LoadBoard(sys.argv[1])
txt = open(sys.argv[2]).read()
KINDS = ("clearance", "hole_clearance", "shorting_items", "tracks_crossing", "copper_edge_clearance")
items = list(b.GetTracks())
geo = []
for t in items:
    if t.GetClass() == "PCB_VIA":
        geo.append((t, "via", Point(t.GetPosition().x / 1e6, t.GetPosition().y / 1e6).buffer(t.GetWidth() / 2e6)))
    else:
        a = (t.GetStart().x / 1e6, t.GetStart().y / 1e6); c = (t.GetEnd().x / 1e6, t.GetEnd().y / 1e6)
        geo.append((t, b.GetLayerName(t.GetLayer()), (LineString([a, c]) if a != c else Point(a)).buffer(t.GetWidth() / 2e6)))
rip = set()
for bl in re.split(r"\n(?=\[)", txt):
    m = re.match(r"\[(\w+)\]", bl)
    if not m or m.group(1) not in KINDS:
        continue
    for x, y, what, net, lay in re.findall(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): (Track|Via) \[([^\]]*)\] on ([^,\s]+)", bl):
        p = Point(float(x), float(y))
        best = None; ties = []
        for k, (t, l, g) in enumerate(geo):
            if t.GetNetname() != net or t.IsLocked():
                continue
            if what == "Via" and l != "via":
                continue
            if what == "Track" and l != lay:
                continue
            d = g.distance(p)
            if d < 0.02 and (best is None or d < best[0]):
                best = (d, k)
            if d < 1e-4:
                ties.append(k)
        if best:
            rip.add(best[1])
        rip.update(ties)
for k in rip:
    b.Remove(geo[k][0])
print("ripped", len(rip), "items")
b.Save(sys.argv[3])
