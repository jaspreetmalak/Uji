"""scan via spots: python3 tryvia.py board net x0 y0 x1 y1 [step] -> spots with conflicts list"""
import sys, pcbnew, numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree
M=1e6; CL=0.1; VR=0.175; HR=0.1
b=pcbnew.LoadBoard(sys.argv[1]); net=sys.argv[2]
x0,y0,x1,y1=map(float,sys.argv[3:7]); st=float(sys.argv[7]) if len(sys.argv)>7 else 0.025
geo=[]; info=[]; holes=[]
CU=[0,1,2,3,4,31]
for t in b.GetTracks():
    n=t.GetNetname()
    if t.GetClass()=="PCB_VIA":
        p=t.GetPosition(); holes.append((p.x/M,p.y/M,t.GetDrillValue()/2e6,n))
        if n==net: continue
        geo.append(Point(p.x/M,p.y/M).buffer(t.GetWidth()/2e6)); info.append(("via",n,"all"))
    else:
        if n==net: continue
        a=(t.GetStart().x/M,t.GetStart().y/M); c=(t.GetEnd().x/M,t.GetEnd().y/M)
        geo.append((LineString([a,c]) if a!=c else Point(a)).buffer(t.GetWidth()/2e6)); info.append(("trk",n,t.GetLayerName()))
for f in b.GetFootprints():
    for p in f.Pads():
        n=p.GetNetname()
        if p.GetDrillSize().x>0: q=p.GetPosition(); holes.append((q.x/M,q.y/M,p.GetDrillSize().x/2e6,n))
        if n==net and n: continue
        for L in CU:
            if p.IsOnLayer(L):
                sh=p.GetEffectivePolygon()
                for i in range(sh.OutlineCount()):
                    o=sh.Outline(i); pts=[(o.CPoint(k).x/M,o.CPoint(k).y/M) for k in range(o.PointCount())]
                    if len(pts)>2: geo.append(Polygon(pts)); info.append(("pad",f.GetReference()+"."+p.GetNumber()+":"+n,b.GetLayerName(L)))
tree=STRtree(geo)
res=[]
for x in np.arange(x0,x1+1e-9,st):
    for y in np.arange(y0,y1+1e-9,st):
        c=Point(x,y).buffer(VR+CL)
        hits=set()
        for k in tree.query(c):
            if geo[k].intersects(c): hits.add(info[k])
        for hx,hy,hr,hn in holes:
            if hn!=net and ((hx-x)**2+(hy-y)**2)**.5 < HR+hr+0.25: hits.add(("hole",hn,""))
        res.append((len(hits),round(x,3),round(y,3),sorted(hits)))
res.sort()
for r in res[:int(sys.argv[8]) if len(sys.argv)>8 else 15]: print(r)
