import sys, pcbnew
from pcbnew import ToMM
b = pcbnew.LoadBoard(sys.argv[1])
fps = list(b.GetFootprints())
bbs = {}
for f in fps:
    cy = f.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount() == 0:
        bb = f.GetBoundingBox(False, False)
    else:
        bb = cy.BBox()
    bbs[f.GetReference()] = (ToMM(bb.GetLeft()), ToMM(bb.GetTop()), ToMM(bb.GetRight()), ToMM(bb.GetBottom()))
refs = sorted(bbs)
edge = b.GetBoardEdgesBoundingBox()
E = (ToMM(edge.GetLeft()), ToMM(edge.GetTop()), ToMM(edge.GetRight()), ToMM(edge.GetBottom()))
print("edge", E)
for i, a in enumerate(refs):
    A = bbs[a]
    if A[0] < E[0]-0.01 or A[1] < E[1]-0.01 or A[2] > E[2]+0.01 or A[3] > E[3]+0.01:
        print("OUTSIDE", a, [round(v,2) for v in A])
    for c in refs[i+1:]:
        C = bbs[c]
        ox = min(A[2], C[2]) - max(A[0], C[0]); oy = min(A[3], C[3]) - max(A[1], C[1])
        if ox > 0.01 and oy > 0.01:
            print("OVERLAP", a, c, round(ox,2), round(oy,2))
if len(sys.argv) > 2:
    for f in fps:
        if f.GetReference() in sys.argv[2:]:
            for p in f.Pads():
                pos = p.GetPosition()
                print(f.GetReference(), p.GetNumber(), round(ToMM(pos.x),2), round(ToMM(pos.y),2), p.GetNetname(), [round(ToMM(v),2) for v in (p.GetSize().x, p.GetSize().y)])
