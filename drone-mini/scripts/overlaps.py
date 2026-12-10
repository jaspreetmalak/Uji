"""List courtyard overlaps per side and parts outside the board."""
import sys, pcbnew
def cy(fp):
    side = "B" if fp.IsFlipped() else "F"
    L = pcbnew.B_CrtYd if side == "B" else pcbnew.F_CrtYd
    xs = []
    for g in fp.GraphicalItems():
        if g.GetLayer() == L:
            r = g.GetBoundingBox()
            xs.append((r.GetX(), r.GetY(), r.GetRight(), r.GetBottom()))
    if not xs:
        for p in fp.Pads():
            r = p.GetBoundingBox(); xs.append((r.GetX(), r.GetY(), r.GetRight(), r.GetBottom()))
    x0 = min(a[0] for a in xs); y0 = min(a[1] for a in xs)
    x1 = max(a[2] for a in xs); y1 = max(a[3] for a in xs)
    return side, x0/1e6, y0/1e6, x1/1e6, y1/1e6
def run(f, S=30.0, quiet=False):
    b = pcbnew.LoadBoard(f)
    items = [(fp.GetReference(),) + cy(fp) for fp in b.GetFootprints()]
    bad = []
    for i in range(len(items)):
        r, s, x0, y0, x1, y1 = items[i]
        if r.startswith("H"):
            continue
        if r not in ("J3", "J5") and (x0 < -S/2 + 0.15 or y0 < -S/2 + 0.15 or x1 > S/2 - 0.15 or y1 > S/2 - 0.15):
            bad.append(("edge", r))
        for j in range(i+1, len(items)):
            r2, s2, a0, b0, a1, b1 = items[j]
            if s2 != s and not r2.startswith("H"):
                continue
            ox = min(x1, a1) - max(x0, a0); oy = min(y1, b1) - max(y0, b0)
            if ox > 0.01 and oy > 0.01:
                bad.append((s, r, r2, round(ox, 2), round(oy, 2)))
    if not quiet:
        for x in bad: print(x)
        print(len(bad), "problems")
    return bad
if __name__ == "__main__":
    run(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 30.0)
