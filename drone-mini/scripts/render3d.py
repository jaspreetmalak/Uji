"""2.5D isometric render of the board, top and bottom. usage: render3d.py board.kicad_pcb out.png"""
import sys, math, io, pcbnew, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.transforms import Affine2D
M=1e6; E=19.6; T=1.6
b=pcbnew.LoadBoard(sys.argv[1]); out=sys.argv[2]
def ppts(ps):
    r=[]
    for i in range(ps.OutlineCount()):
        o=ps.Outline(i); r.append([(o.CPoint(k).x/M,o.CPoint(k).y/M) for k in range(o.PointCount())])
    return r
edge=pcbnew.SHAPE_POLY_SET(); b.GetBoardPolygonOutlines(edge); outline=ppts(edge)[0]
def texture(L, mirror):
    fig=plt.figure(figsize=(10,10),dpi=200); ax=fig.add_axes([0,0,1,1]); ax.axis("off")
    ax.set_xlim(-E,E); ax.set_ylim(E,-E); ax.set_aspect("equal"); fig.patch.set_alpha(0)
    ax.add_patch(Polygon(outline,closed=True,fc="#1f6b3a",ec="none",zorder=0))
    segs=[];ws=[]
    for t in b.GetTracks():
        if t.GetClass()!="PCB_VIA" and t.GetLayer()==L:
            segs.append(((t.GetStart().x/M,t.GetStart().y/M),(t.GetEnd().x/M,t.GetEnd().y/M))); ws.append(t.GetWidth()/M*72*10/(2*E))
    ax.add_collection(LineCollection(segs,linewidths=ws,colors="#2e8a4f",capstyle="round",zorder=1))
    pats=[]
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(L):
                ps=pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps,L,0,2000)
                pats+= [Polygon(q,closed=True) for q in ppts(ps)]
    ax.add_collection(PatchCollection(pats,fc="#d9bf6a",ec="none",zorder=2))
    vias=[Circle((t.GetPosition().x/M,t.GetPosition().y/M),t.GetWidth()/2e6) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
    ax.add_collection(PatchCollection(vias,fc="#2e8a4f",ec="none",zorder=2))
    holes=[Circle((t.GetPosition().x/M,t.GetPosition().y/M),t.GetDrillValue()/2e6) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
    big=[]
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetDrillSize().x>0: big.append(Circle((p.GetPosition().x/M,p.GetPosition().y/M),p.GetDrillSize().x/2e6))
    ax.add_collection(PatchCollection(holes,fc="#0d2414",ec="none",zorder=3))
    ax.add_collection(PatchCollection(big,fc="#ffffff",ec="none",zorder=3))
    buf=io.BytesIO(); fig.savefig(buf,format="png",dpi=200,transparent=True); plt.close(fig); buf.seek(0)
    img=plt.imread(buf)
    # make the mounting-hole white transparent
    w=(img[...,0]>0.99)&(img[...,1]>0.99)&(img[...,2]>0.99); img[w,3]=0
    if mirror: img=img[:,::-1]
    return img
H={"C_0402":(0.5,"#c9a66b"),"C_0603":(0.8,"#c9a66b"),"C_0805":(1.1,"#c9a66b"),"R_0402":(0.35,"#1b1b1b"),
   "R_Array":(0.45,"#1b1b1b"),"LED_0402":(0.4,"#f4f1e0"),"L_1008":(1.2,"#3a3a3a"),"L_0402":(0.5,"#555"),
   "TSOT":(0.9,"#202020"),"SOT-23":(1.1,"#202020"),"Crystal":(0.5,"#c0c4c8"),"D_SOD":(0.9,"#202020"),
   "QFN":(0.8,"#262626"),"TI_RGF":(0.9,"#262626"),"Bosch_LGA":(0.8,"#3b3b3b"),"U.FL":(1.25,"#d8c27a"),
   "Jushuo":(1.0,"#efe6cc"),"JST_SH":(2.9,"#efe6cc")}
SHR={"QFN":0.3,"TI_RGF":0.3,"Bosch":0.1,"C_":0.15,"R_0":0.15,"LED":0.15,"L_":0.2,"TSOT":0.55,"SOT-23":0.55,"Crystal":0.1,"D_SOD":0.3,"R_Array":0.15}
def bodies(side):
    out=[]
    for f in b.GetFootprints():
        if f.IsFlipped()!=(side=="B"): continue
        name=str(f.GetFPID().GetLibItemName())
        key=next((k for k in H if name.startswith(k)),None)
        if not key: continue
        xs=[];ys=[]
        for p in f.Pads():
            bb=p.GetBoundingBox(); xs+= [bb.GetLeft()/M,bb.GetRight()/M]; ys+=[bb.GetTop()/M,bb.GetBottom()/M]
        x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys)
        s=next((v for k,v in SHR.items() if name.startswith(k)),0)
        if name.startswith(("C_","R_0","LED","L_","D_SOD")):   # shrink along long axis only
            if x1-x0>y1-y0: x0+=s; x1-=s
            else: y0+=s; y1-=s
        elif name.startswith(("TSOT","SOT-23")):
            if x1-x0>y1-y0: y0+=s; y1-=s
            else: x0+=s; x1-=s
        else: x0+=s;x1-=s;y0+=s;y1-=s
        h,c=H[key]; out.append((x0,y0,x1,y1,h,c,name))
    return out
def shade(c,k):
    r,g,bb=matplotlib.colors.to_rgb(c); return (r*k,g*k,bb*k)
AZ=math.radians(-35); EL=math.radians(42)
def proj(X,Y,Z):
    x1=X*math.cos(AZ)-Y*math.sin(AZ); y1=X*math.sin(AZ)+Y*math.cos(AZ)
    return x1, y1*math.sin(EL)+Z*math.cos(EL), y1
fig,axs=plt.subplots(1,2,figsize=(18,9),facecolor="#f2f2f2")
for ax,(side,L,mir,title) in zip(axs,[("F",pcbnew.F_Cu,False,"Top"),("B",pcbnew.B_Cu,True,"Bottom (board flipped over)")]):
    ax.set_facecolor("#f2f2f2"); ax.axis("off"); ax.set_aspect("equal"); ax.set_title(title,fontsize=15)
    sx=-1 if mir else 1
    # math coords: X = sx*x, Y = -y
    def P(x,y,z): return proj(sx*x,-y,z)
    # board edges (sides)
    pts=outline; n=len(pts); faces=[]
    for i in range(n):
        a=pts[i]; c=pts[(i+1)%n]
        A0=P(*a,0); C0=P(*c,0); A1=P(*a,T); C1=P(*c,T)
        faces.append(((A0[2]+C0[2])/2,[A0[:2],C0[:2],C1[:2],A1[:2]]))
    for d,q in sorted(faces,key=lambda t:-t[0]):
        ax.add_patch(Polygon(q,closed=True,fc="#14482a",ec="#14482a",lw=0.3,zorder=1))
    # top texture
    img=texture(L,mir)
    m=Affine2D.from_values(math.cos(AZ),math.sin(AZ)*math.sin(EL),-math.sin(AZ),math.cos(AZ)*math.sin(EL),0,T*math.cos(EL))
    ax.imshow(img,extent=[-E,E,-E,E],transform=m+ax.transData,zorder=2,interpolation="antialiased")
    # component boxes, painter's order
    bx=[]
    for x0,y0,x1,y1,h,c,name in bodies(side):
        corners=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
        cy=np.mean([P(x,y,T)[2] for x,y in corners])
        bx.append((cy,corners,h,c))
    zo=3
    for cy,corners,h,c in sorted(bx,key=lambda t:-t[0]):
        bot=[P(x,y,T) for x,y in corners]; top=[P(x,y,T+h) for x,y in corners]
        sides=[]
        for i in range(4):
            j=(i+1)%4
            d=(bot[i][2]+bot[j][2])/2
            # visible if this edge is nearer than the box centre
            if d<cy: sides.append((d,[bot[i][:2],bot[j][:2],top[j][:2],top[i][:2]],i))
        for d,q,i in sorted(sides,key=lambda t:-t[0]):
            ax.add_patch(Polygon(q,closed=True,fc=shade(c,0.62 if i%2 else 0.78),ec=shade(c,0.45),lw=0.25,zorder=zo))
        ax.add_patch(Polygon([t[:2] for t in top],closed=True,fc=c,ec=shade(c,0.6),lw=0.25,zorder=zo+1)); zo+=2
    allp=[P(x,y,z) for x,y in pts for z in (0,T+3)]
    us=[p[0] for p in allp]; vs=[p[1] for p in allp]
    ax.set_xlim(min(us)-1,max(us)+1); ax.set_ylim(min(vs)-1,max(vs)+1)
plt.tight_layout(); plt.savefig(out,dpi=150,facecolor=fig.get_facecolor())
print("ok")
