"""remove unlocked copper islands that contain no pad. python3 orphans.py in out"""
import sys, os
inp,outp=sys.argv[1],sys.argv[2]
sys.argv=[sys.argv[0], inp, "/dev/null", os.environ.get("SIZE","38")]
import complete as C, pcbnew, numpy as np
b=pcbnew.LoadBoard(inp); C.refill(b); B=C.Board(b)
LID={0:0,1:1,2:2,3:3,4:4,31:5}
pads={}
for f in b.GetFootprints():
    for p in f.Pads(): pads.setdefault(p.GetNetname(),[]).append(p)
rm=[]
for name,_ in C.open_nets(B):
    lab=B.islands(name); ids=set(np.unique(lab[lab>0]).tolist())
    padded=set()
    for p in pads.get(name,[]):
        q=p.GetPosition(); i,j=C.w2c(q.y/1e6),C.w2c(q.x/1e6)
        for l in range(C.NL): 
            if lab[l,i,j]>0: padded.add(int(lab[l,i,j]))
    orph=ids-padded
    if not orph: continue
    for t in b.GetTracks():
        if t.GetNetname()!=name or t.IsLocked(): continue
        pts=[t.GetPosition()] if t.GetClass()=="PCB_VIA" else [t.GetStart(),t.GetEnd()]
        ls=range(C.NL) if t.GetClass()=="PCB_VIA" else [LID[t.GetLayer()]]
        if any(lab[l,C.w2c(q.y/1e6),C.w2c(q.x/1e6)] in orph for q in pts for l in ls): rm.append(t)
    print(name,"orphan islands",len(orph))
for t in rm: b.Remove(t)
b.Save(outp); print("removed",len(rm))
