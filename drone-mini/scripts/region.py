"""Regional reroute: for each open join, rip every track and via in a box around it and re-route all the nets
that touched the box in several random orders (no ripping), keeping the best order if it lowers the open count.

usage: python3 region.py in.kicad_pcb out.kicad_pcb [size_mm] [trials]
"""
import sys, os, time, random
import numpy as np
size = sys.argv[3] if len(sys.argv) > 3 else "34"
TRIALS = int(sys.argv[4]) if len(sys.argv) > 4 else 12
inp, outp = sys.argv[1], sys.argv[2]
sys.argv = [sys.argv[0], inp, outp, size]
import complete as C
import pcbnew
from shapely.geometry import box as sbox

PLANES = {"GND", "+3V3", "VBAT"}


def joins(B, name):
    lab = B.islands(name)
    return max(0, len(np.unique(lab[lab > 0])) - 1)


def snapshot(B, nets, items):
    return dict(own=B.own.copy(), iid=B.iid.copy(), cu={n: B.copper[n].copy() for n in nets if n in B.copper},
                alive=[e[3] for e in B.G.e], halive=[h[4] for h in B.G.holes], vias=list(B.vias),
                holes=list(B.holes), n_items=len(B.items), ripped={ii: B.items[ii] for ii in items})


def undo(B, snap):
    for ii in range(snap["n_items"], len(B.items)):
        B.b.Remove(B.objs[ii]); B.items[ii] = None
    for ii, it in snap["ripped"].items():
        if ii < snap["n_items"]:
            B.items[ii] = it
    B.own[:] = snap["own"]; B.iid[:] = snap["iid"]
    for n, a in snap["cu"].items():
        B.copper[n][:] = a
    for k, a in enumerate(snap["alive"]):
        B.G.e[k][3] = a
    for k in range(len(snap["alive"]), len(B.G.e)):
        B.G.e[k][3] = False
    for k, a in enumerate(snap["halive"]):
        B.G.holes[k][4] = a
    for k in range(len(snap["halive"]), len(B.G.holes)):
        B.G.holes[k][4] = False
    B.vias = snap["vias"]; B.holes = snap["holes"]


def region_of(B, name, grow):
    lab = B.islands(name)
    z, y, x = np.nonzero(lab > 0)
    # box spanning the two islands closest to each other is overkill; use the whole net bbox, capped
    x0, x1 = C.c2w(x.min()) - grow, C.c2w(x.max()) + grow
    y0, y1 = C.c2w(y.min()) - grow, C.c2w(y.max()) + grow
    return x0, y0, x1, y1


def items_in(B, bx, keep_planes=True):
    g = sbox(*bx)
    out = []
    for ii, it in enumerate(B.items):
        if it is None:
            continue
        if keep_planes and it.GetNetname() in PLANES:
            continue
        for e in B.G.by_iid.get(ii, []):
            if B.G.e[e][3] and B.G.e[e][2].intersects(g):
                out.append(ii); break
    return out


def try_region(B, name, grow, trials):
    bx = region_of(B, name, grow)
    if (bx[2] - bx[0]) * (bx[3] - bx[1]) > 120:     # too large a box: skip
        return 0
    its = items_in(B, bx)
    nets = set(B.items[ii].GetNetname() for ii in its) | {name}
    before = sum(joins(B, n) for n in nets)
    best = None
    for t in range(trials):
        snap = snapshot(B, nets, its)
        B.rip(its)
        order = list(nets)
        random.shuffle(order)
        if t == 0:
            order.sort(key=lambda n: n != name)
        for n in order:
            C.join_net(B, n, pads=(2.0, 5.0))
        after = sum(joins(B, n) for n in nets)
        if after < before and (best is None or after < best[0]):
            if best is not None:
                pass
            best = (after, order)
        undo(B, snap)
        if best is not None and best[0] == 0:
            break
    if best is None:
        return 0
    # replay the best order (routing is deterministic for a given order)
    snap = snapshot(B, nets, its)
    B.rip(its)
    for n in best[1]:
        C.join_net(B, n, pads=(2.0, 5.0))
    after = sum(joins(B, n) for n in nets)
    if after < before:
        for ii, it in snap["ripped"].items():
            B.b.Remove(it)
        return before - after
    undo(B, snap)
    return 0


def main():
    random.seed(7)
    t0 = time.time()
    b = pcbnew.LoadBoard(inp)
    C.refill(b)
    B = C.Board(b)
    todo = C.open_nets(B)
    print("open joins", sum(n - 1 for _, n in todo), round(time.time() - t0, 1), "s", flush=True)
    for rnd, grow in enumerate((0.6, 1.2, 2.0)):
        gained = 0
        for name, _ in C.open_nets(B):
            if name in PLANES:
                continue
            t1 = time.time()
            g = try_region(B, name, grow, TRIALS)
            print(f"    {name} grow {grow}: -{g} ({time.time() - t1:.0f} s)", flush=True)
            if g:
                gained += g
                print(f"  {name}: -{g}", flush=True)
        todo = C.open_nets(B)
        print(f"round {rnd} grow {grow}: gained {gained}, open joins {sum(n - 1 for _, n in todo)}",
              round(time.time() - t0, 1), "s", flush=True)
        b.Save(outp)
    C.refill(b)
    b.Save(outp)
    print("final open:", C.open_nets(B))


if __name__ == "__main__":
    main()
