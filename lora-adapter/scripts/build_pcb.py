"""Build the placed (unrouted) lora_adapter.kicad_pcb from design.py.
usage: python3 build_pcb.py out.kicad_pcb"""
import sys, os, math
import pcbnew
from pcbnew import FromMM as MM, VECTOR2I as V
import design

HERE = os.path.dirname(os.path.abspath(__file__))
PROJLIB = os.path.join(HERE, "..", "kicad", "lora_adapter.pretty")
KL = "/usr/share/kicad/footprints"


def load(lib, name):
    path = PROJLIB if lib == "lora_adapter" else os.path.join(KL, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit(f"footprint not found: {lib}:{name}")
    return fp


def rule_area(b, rect, layers, name, tracks=True):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(tracks); z.SetDoNotAllowVias(True); z.SetDoNotAllowCopperPour(True)
    z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetZoneName(name)
    o = z.Outline(); o.NewOutline()
    x0, y0, x1, y1 = rect
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        o.Append(MM(x), MM(y))
    b.Add(z)


def mkboard(out):
    b = pcbnew.BOARD()
    b.SetCopperLayerCount(4)
    b.SetLayerName(pcbnew.In1_Cu, "GND")
    b.SetLayerName(pcbnew.In2_Cu, "3V3")
    ds = b.GetDesignSettings()
    ds.m_TrackMinWidth = MM(0.127)
    ds.m_MinClearance = MM(0.1)   # JLC 4-layer min 0.09 mm; only the plug pads go below 0.13
    ds.m_ViasMinSize = MM(0.5)
    ds.m_MinThroughDrill = MM(0.3)
    ds.m_ViasMinAnnularWidth = MM(0.1)
    ds.m_CopperEdgeClearance = MM(0.3)
    ds.m_HoleClearance = MM(0.2)
    ds.m_HoleToHoleMin = MM(0.25)
    ds.m_SolderMaskMinWidth = MM(0.0)
    ds.SetBoardThickness(MM(0.8))
    nc = ds.m_NetSettings.m_DefaultNetClass
    nc.SetClearance(MM(0.13)); nc.SetTrackWidth(MM(0.15))
    nc.SetViaDiameter(MM(0.5)); nc.SetViaDrill(MM(0.3))

    nets = {}

    def net(n):
        if n not in nets:
            ni = pcbnew.NETINFO_ITEM(b, n)
            b.Add(ni)
            nets[n] = ni
        return nets[n]

    for p in design.finalize():
        fp = load(*p["fp"])
        fp.SetFPID(pcbnew.LIB_ID(p["fp"][0], p["fp"][1]))
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        fp.Value().SetVisible(False)
        if p["ref"] == "J1":
            fp.SetLocalClearance(MM(0.1))   # plug pads are 0.12 mm apart (JLC 4-layer min 0.09)
        b.Add(fp)
        for pad in fp.Pads():
            n = p["pins"].get(pad.GetNumber())
            if n:
                pad.SetNet(net(n))
        x, y, rot, side = design.P[p["ref"]]
        fp.SetPosition(V(MM(x), MM(y)))
        if side == "B":
            fp.Flip(fp.GetPosition(), False)
        fp.SetOrientationDegrees(rot)
        # silkscreen reference: small, on the part
        r = fp.Reference()
        r.SetTextSize(V(MM(0.6), MM(0.6))); r.SetTextThickness(MM(0.1))
        r.SetVisible(False)
        # drop footprint silk that would hang past the board edge (USB mouth, antenna end)
        B = design.BOARD
        for g in list(fp.GraphicalItems()):
            if g.GetLayer() != pcbnew.F_SilkS:
                continue
            bb = g.GetBoundingBox()
            if (bb.GetLeft() < MM(B["x0"] + 0.2) or bb.GetRight() > MM(B["x1"] - 0.2) or
                    bb.GetTop() < MM(B["y0"] + 0.2) or bb.GetBottom() > MM(B["y1"] - 0.2)):
                fp.Remove(g)

    # outline: rounded rectangle
    B = design.BOARD
    x0, x1, y0, y1, rr = B["x0"], B["x1"], B["y0"], B["y1"], B["r"]

    def seg(a, c):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(V(MM(a[0]), MM(a[1]))); s.SetEnd(V(MM(c[0]), MM(c[1])))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)

    def arc(cx, cy, a0):
        s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetCenter(V(MM(cx), MM(cy)))
        s.SetStart(V(MM(cx + rr * math.cos(math.radians(a0))), MM(cy + rr * math.sin(math.radians(a0)))))
        s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(90, pcbnew.DEGREES_T), True)
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
    seg((x0 + rr, y0), (x1 - rr, y0)); seg((x1, y0 + rr), (x1, y1 - rr))
    seg((x1 - rr, y1), (x0 + rr, y1)); seg((x0, y1 - rr), (x0, y0 + rr))
    arc(x1 - rr, y0 + rr, 270); arc(x1 - rr, y1 - rr, 0); arc(x0 + rr, y1 - rr, 90); arc(x0 + rr, y0 + rr, 180)

    allcu = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu]
    for i, r in enumerate(design.KEEP_ALL):
        rule_area(b, r, allcu, f"ANT_KEEPOUT_{i}")
    if hasattr(design, "ANT_CLEAR"):   # 915 MHz antenna end: nothing on the inner/bottom layers, only the feed on top
        rule_area(b, design.ANT_CLEAR, [pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu], "ANT915_CLEAR")
        rule_area(b, design.ANT_CLEAR, [pcbnew.F_Cu], "ANT915_CLEAR_TOP", tracks=False)

    # silkscreen labels
    def text(s, x, y, size=0.8):
        size = max(size, 0.8)
        t = pcbnew.PCB_TEXT(b)
        t.SetText(s); t.SetPosition(V(MM(x), MM(y))); t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(V(MM(size), MM(size))); t.SetTextThickness(MM(0.12)); b.Add(t)
    for ref, lab in [("P1", "5V"), ("P2", "G"), ("P3", "TX"), ("P4", "RX")]:
        x, y = design.P[ref][:2]
        text(lab, x, y - 1.75, 0.8)
    text("BOOT", -15.2, 7.8, 0.8)
    text("915 ANT", 28.0, 4.0, 0.8)
    b.Save(out)
    return b


if __name__ == "__main__":
    mkboard(sys.argv[1] if len(sys.argv) > 1 else "lora_adapter_placed.kicad_pcb")
