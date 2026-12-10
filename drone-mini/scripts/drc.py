"""Refill the zones of a board and write a DRC report. usage: python3 drc.py in.kicad_pcb out.kicad_pcb drc.rpt"""
import sys, re, collections, shutil, os
import pcbnew
inp, outp, rpt = sys.argv[1:4]
pro = os.path.splitext(inp)[0] + ".kicad_pro"
if os.path.exists(pro) and inp != outp:
    shutil.copy(pro, os.path.splitext(outp)[0] + ".kicad_pro")
b = pcbnew.LoadBoard(inp)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(outp)
b = pcbnew.LoadBoard(outp)
pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
txt = open(rpt).read()
kinds = collections.Counter(re.findall(r"^\[(\w+)\]", txt, re.M))
print("DRC:", dict(kinds))
