import sys, pcbnew, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
from matplotlib.collections import LineCollection, PatchCollection
M=1e6
b=pcbnew.LoadBoard(sys.argv[1]); out=sys.argv[2]
def poly_pts(ps):
    res=[]
    for i in range(ps.OutlineCount()):
        o=ps.Outline(i); res.append([(o.CPoint(k).x/M,o.CPoint(k).y/M) for k in range(o.PointCount())])
    return res
fig,axs=plt.subplots(1,2,figsize=(16,8.4),facecolor="#111")
for ax,(side,L,col,mir,title) in zip(axs,[("F",pcbnew.F_Cu,"#e8b04a",False,"Top"),("B",pcbnew.B_Cu,"#5fb3e8",True,"Bottom (seen from below)")]):
    ax.set_facecolor("#0b3d1e"); ax.set_aspect("equal"); ax.axis("off"); ax.set_title(title,color="w",fontsize=14)
    # board
    e=pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(e)
    for pts in poly_pts(e): ax.add_patch(Polygon(pts,closed=True,fc="#14532d",ec="#ccc",lw=1.2,zorder=0))
    # inner/other-side tracks faint
    segs=[];segs2=[];ws=[];ws2=[]
    for t in b.GetTracks():
        if t.GetClass()=="PCB_VIA": continue
        s=((t.GetStart().x/M,t.GetStart().y/M),(t.GetEnd().x/M,t.GetEnd().y/M))
        if t.GetLayer()==L: segs.append(s); ws.append(t.GetWidth()/M*14)
        else: segs2.append(s); ws2.append(t.GetWidth()/M*12)
    ax.add_collection(LineCollection(segs2,linewidths=ws2,colors="#2f6b45",zorder=1,capstyle="round"))
    ax.add_collection(LineCollection(segs,linewidths=ws,colors=col,zorder=3,capstyle="round"))
    # pads
    pats=[]
    for f in b.GetFootprints():
        for p in f.Pads():
            if not p.IsOnLayer(L): continue
            ps=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps,L,0,2000)
            for pts in poly_pts(ps): pats.append(Polygon(pts,closed=True))
        if f.IsFlipped()==(side=="B"):
            cy=f.GetCourtyard(pcbnew.F_CrtYd if side=="F" else pcbnew.B_CrtYd)
            for pts in poly_pts(cy): ax.add_patch(Polygon(pts,closed=True,fill=False,ec="#ffffff55",lw=0.6,zorder=2))
            bb=f.GetBoundingBox(False,False)
            if bb.GetWidth()/M>2.2 and f.GetReference()[0] in "UJ":
                ax.text(f.GetPosition().x/M,f.GetPosition().y/M,f.GetReference(),color="w",fontsize=7,ha="center",va="center",zorder=6,
                        transform=ax.transData)
    ax.add_collection(PatchCollection(pats,fc="#d9d9d9",ec="none",zorder=4))
    # vias
    vp=[Circle((t.GetPosition().x/M,t.GetPosition().y/M),t.GetWidth()/2e6) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
    ax.add_collection(PatchCollection(vp,fc="#bbb",ec="none",zorder=5))
    hp=[Circle((t.GetPosition().x/M,t.GetPosition().y/M),t.GetDrillValue()/2e6) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetDrillSize().x>0: hp.append(Circle((p.GetPosition().x/M,p.GetPosition().y/M),p.GetDrillSize().x/2e6))
    ax.add_collection(PatchCollection(hp,fc="#111",ec="none",zorder=6))
    ax.set_xlim(19.5,-19.5) if mir else ax.set_xlim(-19.5,19.5); ax.set_ylim(19.5,-19.5)
    if mir:
        for tx in ax.texts: pass
plt.tight_layout(); plt.savefig(out,dpi=170,facecolor=fig.get_facecolor())
