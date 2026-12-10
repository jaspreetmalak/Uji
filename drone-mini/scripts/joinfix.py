"""Join DRC 'unconnected_items' pairs with a short legal hop (track, or track+via+track).
python3 joinfix.py in.kicad_pcb drc.rpt out.kicad_pcb"""
import sys, os, re, itertools
inp, rpt, outp = sys.argv[1:4]
sys.argv = [sys.argv[0], inp, "/dev/null", os.environ.get("SIZE", "38")]
import complete as C, pcbnew, numpy as np
b = pcbnew.LoadBoard(inp); C.refill(b); B = C.Board(b)
KID = [0, 1, 2, 3, 4, 31]
LN = {b.GetLayerName(k): i for i, k in enumerate(KID)}
txt = open(rpt).read()
pairs = []
for bl in re.split(r'\n(?=\[)', txt):
    if not bl.startswith('[unconnected_items]'):
        continue
    it = re.findall(r'@\(([-\d.]+) mm, ([-\d.]+) mm\): (Track|Via|Pad) .*?\[([^\]]*)\].*? on ([\w.]+)', bl)
    if len(it) != 2:
        print("skip", bl.splitlines()[0]); continue
    pairs.append(it)
MM = 1e6; V = pcbnew.VECTOR2I
def layers_of(kind, lname):
    if kind == "Track": return [LN[lname]]
    return list(range(6)) if kind == "Via" else [LN[lname]] if lname in LN else [0, 5]
done = 0
for (x1, y1, k1, n1, l1), (x2, y2, k2, n2, l2) in pairs:
    net = n1
    p1, p2 = (float(x1), float(y1)), (float(x2), float(y2))
    best = None
    for la in layers_of(k1, l1):
        for lb in layers_of(k2, l2):
            if la == lb:
                segs = [(la, p1, p2, 0.1)]
                bs, bv, hit = B.G.check(net, segs, [], True)
                if not bs:
                    L = np.hypot(p1[0]-p2[0], p1[1]-p2[1]) + 5*len(hit)
                    if best is None or L < best[0]: best = (L, segs, [], hit)
                continue
            cx, cy = (p1[0]+p2[0])/2, (p1[1]+p2[1])/2
            for dx, dy in itertools.product(np.arange(-0.8, 0.81, 0.05), repeat=2):
                v = (round(cx+dx, 3), round(cy+dy, 3))
                segs = [s for s in [(la, p1, v, 0.1), (lb, v, p2, 0.1)] if np.hypot(s[1][0]-s[2][0], s[1][1]-s[2][1]) > 1e-3]
                bs, bv, hit = B.G.check(net, segs, [v], True)
                if not bs and not bv:
                    L = sum(np.hypot(s[1][0]-s[2][0], s[1][1]-s[2][1]) for s in segs) + 5*len(hit)
                    if best is None or L < best[0]: best = (L, segs, [v], hit)
    if best is None:
        print("no hop", net, p1, l1, p2, l2); continue
    rm = [B.items[i] for i in best[3] if B.items[i] is not None]
    B.rip(list(best[3]))
    for t in rm:
        try: b.Remove(t)
        except Exception: pass
    nc = b.FindNet(net)
    for la, a, c, w in best[1]:
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(int(a[0]*MM), int(a[1]*MM))); t.SetEnd(V(int(c[0]*MM), int(c[1]*MM)))
        t.SetWidth(int(w*MM)); t.SetLayer(KID[la]); t.SetNet(nc); b.Add(t)
    for v in best[2]:
        t = pcbnew.PCB_VIA(b); t.SetPosition(V(int(v[0]*MM), int(v[1]*MM))); t.SetDrill(int(0.2*MM)); t.SetWidth(int(0.35*MM)); t.SetNet(nc); b.Add(t)
    B.commit(net, best[1], best[2]) if hasattr(B, "commit") and False else None
    done += 1
    print("joined", net, round(best[0], 3), "via" if best[2] else "", "ripped", sorted(set(t.GetNetname() for t in rm)))
b.Save(outp); print("joined", done, "of", len(pairs))
