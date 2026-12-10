"""Force nets through: soft-route each listed net, commit its path LOCKED, remove what it hit.
The ripped nets are left for a SOFT=1 complete.py pass to repair (it can't rip the locked path).
usage: python3 force.py in out NET1,NET2 [pen]"""
import sys
inp, outp, nets = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
pen = float(sys.argv[4]) if len(sys.argv) > 4 else 25.0
sys.argv = [sys.argv[0], inp, outp, __import__("os").environ.get("SIZE","34")]
import complete as C, pcbnew, numpy as np
b = pcbnew.LoadBoard(inp); C.refill(b); B = C.Board(b)
rm = []
for name in nets:
    for _ in range(6):
        lab = B.islands(name); ids, cnt = np.unique(lab[lab > 0], return_counts=True)
        if len(ids) < 2:
            break
        B.pen = pen
        got = None
        for si in list(ids[np.argsort(-cnt)])[:2]:
            src = lab == si; dst = (lab > 0) & ~src
            for w in C.width_for(name):
                for pad in (2.0, 6.0):
                    p, hit = B.route_checked(name, src, dst, w, pad, soft=True)
                    if p is not None:
                        got = (p, hit, w); break
                if got: break
            if got: break
        if not got:
            print(name, "no soft path"); break
        p, hit, w = got
        hitn = sorted(set(B.items[ii].GetNetname() for ii in hit))
        rm += [B.items[ii] for ii in hit]
        B.rip(hit)
        n0 = len(B.items)
        B.commit(name, p, w)
        for ii in range(n0, len(B.objs)):
            B.objs[ii].SetLocked(True); B._lock(B.objs[ii], ii)
        print(name, "forced; ripped", len(hit), "items of", hitn)
for it in rm:
    b.Remove(it)
C.refill(b); b.Save(outp)
