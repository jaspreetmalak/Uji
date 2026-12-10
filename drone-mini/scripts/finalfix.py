"""post-fixes from a DRC report: duplicate vias, dangling vias, starved thermals.
usage: python3 finalfix.py in.kicad_pcb drc.rpt out.kicad_pcb"""
import sys, re, math, pcbnew
M = 1e6
b = pcbnew.LoadBoard(sys.argv[1]); txt = open(sys.argv[2]).read()
V = pcbnew.VECTOR2I
blocks = re.split(r"\n(?=\[)", txt)
def pts(bl):
    return re.findall(r"@\(([-\d.]+) mm, ([-\d.]+) mm\): (.*)", bl)
vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
trks = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA"]
def via_at(x, y, net):
    best = None
    for v in vias:
        if v.GetNetname() != net: continue
        d = math.hypot(v.GetPosition().x / M - x, v.GetPosition().y / M - y)
        if d < 0.01 and (best is None or d < best[0]): best = (d, v)
    return best[1] if best else None
removed = set()
nv = nt = 0
for bl in blocks:
    kind = re.match(r"\[(\w+)\]", bl)
    kind = kind.group(1) if kind else ""
    P = pts(bl)
    if kind == "hole_near_hole" and len(P) == 2:
        nets = [re.search(r"Via \[([^\]]*)\]", p[2]) for p in P]
        if not all(nets) or nets[0].group(1) != nets[1].group(1): continue
        net = nets[0].group(1)
        va = via_at(float(P[0][0]), float(P[0][1]), net); vb = via_at(float(P[1][0]), float(P[1][1]), net)
        if not va or not vb or va is vb or id(va) in removed or id(vb) in removed: continue
        pa, pb = va.GetPosition(), vb.GetPosition()
        # keep va, move every track endpoint at vb onto va
        r = vb.GetWidth() / 2
        for t in trks:
            if t.GetNetname() != net: continue
            for get, set_ in ((t.GetStart, t.SetStart), (t.GetEnd, t.SetEnd)):
                q = get()
                if math.hypot(q.x - pb.x, q.y - pb.y) <= r:
                    set_(V(pa.x, pa.y))
        b.Remove(vb); removed.add(id(vb)); nv += 1
        print("merged via", net, (pb.x / M, pb.y / M), "->", (pa.x / M, pa.y / M))
    elif kind == "via_dangling":
        m = re.search(r"Via \[([^\]]*)\]", P[0][2]) if P else None
        if not m: continue
        v = via_at(float(P[0][0]), float(P[0][1]), m.group(1))
        if v and id(v) not in removed:
            b.Remove(v); removed.add(id(v)); nv += 1; print("removed dangling via", m.group(1))
    elif kind == "starved_thermal":
        for x, y, what in P:
            m = re.search(r"Pad (\S+) \[[^\]]*\] of (\S+)", what)
            if not m: continue
            f = b.FindFootprintByReference(m.group(2))
            for p in f.Pads():
                if p.GetNumber() == m.group(1):
                    p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL); nt += 1
                    print("solid zone connection", m.group(2), m.group(1))
b.Save(sys.argv[3]); print("vias", nv, "thermals", nt)
