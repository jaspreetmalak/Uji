"""unlock all tracks/vias except listed nets. python3 unlockall.py in out KEEP1,KEEP2"""
import sys, pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); keep=set(sys.argv[3].split(",")) if len(sys.argv)>3 else set()
n=0
for t in b.GetTracks():
    if t.IsLocked() and t.GetNetname() not in keep: t.SetLocked(False); n+=1
b.Save(sys.argv[2]); print("unlocked",n)
