"""Add copper zones to the routed lora_adapter board, fill them, and write a DRC report.
usage: python3 finish.py routed.kicad_pcb out.kicad_pcb drc.rpt"""
import sys, re, collections
import pcbnew
from pcbnew import FromMM as MM
import design


def zone(b, layer, netname, prio, inset=0.3, conn=pcbnew.ZONE_CONNECTION_FULL):
    net = b.FindNet(netname)
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNetCode(net.GetNetCode())
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.15))
    z.SetPadConnection(conn)
    z.SetThermalReliefGap(MM(0.25))
    z.SetThermalReliefSpokeWidth(MM(0.25))
    o = z.Outline()
    o.NewOutline()
    B = design.BOARD
    x0, x1, y0, y1 = B["x0"] + inset, B["x1"] - inset, B["y0"] + inset, B["y1"] - inset
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        o.Append(MM(x), MM(y))
    b.Add(z)
    return z


def main(inp, outp, rpt):
    b = pcbnew.LoadBoard(inp)
    zone(b, pcbnew.In1_Cu, "GND", 0)
    zone(b, pcbnew.In2_Cu, "+3V3", 0)
    for l in (pcbnew.F_Cu, pcbnew.B_Cu):
        zone(b, l, "GND", 0, conn=pcbnew.ZONE_CONNECTION_THERMAL)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(outp)
    pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
    # pads that only get one thermal spoke (boxed in by neighbours): connect them solid
    txt = open(rpt).read()
    starved = re.findall(r"Pad (\S+) \[GND\] of (\S+) on", "\n".join(
        blk for blk in txt.split("\n[") if blk.startswith("starved_thermal")))
    if starved:
        for num, ref in starved:
            fp = b.FindFootprintByReference(ref)
            for p in fp.Pads():
                if p.GetNumber() == num:
                    p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        pcbnew.ZONE_FILLER(b).Fill(b.Zones())
        b.Save(outp)
        pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
        print("solid-connected:", starved)
    txt = open(rpt).read()
    kinds = collections.Counter(re.findall(r"^\[(\w+)\]", txt, re.M))
    unc = re.search(r"Found (\d+) unconnected", txt)
    print("DRC:", dict(kinds), "unconnected:", unc.group(1) if unc else "?")


if __name__ == "__main__":
    main(*sys.argv[1:4])
