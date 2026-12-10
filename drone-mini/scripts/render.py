"""Matplotlib render of a drone_mini board: pads, courtyards, refs, tracks, vias."""
import sys, pcbnew, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, Rectangle
U = 1e-6
LC = {pcbnew.F_Cu: "#d03030", pcbnew.B_Cu: "#3060d0", pcbnew.In2_Cu: "#c0a000", pcbnew.In3_Cu: "#20a060",
      pcbnew.In1_Cu: "#888888", pcbnew.In4_Cu: "#aa55aa"}

def poly_xy(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i)
        out.append([(o.CPoint(k).x * U, o.CPoint(k).y * U) for k in range(o.PointCount())])
    return out

def render(pcbfile, png, side="both", labels=True, layers=None, title=""):
    b = pcbnew.LoadBoard(pcbfile)
    fig, ax = plt.subplots(figsize=(14, 14), dpi=110)
    bb = b.GetBoardEdgesBoundingBox()
    for d in b.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            if d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
                ax.plot([d.GetStart().x*U, d.GetEnd().x*U], [d.GetStart().y*U, d.GetEnd().y*U], "k-", lw=1)
    sides = {"both": (pcbnew.F_Cu, pcbnew.B_Cu), "F": (pcbnew.F_Cu,), "B": (pcbnew.B_Cu,)}[side]
    if layers is None:
        layers = [pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.B_Cu]
    for z in b.Zones():
        if z.GetLayer() in layers and z.IsFilled():
            for pts in poly_xy(z.GetFilledPolysList(z.GetLayer())):
                ax.add_patch(Polygon(pts, closed=True, fc=LC.get(z.GetLayer(), "#999"), alpha=0.15, ec="none"))
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA":
            ax.add_patch(Circle((t.GetPosition().x*U, t.GetPosition().y*U), t.GetWidth()*U/2, fc="#444", ec="none", alpha=0.8))
        elif t.GetLayer() in layers:
            ax.plot([t.GetStart().x*U, t.GetEnd().x*U], [t.GetStart().y*U, t.GetEnd().y*U], "-",
                    color=LC[t.GetLayer()], lw=max(0.5, t.GetWidth()*U*28), alpha=0.85, solid_capstyle="round")
    for fp in b.GetFootprints():
        fl = fp.GetLayer()
        if fl not in sides and not (fp.GetReference().startswith("H")):
            continue
        for pad in fp.Pads():
            for L in (pcbnew.F_Cu, pcbnew.B_Cu):
                if pad.IsOnLayer(L) and L in sides:
                    try:
                        sp = pcbnew.SHAPE_POLY_SET(); pad.TransformShapeToPolygon(sp, L, 0, 5000)
                        for pts in poly_xy(sp):
                            ax.add_patch(Polygon(pts, closed=True, fc=LC[L], alpha=0.55 if fl == L else 0.3, ec="none"))
                    except Exception as e:
                        pass
            if pad.GetDrillSize().x > 0:
                ax.add_patch(Circle((pad.GetPosition().x*U, pad.GetPosition().y*U), pad.GetDrillSize().x*U/2, fc="white", ec="k", lw=0.3))
        cy = fp.GetCourtyard(pcbnew.F_CrtYd if fl == pcbnew.F_Cu else pcbnew.B_CrtYd)
        for pts in poly_xy(cy):
            ax.add_patch(Polygon(pts, closed=True, fill=False, ec="#00a0a0" if fl == pcbnew.F_Cu else "#a000a0", lw=0.6))
        if labels:
            p = fp.GetPosition()
            ax.text(p.x*U, p.y*U, fp.GetReference(), fontsize=6, ha="center", va="center",
                    color="k" if fl == pcbnew.F_Cu else "#5000a0")
    ax.set_aspect("equal"); ax.invert_yaxis()
    s = 16
    ax.set_xlim(-s, s); ax.set_ylim(s, -s); ax.grid(True, lw=0.2)
    ax.set_title(title or f"{pcbfile} side={side}")
    fig.savefig(png, bbox_inches="tight"); plt.close(fig)

if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "both")
