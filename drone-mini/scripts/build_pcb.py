"""Build drone_mini.kicad_pcb from design.py + placement.py (no routing)."""
import sys, importlib, math
import pcbnew
import fplib, design, tables
from pcbnew import FromMM as MM, VECTOR2I as V

S = 30.0          # board edge length (mm)
HOLE = 25.5 / 2   # mounting hole offset from centre


def mkboard(parts, place, out):
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(6)
    ds = b.GetDesignSettings()
    ds.m_TrackMinWidth = MM(0.09)
    ds.m_MinClearance = MM(0.1)
    ds.m_ViasMinSize = MM(0.4)
    ds.m_MinThroughDrill = MM(0.2)
    ds.m_ViasMinAnnularWidth = MM(0.1)
    ds.m_CopperEdgeClearance = MM(0.25)
    ds.m_HoleClearance = MM(0.2)
    ds.m_HoleToHoleMin = MM(0.25)
    ds.m_SolderMaskMinWidth = MM(0.0)
    nc = ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(MM(0.1)); nc.SetTrackWidth(MM(0.1))
    nc.SetViaDiameter(MM(0.4)); nc.SetViaDrill(MM(0.2))
    for lid, name in [(pcbnew.In1_Cu, "GND"), (pcbnew.In2_Cu, "SIG2"), (pcbnew.In3_Cu, "SIG3"),
                      (pcbnew.In4_Cu, "PWR")]:
        b.SetLayerName(lid, name)

    nets = {}
    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(b, n)
            b.Add(ni)
            nets[n] = ni
        return nets[n]

    for p in parts:
        fp = fplib.load(b, *p["fp"])
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        b.Add(fp)
        for pad in fp.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n is None and pad.GetNumber() == "":
                continue
            if n:
                pad.SetNet(net(n))
        x, y, rot, side = place.get(p["ref"], (60, 0, 0, "F"))
        fp.SetPosition(V(MM(x), MM(y)))
        if side == "B":
            fp.Flip(fp.GetPosition(), False)
        fp.SetOrientationDegrees(rot)
    # outline: rounded square
    r = 1.5
    h = S / 2
    def seg(a, c):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(MM(a[0]), MM(a[1]))); s.SetEnd(V(MM(c[0]), MM(c[1])))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
    def arc(cx, cy, a0):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(V(MM(cx), MM(cy)))
        s.SetStart(V(MM(cx + r * math.cos(math.radians(a0))), MM(cy + r * math.sin(math.radians(a0)))))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
    seg((-h + r, -h), (h - r, -h)); seg((h, -h + r), (h, h - r))
    seg((h - r, h), (-h + r, h)); seg((-h, h - r), (-h, -h + r))
    arc(h - r, -h + r, 270); arc(h - r, h - r, 0); arc(-h + r, h - r, 90); arc(-h + r, -h + r, 180)
    b.Save(out)
    return b


if __name__ == "__main__":
    import placement
    parts = design.finalize(tables.FC, tables.CAM)
    out = sys.argv[1] if len(sys.argv) > 1 else "drone_mini.kicad_pcb"
    place = placement.P
    if "--fixed" in sys.argv:
        import placement_fixed
        place = placement_fixed.P
    mkboard(parts, place, out)
