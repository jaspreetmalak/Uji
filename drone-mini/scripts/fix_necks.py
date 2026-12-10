"""Widen Freerouting's neck-down stubs to the board's minimum track width where that stays clear.
usage: python3 fix_necks.py routed.kicad_pcb out.kicad_pcb size_mm  (a .kicad_pro with the rules must sit next to out)"""
import sys, re, shutil, os
import pcbnew, finish

def main(inp, outp, size):
    finish.S = float(size)
    b = pcbnew.LoadBoard(inp)
    MIN = b.GetDesignSettings().m_TrackMinWidth or pcbnew.FromMM(0.09)
    orig = {}
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_TRACK' and t.GetWidth() < MIN:
            orig[(t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)] = t.GetWidth(); t.SetWidth(MIN)
    b.Save(outp)
    tmp = outp.replace('.kicad_pcb', '_drc.kicad_pcb'); shutil.copy(outp.replace('.kicad_pcb', '.kicad_pro'), tmp.replace('.kicad_pcb', '.kicad_pro'))
    rpt = outp.replace('.kicad_pcb', '_drc.rpt')
    finish.main(outp, tmp, rpt)
    pts = []
    for blk in re.split(r'\n(?=\[)', open(rpt).read()):
        if blk.startswith(('[clearance]', '[hole_clearance]')):
            pts += [(float(m.group(1)), float(m.group(2))) for m in re.finditer(r'@\((-?[\d.]+) mm, (-?[\d.]+) mm\): Track', blk)]
    b = pcbnew.LoadBoard(outp); n = 0
    for t in b.GetTracks():
        k = (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)
        if t.GetClass() == 'PCB_TRACK' and k in orig and any(t.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)), pcbnew.FromMM(0.02)) for x, y in pts):
            t.SetWidth(orig[k]); n += 1
    b.Save(outp)
    for f in (tmp, tmp.replace('.kicad_pcb', '.kicad_pro')):
        if os.path.exists(f): os.remove(f)
    print(f"widened {len(orig) - n} of {len(orig)} narrow segments, left {n} narrow where widening would clash")

if __name__ == "__main__":
    main(*sys.argv[1:4])
