"""Quick PNG render of copper (F red, B blue), pads, vias and outline. usage: render.py board.kicad_pcb out.png [x0 y0 x1 y1]"""
import sys, pcbnew, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
b = pcbnew.LoadBoard(sys.argv[1])
fig, ax = plt.subplots(figsize=(25, 9), dpi=110)
def poly(item, layer, **kw):
    ps = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(ps, layer, 0, 5000)
    for k in range(ps.OutlineCount()):
        o = ps.Outline(k)
        ax.add_patch(Polygon([(o.CPoint(i).x/1e6, o.CPoint(i).y/1e6) for i in range(o.PointCount())], closed=True, **kw))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition(); ax.add_patch(Circle((p.x/1e6, p.y/1e6), t.GetWidth()/2e6, color="green", zorder=5))
        continue
    col = "red" if t.GetLayer() == pcbnew.F_Cu else "blue"
    ax.plot([t.GetStart().x/1e6, t.GetEnd().x/1e6], [t.GetStart().y/1e6, t.GetEnd().y/1e6], color=col, lw=t.GetWidth()/1e6*22*72/58, alpha=0.6, solid_capstyle="round", zorder=3)
for fp in b.GetFootprints():
    for p in fp.Pads():
        L = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.B_Cu
        poly(p, L, color="orange" if L == pcbnew.F_Cu else "cyan", alpha=0.8, zorder=2)
    bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
    ax.text(fp.GetPosition().x/1e6, fp.GetPosition().y/1e6, fp.GetReference(), fontsize=7, ha="center", zorder=6)
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        ax.plot([d.GetStart().x/1e6, d.GetEnd().x/1e6], [d.GetStart().y/1e6, d.GetEnd().y/1e6], "k-")
for z in b.Zones():
    if z.GetIsRuleArea():
        o = z.Outline().Outline(0)
        ax.add_patch(Polygon([(o.CPoint(i).x/1e6, o.CPoint(i).y/1e6) for i in range(o.PointCount())], fill=False, ls="--", ec="purple"))
if len(sys.argv) > 6:
    x0, y0, x1, y1 = map(float, sys.argv[3:7]); ax.set_xlim(x0, x1); ax.set_ylim(y1, y0)
else:
    ax.set_xlim(-33, 33); ax.set_ylim(12, -12)
ax.set_aspect("equal"); ax.grid(alpha=0.2)
plt.tight_layout(); plt.savefig(sys.argv[2])
