import sys
inp=sys.argv[1]; size=sys.argv[2] if len(sys.argv)>2 else __import__("os").environ.get("SIZE","36")
sys.argv=[sys.argv[0],inp,"/dev/null",size]
import complete as C, pcbnew
b=pcbnew.LoadBoard(inp); C.refill(b); B=C.Board(b)
o=C.open_nets(B); print(len(o), sum(n-1 for _,n in o)); print(sorted(o))
