"""Import a Freerouting .ses session into a KiCad board (pcbnew's own importer needs the GUI).
usage: python3 ses_import.py board.kicad_pcb routes.ses out.kicad_pcb"""
import sys, re
import pcbnew
from pcbnew import VECTOR2I as V

LAYERS = {"F.Cu": pcbnew.F_Cu, "GND": pcbnew.In1_Cu, "SIG2": pcbnew.In2_Cu, "SIG3": pcbnew.In3_Cu,
          "PWR": pcbnew.In4_Cu, "B.Cu": pcbnew.B_Cu}


def parse(txt):
    tok = re.findall(r'\(|\)|"[^"]*"|[^\s()]+', txt)
    st = [[]]
    for t in tok:
        if t == "(":
            st.append([])
        elif t == ")":
            x = st.pop(); st[-1].append(x)
        else:
            st[-1].append(t.strip('"'))
    return st[0][0]


def find(node, key):
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            yield c


def main(inp, ses, outp):
    b = pcbnew.LoadBoard(inp)
    for t in list(b.GetTracks()):
        b.Remove(t)
    s = parse(open(ses).read())
    routes = next(find(s, "routes"))
    res = next(find(routes, "resolution"))
    k = 1e6 / (float(res[2]) * {"um": 1e3, "mm": 1, "mil": 1e3 / 25.4}[res[1]])   # file units -> nm
    k = 1e9 / ({"um": 1e6, "mm": 1e3, "mil": 1e6 / 25.4}[res[1]] * float(res[2]))
    nw = next(find(routes, "network_out"))
    nt = nv = 0
    for net in find(nw, "net"):
        n = b.FindNet(net[1])
        for w in find(net, "wire"):
            for p in find(w, "path"):
                layer = LAYERS[p[1]]; width = float(p[2]) * k
                pts = [(float(p[i]) * k, -float(p[i + 1]) * k) for i in range(3, len(p) - 1, 2) if not isinstance(p[i], list)]
                for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                    t = pcbnew.PCB_TRACK(b); t.SetStart(V(int(x0), int(y0))); t.SetEnd(V(int(x1), int(y1)))
                    t.SetWidth(int(width)); t.SetLayer(layer); t.SetNet(n); b.Add(t); nt += 1
        for v in find(net, "via"):
            x, y = float(v[2]) * k, -float(v[3]) * k
            m = re.search(r"_(\d+):(\d+)_um", v[1])
            d, dr = (int(m.group(1)), int(m.group(2))) if m else (400, 200)
            via = pcbnew.PCB_VIA(b); via.SetPosition(V(int(x), int(y))); via.SetWidth(d * 1000); via.SetDrill(dr * 1000)
            via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); via.SetNet(n); b.Add(via); nv += 1
    b.Save(outp)
    print(f"imported {nt} segments, {nv} vias")


if __name__ == "__main__":
    main(*sys.argv[1:4])
