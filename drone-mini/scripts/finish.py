"""Add copper zones to a routed drone-mini board, fill them, and write a DRC report.
usage: python3 finish.py routed.kicad_pcb out.kicad_pcb drc.rpt"""
import sys, re, collections
import pcbnew
from pcbnew import FromMM as MM, VECTOR2I as V

S = 30.0


def zone(b, layer, netname, prio, inset=0.3, conn=pcbnew.ZONE_CONNECTION_FULL):
    net = b.FindNet(netname)
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNetCode(net.GetNetCode())
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(MM(0.15))
    z.SetMinThickness(MM(0.12))
    z.SetPadConnection(conn)
    z.SetThermalReliefGap(MM(0.2))
    z.SetThermalReliefSpokeWidth(MM(0.2))
    o = z.Outline()
    o.NewOutline()
    h = S / 2 - inset
    for x, y in [(-h, -h), (h, -h), (h, h), (-h, h)]:
        o.Append(MM(x), MM(y))
    b.Add(z)
    return z


def main(inp, outp, rpt):
    b = pcbnew.LoadBoard(inp)
    # full planes
    zone(b, pcbnew.In1_Cu, "GND", 0)
    zone(b, pcbnew.In3_Cu, "+3V3", 0)
    zone(b, pcbnew.In4_Cu, "VBAT", 0)
    # ground fill on the signal layers (thermal reliefs so the pads stay solderable)
    for l in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        zone(b, l, "GND", 0, conn=pcbnew.ZONE_CONNECTION_THERMAL)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(outp)
    pcbnew.WriteDRCReport(b, rpt, pcbnew.EDA_UNITS_MILLIMETRES, True)
    txt = open(rpt).read()
    kinds = collections.Counter(re.findall(r"^\[(\w+)\]", txt, re.M))
    unc = re.search(r"Found (\d+) unconnected", txt)
    print("DRC:", dict(kinds), "unconnected:", unc.group(1) if unc else "?")


if __name__ == "__main__":
    main(*sys.argv[1:4])
