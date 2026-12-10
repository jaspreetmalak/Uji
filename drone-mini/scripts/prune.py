"""Remove leftover track stubs and vias that carry no connection: an item goes only if its net keeps the
same number of islands without it. usage: python3 prune.py in.kicad_pcb out.kicad_pcb [size_mm]"""
import sys
import numpy as np
size = sys.argv[3] if len(sys.argv) > 3 else "34"
inp, outp = sys.argv[1], sys.argv[2]
sys.argv = [sys.argv[0], inp, outp, size]
import complete as C
import region as R  # noqa: F401  (reuses snapshot/undo)
import pcbnew


def main():
    b = pcbnew.LoadBoard(inp)
    C.refill(b)
    B = C.Board(b)
    removed = 0
    for sweep in range(6):
        n_sweep = 0
        # items with a free end: test every track/via whose net has more than its pads need
        for ii, it in enumerate(list(B.items)):
            if it is None:
                continue
            name = it.GetNetname()
            if name in ("GND", "+3V3", "VBAT"):
                continue
            # quick test: does one end touch nothing else of the net?
            if it.GetClass() == "PCB_VIA":
                pts = [it.GetPosition()]
            else:
                pts = [it.GetStart(), it.GetEnd()]
            k = B.nid[name]
            free = False
            for p in pts:
                x, y = p.x / 1e6, p.y / 1e6
                i, j = C.w2c(y), C.w2c(x)
                L = range(C.NL) if it.GetClass() == "PCB_VIA" else [C.SL.index(it.GetLayer())]
                touched = False
                for l in L:
                    blk = B.iid[l, max(0, i - 1):i + 2, max(0, j - 1):j + 2]
                    own = B.own[l, max(0, i - 1):i + 2, max(0, j - 1):j + 2]
                    base = B.base_own[l, max(0, i - 1):i + 2, max(0, j - 1):j + 2]
                    if ((own == k) & (blk != ii) & (blk >= 0)).any() or (base == k).any():
                        touched = True
                if not touched:
                    free = True
            if not free:
                continue
            before = R.joins(B, name)
            snap = R.snapshot(B, {name}, [ii])
            B.rip([ii])
            if R.joins(B, name) <= before:
                B.b.Remove(it); removed += 1; n_sweep += 1
            else:
                R.undo(B, snap)
        print("sweep", sweep, "removed", n_sweep, flush=True)
        if n_sweep == 0:
            break
    C.refill(b)
    b.Save(outp)
    print("removed", removed)


main()
