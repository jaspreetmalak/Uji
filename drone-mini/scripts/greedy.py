"""Greedy rip-up with undo: for each open join, route it through other nets' tracks, rip what it hits,
re-join the ripped nets without ripping, and keep the change only if the number of open joins drops.

usage: python3 greedy.py in.kicad_pcb out.kicad_pcb [size_mm]
"""
import sys, os, time
import numpy as np
size = sys.argv[3] if len(sys.argv) > 3 else "34"
inp, outp = sys.argv[1], sys.argv[2]
sys.argv = [sys.argv[0], inp, outp, size]
import complete as C
import pcbnew


def joins(B, name):
    lab = B.islands(name)
    return max(0, len(np.unique(lab[lab > 0])) - 1)


def soft_join(B, name, pen, hist):
    lab = B.islands(name)
    ids, cnt = np.unique(lab[lab > 0], return_counts=True)
    if len(ids) < 2:
        return None
    B.pen = pen
    for si in list(ids[np.argsort(-cnt)])[:2]:
        src = lab == si
        dst = (lab > 0) & ~src
        for w in C.width_for(name):
            for pad in (2.0, 6.0):
                p, hit = B.route_checked(name, src, dst, w, pad, soft=True, hist=hist)
                if p is not None:
                    return p, hit, w
    return None


def attempt(B, name, pen, hist, depth=2, accept_equal=False):
    lab = B.islands(name)
    ids, cnt = np.unique(lab[lab > 0], return_counts=True)
    if len(ids) < 2:
        return False
    B.pen = pen
    p = None
    for si in list(ids[np.argsort(-cnt)])[:2]:
        src = lab == si
        dst = (lab > 0) & ~src
        for w in C.width_for(name):
            for pad in (2.0, 6.0):
                p, hit = B.route_checked(name, src, dst, w, pad, soft=True, hist=hist)
                if p is not None:
                    break
            if p is not None:
                break
        if p is not None:
            break
    if p is None:
        return False
    if not hit:                      # clean path found: just take it
        before = joins(B, name)
        B.commit(name, p, w)
        return max(before - joins(B, name), 0) or False
    ripnets = set(B.items[ii].GetNetname() for ii in hit)
    if name in ripnets or any(n in ("GND", "+3V3", "VBAT") for n in ripnets) and len(hit) > 12:
        return False
    nets = ripnets | {name}
    before = sum(joins(B, n) for n in nets)
    # snapshot
    snap = dict(own=B.own.copy(), iid=B.iid.copy(), cu={n: B.copper[n].copy() for n in nets if n in B.copper},
                alive=[e[3] for e in B.G.e], halive=[h[4] for h in B.G.holes], vias=list(B.vias),
                holes=list(B.holes), n_items=len(B.items), ripped={ii: B.items[ii] for ii in hit})
    B.rip(hit)
    B.commit(name, p, w)
    for n in ripnets:
        C.join_net(B, n, hist=hist)
    C.join_net(B, name, hist=hist)
    # depth 2: ripped nets that still can't join may rip once more
    if depth > 1:
        for n in list(ripnets):
            if joins(B, n) == 0:
                continue
            r = soft_join(B, n, pen, hist)
            if r is None or not r[1]:
                continue
            p2, hit2, w2 = r
            more = set(B.items[ii].GetNetname() for ii in hit2)
            if more & {"GND", "+3V3", "VBAT"} and len(hit2) > 12:
                continue
            new = more - nets
            for m in new:
                if m in B.copper:
                    snap["cu"][m] = B.copper[m].copy()
            before += sum(joins(B, m) for m in new)
            nets |= more
            snap["ripped"].update({ii: B.items[ii] for ii in hit2})
            B.rip(hit2)
            B.commit(n, p2, w2)
            for m in more:
                C.join_net(B, m, hist=hist)
    after = sum(joins(B, n) for n in nets)
    if after < before or (accept_equal and after == before):
        for it in snap["ripped"].values():
            B.b.Remove(it)
        return max(before - after, 0) if after < before else -1
    # undo
    for ii in range(snap["n_items"], len(B.items)):
        B.b.Remove(B.objs[ii])
        B.items[ii] = None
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
    # restore by_iid for ripped items (kill() only flips flags, maps stay)
    B.vias = snap["vias"]; B.holes = snap["holes"]
    return 0


def main():
    t0 = time.time()
    b = pcbnew.LoadBoard(inp)
    C.refill(b)
    B = C.Board(b)
    hist = np.zeros((C.NL, C.N, C.N), np.float32)
    todo = C.open_nets(B)
    total = sum(n - 1 for _, n in todo)
    print("open joins", total, round(time.time() - t0, 1), "s", flush=True)
    import random
    random.seed(int(os.environ.get("SEED", 1)))
    sched = [(60.0, False), (25.0, False), (60.0, True), (25.0, True), (10.0, True), (60.0, True), (25.0, True), (10.0, True)]
    for rnd, (pen, eq) in enumerate(sched):
        gained = 0
        lst = C.open_nets(B); random.shuffle(lst)
        for name, _ in lst:
            for _k in range(3):
                g = attempt(B, name, pen, hist, depth=2, accept_equal=eq)
                if not g:
                    break
                if g > 0:
                    gained += g
                    print(f"  {name}: -{g}", flush=True)
                else:
                    break
        todo = C.open_nets(B)
        total = sum(n - 1 for _, n in todo)
        print(f"round {rnd} pen {pen}: gained {gained}, open joins {total}", round(time.time() - t0, 1), "s", flush=True)
        b.Save(outp)
    C.refill(b)
    b.Save(outp)
    print("final open:", C.open_nets(B))


if __name__ == "__main__":
    main()
