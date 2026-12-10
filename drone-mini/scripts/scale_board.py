"""Spread a placed board to a bigger outline: scale footprint positions about the centre, keep mounting holes,
redraw the edge. usage: python3 scale_board.py in.kicad_pcb out.kicad_pcb new_size_mm"""
import sys, itertools
import pcbnew
from pcbnew import FromMM as MM, VECTOR2I as V

def main(inp, outp, size):
    S0, S1 = 30.0, float(size); k = S1 / S0
    b = pcbnew.LoadBoard(inp)
    fps = list(b.GetFootprints())
    for f in fps:
        if f.GetReference().startswith("H"): continue
        p = f.GetPosition(); f.SetPosition(V(int(p.x * k), int(p.y * k)))
    edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
    for d in edges: b.Remove(d)
    for t in list(b.GetTracks()): b.Remove(t)
    h, r = S1 / 2, 1.5
    def seg(a, c):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(V(MM(a[0]), MM(a[1]))); s.SetEnd(V(MM(c[0]), MM(c[1])))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
    def arc(cx, cy, mx, my, ex, ey):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(V(MM(cx), MM(cy)), V(MM(mx), MM(my)), V(MM(ex), MM(ey)))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
    seg((-h + r, -h), (h - r, -h)); seg((h, -h + r), (h, h - r)); seg((h - r, h), (-h + r, h)); seg((-h, h - r), (-h, -h + r))
    c = r * (1 - 0.7071)
    for sx, sy in itertools.product((-1, 1), (-1, 1)):
        arc(sx * (h - r), sy * h, sx * (h - c), sy * (h - c), sx * h, sy * (h - r))
    # push parts that now crowd a mounting hole straight away from it
    def cy(f): return f.GetCourtyard(pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd)
    holes = [f for f in b.GetFootprints() if f.GetReference().startswith("H")]
    others = [f for f in b.GetFootprints() if not f.GetReference().startswith("H")]
    def near_hole(f, hf, rad=MM(2.0)):
        hp = hf.GetPosition()
        for p in f.Pads():
            bb = p.GetBoundingBox()
            cx = min(max(hp.x, bb.GetLeft()), bb.GetRight()); cy_ = min(max(hp.y, bb.GetTop()), bb.GetBottom())
            if (cx - hp.x) ** 2 + (cy_ - hp.y) ** 2 < rad * rad: return True
        return False
    def side_layer(f): return pcbnew.B_Cu if f.IsFlipped() else pcbnew.F_Cu
    keepouts = [(g, z) for g in b.GetFootprints() for z in g.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowPads()]
    def pad_clash(f, g, gap=MM(0.15)):
        fb = f.GetBoundingBox(False, False); gb = g.GetBoundingBox(False, False)
        fb.Inflate(gap)
        if not fb.Intersects(gb): return False
        for p in f.Pads():
            if not p.IsOnLayer(side_layer(f)): continue
            pb = p.GetBoundingBox(); pb.Inflate(gap)
            for q in g.Pads():
                if q.IsOnLayer(side_layer(f)) and (q.GetNetCode() != p.GetNetCode() or p.GetNetCode() == 0) and pb.Intersects(q.GetBoundingBox()):
                    return True
        return False
    def in_keepout(f):
        for g, z in keepouts:
            if g.GetReference() == f.GetReference(): continue
            for p in f.Pads():
                for l in p.GetLayerSet().Seq():
                    if z.IsOnLayer(l) and z.Outline().Collide(p.GetPosition(), max(p.GetSize().x, p.GetSize().y) // 2):
                        return True
        return False
    def hits(f):
        if any(near_hole(f, h) for h in holes): return True
        if in_keepout(f): return True
        for g in others:
            if g.GetReference() != f.GetReference() and g.IsFlipped() == f.IsFlipped() and pad_clash(f, g): return True
        for g in others:
            if g.GetReference() == f.GetReference() or (g.IsFlipped() != f.IsFlipped() and not g.GetReference().startswith("H")): continue
            if cy(f).OutlineCount() and cy(g).OutlineCount() and cy(f).Collide(cy(g)): return True
        return False
    lim = MM(S1 / 2 - 0.3)
    def inside(f):
        for p in f.Pads():
            bb = p.GetBoundingBox()
            if max(abs(bb.GetLeft()), abs(bb.GetRight()), abs(bb.GetTop()), abs(bb.GetBottom())) > lim: return False
        return True
    for hf in holes:
        hp = hf.GetPosition()
        for f in others:
            if not near_hole(f, hf): continue
            p = f.GetPosition(); dx, dy = p.x - hp.x, p.y - hp.y; d = max((dx * dx + dy * dy) ** 0.5, 1)
            sx = -1 if p.x > 0 else 1; sy = -1 if p.y > 0 else 1
            dirs = [(dx / d, dy / d), (sx, 0), (0, sy), (sx * 0.7071, sy * 0.7071)]
            done = False
            for step in range(1, 40):
                for ux, uy in dirs:
                    f.SetPosition(V(int(p.x + ux * MM(0.1) * step), int(p.y + uy * MM(0.1) * step)))
                    if inside(f) and not hits(f): done = True; break
                if done: break
            if not done:
                best = None
                for ix in range(-60, 61, 2):
                    for iy in range(-60, 61, 2):
                        for rot in (None, 90):
                            if rot: f.SetOrientationDegrees(f.GetOrientationDegrees() + 90)
                            f.SetPosition(V(int(p.x + ix * MM(0.1)), int(p.y + iy * MM(0.1))))
                            ok = inside(f) and not hits(f)
                            if ok and (best is None or ix * ix + iy * iy < best[0]):
                                best = (ix * ix + iy * iy, ix, iy, f.GetOrientationDegrees())
                            if rot: f.SetOrientationDegrees(f.GetOrientationDegrees() - 90)
                if best:
                    f.SetOrientationDegrees(best[3]); f.SetPosition(V(int(p.x + best[1] * MM(0.1)), int(p.y + best[2] * MM(0.1))))
                    print("moved", f.GetReference(), round(best[0] ** 0.5 / 10, 2), "mm")
                else:
                    f.SetPosition(p); print("could not clear", f.GetReference())
    # any part that still clashes (pads too close, pads in another part's keepout): nearest free spot
    for f in others:
        if not hits(f): continue
        p = f.GetPosition(); best = None
        for r in range(1, 31):
            for ix in range(-r, r + 1):
                for iy in (-r, r) if abs(ix) != r else range(-r, r + 1):
                    f.SetPosition(V(int(p.x + ix * MM(0.1)), int(p.y + iy * MM(0.1))))
                    if inside(f) and not hits(f): best = (ix, iy); break
                if best: break
            if best: break
        if best: print("nudged", f.GetReference(), round((best[0] ** 2 + best[1] ** 2) ** 0.5 / 10, 2), "mm")
        else: f.SetPosition(p); print("still clashing", f.GetReference())
    # courtyard check against everything (bbox, same side or through-hole)
    bad = []
    for a, c2 in itertools.combinations(fps, 2):
        tha = a.GetReference().startswith("H"); thc = c2.GetReference().startswith("H")
        if a.IsFlipped() != c2.IsFlipped() and not (tha or thc): continue
        ca, cc = a.GetCourtyard(pcbnew.B_CrtYd if a.IsFlipped() else pcbnew.F_CrtYd), c2.GetCourtyard(pcbnew.B_CrtYd if c2.IsFlipped() else pcbnew.F_CrtYd)
        if ca.OutlineCount() and cc.OutlineCount() and ca.Collide(cc): bad.append((a.GetReference(), c2.GetReference()))
    b.Save(outp)
    print("courtyard overlaps:", bad)

if __name__ == "__main__":
    main(*sys.argv[1:4])
