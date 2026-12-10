"""Remove dangling tracks and vias that DRC flags (leftovers from rip-up), then refill zones.
usage: python3 cleanup.py in.kicad_pcb out.kicad_pcb rounds"""
import sys, re, os, shutil
import pcbnew
inp, outp = sys.argv[1:3]
rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 4
pro = os.path.splitext(inp)[0] + ".kicad_pro"
if os.path.exists(pro) and inp != outp:
    shutil.copy(pro, os.path.splitext(outp)[0] + ".kicad_pro")
b = pcbnew.LoadBoard(inp)
rpt = outp + ".tmp.rpt"
for r in range(rounds):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = open(rpt).read()
    hits = re.findall(r"^\[(track_dangling|via_dangling)\].*\n.*\n\s+@\(([-\d.]+) mm, ([-\d.]+) mm\): (Track|Via) \[([^\]]*)\]", txt, re.M)
    rm = []
    for kind, x, y, typ, net in hits:
        p = pcbnew.VECTOR2I(pcbnew.FromMM(float(x)), pcbnew.FromMM(float(y)))
        for t in list(b.Tracks()):
            if t.GetNetname() != net:
                continue
            if (typ == "Via") != (t.GetClass() == "PCB_VIA"):
                continue
            if t.HitTest(p, pcbnew.FromMM(0.01)) and all(t.m_Uuid.AsString() != q.m_Uuid.AsString() for q in rm):
                rm.append(t); break
    print(f"round {r}: removing {len(rm)} dangling items")
    if not rm:
        break
    for t in rm:
        b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(outp)
os.remove(rpt)
