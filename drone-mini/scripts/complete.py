"""Finish the connections an autorouter left open on a drone-mini board.

Reads a board that already has tracks and filled zones, finds every net whose copper is split
into islands (planes on In1/In3/In4 count as copper), and joins the islands with A* on all six
layers, keeping clear of every other net's pads, tracks and vias. Zone fills are not obstacles
(they are refilled afterwards). Plane layers cost more so new copper stays off them when it can.

usage: python3 complete.py in.kicad_pcb out.kicad_pcb [size_mm]
"""
import sys, os, math, time, ctypes
import numpy as np
import pcbnew
from scipy import ndimage
from matplotlib.path import Path

S = float(sys.argv[3]) if len(sys.argv) > 3 else 34.0
RES = 0.05
X0 = -S / 2 - 0.5
N = int(round((S + 1.0) / RES))
SL = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
NL = len(SL)
LCOST = np.array([1.0, 4.0, 1.4, 4.0, 4.0, 1.0], np.float32)
PLANE_LAYER = {"GND": 1, "+3V3": 3, "VBAT": 4}
CLR, MARG, EDGE = 0.1, float(os.environ.get("MARG", 0.045)), 0.25
VIA_D, VIA_DRILL = float(os.environ.get("VIA_D", 0.4)), float(os.environ.get("VIA_DRILL", 0.2))
HMARG = float(os.environ.get("HMARG", 0.03))
MM = pcbnew.FromMM
V = pcbnew.VECTOR2I

lib = ctypes.CDLL(os.environ.get("ASTAR_LIB", "/tmp/claude-0/libastar.so"))
lib.astar.restype = ctypes.c_int
lib.astar.argtypes = [ctypes.c_int] * 3 + [ctypes.c_void_p] * 4 + [ctypes.c_float] * 2 + \
    [ctypes.c_void_p, ctypes.c_int] + [ctypes.c_int] * 4


def width_for(name):
    if name.startswith("ESC") and "_OUT" in name or name.startswith("SW_") or name in ("+5V", "VBUS"):
        return [0.3, 0.2, 0.15]
    if name in ("GND", "+3V3", "VBAT"):
        return [0.2, 0.15, 0.1]
    if name in ("CAM_2V8", "CAM_1V2", "+3V3_IMU"):
        return [0.15, 0.1]
    return [0.1, 0.09]


def c2w(i):
    return X0 + (i + 0.5) * RES


def w2c(x):
    return int(round((x - X0) / RES - 0.5))


def disk(r):
    k = int(math.ceil(r))
    y, x = np.mgrid[-k:k + 1, -k:k + 1]
    return (x * x + y * y) <= r * r + 1e-9


def poly_cells(poly):
    out_y, out_x = [], []
    for k in range(poly.OutlineCount()):
        o = poly.Outline(k)
        pts = np.array([(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())])
        if len(pts) < 3:
            continue
        x0, y0 = pts.min(0); x1, y1 = pts.max(0)
        j0, j1 = max(0, w2c(x0) - 1), min(N, w2c(x1) + 2)
        i0, i1 = max(0, w2c(y0) - 1), min(N, w2c(y1) + 2)
        if i1 <= i0 or j1 <= j0:
            continue
        yy, xx = np.mgrid[i0:i1, j0:j1]
        P = np.stack([c2w(xx).ravel(), c2w(yy).ravel()], 1)
        m = Path(pts).contains_points(P, radius=1e-6).reshape(yy.shape)
        if not m.any():
            m[(i1 - i0) // 2, (j1 - j0) // 2] = True
        out_y.append(yy[m]); out_x.append(xx[m])
        for h in range(poly.HoleCount(k)):
            pass  # pads and tracks have no holes; zone fills are fractured
    if not out_y:
        return np.zeros(0, int), np.zeros(0, int)
    return np.concatenate(out_y), np.concatenate(out_x)


def item_cells(item, L):
    p = pcbnew.SHAPE_POLY_SET()
    if item.GetClass() == "PCB_TRACK":
        return seg_cells(item.GetStart().x / 1e6, item.GetStart().y / 1e6,
                         item.GetEnd().x / 1e6, item.GetEnd().y / 1e6, item.GetWidth() / 2e6)
    item.TransformShapeToPolygon(p, L, 0, 2000)
    return poly_cells(p)


def seg_cells(ax, ay, bx, by, r):
    j0, j1 = max(0, w2c(min(ax, bx) - r) - 1), min(N, w2c(max(ax, bx) + r) + 2)
    i0, i1 = max(0, w2c(min(ay, by) - r) - 1), min(N, w2c(max(ay, by) + r) + 2)
    yy, xx = np.mgrid[i0:i1, j0:j1]
    X, Y = c2w(xx), c2w(yy)
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1) if L2 > 0 else 0
    d2 = (X - ax - t * dx) ** 2 + (Y - ay - t * dy) ** 2
    m = d2 <= r * r
    if not m.any():
        m[(i1 - i0) // 2, (j1 - j0) // 2] = True
    return yy[m], xx[m]


from shapely.geometry import LineString, Point, Polygon as SPoly, box as sbox
from shapely import affinity

CHK = 0.103     # exact copper clearance with a little slack
HCHK = 0.203    # hole to other-net copper
HHCHK = 0.253   # hole to hole


class Geo:
    """exact geometry of the board copper for clearance checks of new routes"""
    def __init__(self):
        self.e = []          # [layers(set), net, geom, alive, iid, kind]
        self.holes = []      # [x, y, r, net, alive, iid]
        self.bk = {}
        self.hbk = {}

    @staticmethod
    def _keys(b, pad=0.0):
        x0, y0, x1, y1 = b
        for i in range(int(math.floor(x0 - pad)), int(math.floor(x1 + pad)) + 1):
            for j in range(int(math.floor(y0 - pad)), int(math.floor(y1 + pad)) + 1):
                yield (i, j)

    def add(self, layers, net, geom, iid=-1, kind="cu"):
        k = len(self.e)
        self.e.append([set(layers), net, geom, True, iid, kind])
        for key in self._keys(geom.bounds):
            self.bk.setdefault(key, []).append(k)
        return k

    def add_hole(self, x, y, r, net, iid=-1):
        k = len(self.holes)
        self.holes.append([x, y, r, net, True, iid])
        for key in self._keys((x - r, y - r, x + r, y + r)):
            self.hbk.setdefault(key, []).append(k)
        return k

    def kill(self, iid):
        for e in self.by_iid.get(iid, []):
            self.e[e][3] = False
        for h in self.hby_iid.get(iid, []):
            self.holes[h][4] = False

    def near(self, geom, pad):
        seen = set()
        for key in self._keys(geom.bounds, pad):
            for k in self.bk.get(key, ()):
                if k not in seen:
                    seen.add(k); yield k

    def near_holes(self, geom, pad):
        seen = set()
        for key in self._keys(geom.bounds, pad):
            for k in self.hbk.get(key, ()):
                if k not in seen:
                    seen.add(k); yield k

    def check(self, name, segs, vias, soft):
        """returns (bad seg idx, bad via idx, ripable iids hit)"""
        bad_s, bad_v, hit = set(), set(), set()

        def against(g, layers, tag, idx, hole=None):
            for k in self.near(g, 0.4):
                L, net, geo, alive, iid, kind = self.e[k]
                if not alive or not (L & layers):
                    continue
                if kind == "keepout":
                    if g.intersects(geo):
                        (bad_s if tag == "s" else bad_v).add(idx)
                    continue
                if net == name:
                    continue
                lim = CHK
                d = g.distance(geo)
                bad = d < lim
                if hole is not None and not bad:
                    bad = hole.distance(geo) < HCHK
                if bad:
                    if soft and iid >= 0:
                        hit.add(iid)
                    else:
                        (bad_s if tag == "s" else bad_v).add(idx)
            # other-net holes vs this copper (and hole-to-hole for vias)
            for k in self.near_holes(g, 0.5):
                x, y, r, net, alive, iid = self.holes[k]
                if not alive:
                    continue
                hc = Point(x, y).buffer(r, quad_segs=16)
                bad = False
                if net != name and g.distance(hc) < HCHK:
                    bad = True
                if hole is not None:
                    dd = hole.distance(hc)
                    if dd < HHCHK and not (dd == 0 and net == name and abs(x - hole.centroid.x) < 1e-3):
                        bad = True
                if bad:
                    if soft and iid >= 0 and net != name:
                        hit.add(iid)
                    else:
                        (bad_s if tag == "s" else bad_v).add(idx)
            if not g.within(self.edge):
                (bad_s if tag == "s" else bad_v).add(idx)

        for i, (l, a, c, w) in enumerate(segs):
            g = LineString([a, c]).buffer(w / 2, quad_segs=16) if a != c else Point(a).buffer(w / 2, quad_segs=16)
            against(g, {l}, "s", i)
        for i, (x, y) in enumerate(vias):
            g = Point(x, y).buffer(VIA_D / 2, quad_segs=16)
            hole = Point(x, y).buffer(VIA_DRILL / 2, quad_segs=16)
            against(g, set(range(NL)), "v", i, hole)
            for poly in self.novia:
                if g.intersects(poly):
                    bad_v.add(i)
        return bad_s, bad_v, hit


class Board:
    def __init__(self, b):
        self.b = b
        self.names = []
        self.nid = {}
        self.own = np.full((NL, N, N), -1, np.int32)   # -2 obstacle, -1 free, >=0 net copper
        self.copper = {}                                # net -> bool (NL,N,N) incl. plane fills
        self.holes = []                                 # (x, y, drill_r, net) all plated + npth
        self.vias = []                                  # (x, y, net) via / tht centres
        self.novia = np.zeros((N, N), bool)
        self.iid = np.full((NL, N, N), -1, np.int32)    # track / via item index (rip-able copper)
        self.items = []
        self.G = Geo(); self.G.by_iid = {}; self.G.hby_iid = {}; self.G.novia = []
        h = S / 2 - EDGE
        self.G.edge = sbox(-h, -h, h, h).buffer(0)
        # rounded corners: outline radius 1.5 -> copper corner radius 1.25
        rc = 1.5 - EDGE
        core = sbox(-h + rc, -h + rc, h - rc, h - rc).buffer(rc, quad_segs=32)
        self.G.edge = core
        self._edge()
        for fp in b.GetFootprints():
            for p in fp.Pads():
                self._pad(p)
            for z in fp.Zones():
                self._keepout(z)
        for z in b.Zones():
            if z.GetIsRuleArea():
                self._keepout(z)
        self.base_own = self.own.copy()
        self.ibox = []
        for t in b.GetTracks():
            self._track(t)
        self.zonecu = {}
        for z in b.Zones():
            if z.GetIsRuleArea():
                continue
            nm = z.GetNetname()
            for li, L in enumerate(SL):
                if z.IsOnLayer(L) and PLANE_LAYER.get(nm) == li:
                    ys, xs = poly_cells(z.GetFilledPolysList(L))
                    self.cu(nm)[li, ys, xs] = True
                    zc = self.zonecu.setdefault(nm, np.zeros((NL, N, N), bool))
                    zc[li, ys, xs] = True

    def net(self, name):
        if name not in self.nid:
            self.nid[name] = len(self.names); self.names.append(name)
        return self.nid[name]

    def cu(self, name):
        if name not in self.copper:
            self.copper[name] = np.zeros((NL, N, N), bool)
        return self.copper[name]

    def _edge(self):
        ys, xs = np.mgrid[0:N, 0:N]
        X, Y = np.abs(c2w(xs)), np.abs(c2w(ys))
        h = S / 2 - (EDGE - CLR); r = 1.5 - (EDGE - CLR); c = S / 2 - 1.5
        inside = (X <= h) & (Y <= h) & ~((X > c) & (Y > c) & ((X - c) ** 2 + (Y - c) ** 2 > r * r))
        self.own[:, ~inside] = -2

    def _keepout(self, z):
        if not z.GetIsRuleArea():
            return
        o = z.Outline()
        ys, xs = poly_cells(o)
        pts = [(o.Outline(0).CPoint(i).x / 1e6, o.Outline(0).CPoint(i).y / 1e6) for i in range(o.Outline(0).PointCount())]
        poly = SPoly(pts).buffer(0)
        lays = set()
        for li, L in enumerate(SL):
            if z.IsOnLayer(L) and z.GetDoNotAllowTracks():
                self.own[li, ys, xs] = -2
                lays.add(li)
        if lays:
            self.G.add(lays, "__ko__", poly, kind="keepout")
        if z.GetDoNotAllowVias():
            self.novia[ys, xs] = True
            self.G.novia.append(poly)

    def _pad(self, p):
        name = p.GetNetname()
        pos = p.GetPosition()
        dr = p.GetDrillSize().x / 1e6
        if dr > 0:
            self.holes.append((pos.x / 1e6, pos.y / 1e6, dr / 2, name))
        if dr > 0:
            self.G.add_hole(pos.x / 1e6, pos.y / 1e6, dr / 2, name if p.IsOnCopperLayer() else "__npth__")
        if not p.IsOnCopperLayer():
            # NPTH: keep copper 0.2 from the hole wall
            r = dr / 2 + 0.2 - CLR
            self._disk(pos.x / 1e6, pos.y / 1e6, r, -2)
            return
        if dr > 0:
            self.vias.append((pos.x / 1e6, pos.y / 1e6, name))
        k = self.net(name) if name else -2
        for li, L in enumerate(SL):
            if p.IsOnLayer(L):
                ys, xs = item_cells(p, L)
                sp = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(sp, L, 0, 1000)
                for oi in range(sp.OutlineCount()):
                    oo = sp.Outline(oi)
                    pts = [(oo.CPoint(i).x / 1e6, oo.CPoint(i).y / 1e6) for i in range(oo.PointCount())]
                    if len(pts) >= 3:
                        self.G.add({li}, name if name else "__nc__", SPoly(pts).buffer(0))
                self.own[li, ys, xs] = k
                if name:
                    self.cu(name)[li, ys, xs] = True

    def _disk(self, x, y, r, val, net=None, iid=-1):
        cx, cy = (x - X0) / RES - 0.5, (y - X0) / RES - 0.5
        k = int(r / RES) + 2
        i0, i1 = max(0, int(cy) - k), min(N, int(cy) + k + 2)
        j0, j1 = max(0, int(cx) - k), min(N, int(cx) + k + 2)
        yy, xx = np.mgrid[i0:i1, j0:j1]
        m = ((xx - cx) ** 2 + (yy - cy) ** 2) * RES * RES <= (r + 0.02) ** 2
        for l in range(NL):
            self.own[l, i0:i1, j0:j1][m] = val
            if iid >= 0:
                self.iid[l, i0:i1, j0:j1][m] = iid
            if net:
                self.cu(net)[l, i0:i1, j0:j1][m] = True

    def _track(self, t):
        name = t.GetNetname()
        k = self.net(name)
        ii = len(self.items); self.items.append(t)
        if not hasattr(self, "objs"):
            self.objs = []
        self.objs.append(t)
        if t.GetClass() == "PCB_VIA":
            pos = t.GetPosition()
            r = t.GetWidth() / 2e6
            self.ibox.append((max(0, w2c(pos.y / 1e6 - r) - 2), min(N, w2c(pos.y / 1e6 + r) + 3),
                              max(0, w2c(pos.x / 1e6 - r) - 2), min(N, w2c(pos.x / 1e6 + r) + 3)))
            self._disk(pos.x / 1e6, pos.y / 1e6, r, k, name, ii)
            self.G.by_iid[ii] = [self.G.add(set(range(NL)), name, Point(pos.x / 1e6, pos.y / 1e6).buffer(r, quad_segs=16), ii)]
            self.G.hby_iid[ii] = [self.G.add_hole(pos.x / 1e6, pos.y / 1e6, t.GetDrillValue() / 2e6, name, ii)]
            self.vias.append((pos.x / 1e6, pos.y / 1e6, name, ii))
            self.holes.append((pos.x / 1e6, pos.y / 1e6, t.GetDrillValue() / 2e6, name, ii))
            self._lock(t, ii)
            return
        li = SL.index(t.GetLayer())
        ys, xs = item_cells(t, t.GetLayer())
        self.ibox.append((max(0, ys.min() - 1), min(N, ys.max() + 2), max(0, xs.min() - 1), min(N, xs.max() + 2)))
        a = (t.GetStart().x / 1e6, t.GetStart().y / 1e6); c = (t.GetEnd().x / 1e6, t.GetEnd().y / 1e6)
        g = LineString([a, c]).buffer(t.GetWidth() / 2e6, quad_segs=16) if a != c else Point(a).buffer(t.GetWidth() / 2e6)
        self.G.by_iid[ii] = [self.G.add({li}, name, g, ii)]
        self.own[li, ys, xs] = k
        self.iid[li, ys, xs] = ii
        self.cu(name)[li, ys, xs] = True
        self._lock(t, ii)

    def _lock(self, t, ii):
        """locked (hand-placed) copper is a fixed obstacle: never ripped"""
        if t.IsLocked():
            i0, i1, j0, j1 = self.ibox[ii]
            sub = self.iid[:, i0:i1, j0:j1]
            sub[sub == ii] = -1
            for k in self.G.by_iid.get(ii, []):
                self.G.e[k][4] = -1          # geometry check: not rippable
            for h in self.G.hby_iid.get(ii, []):
                self.G.holes[h][5] = -1

    # ------------------------------------------------------------- islands
    def islands(self, name):
        """label the net's copper: 2-D components per layer joined at via / THT centres"""
        cu = self.copper[name]
        lab = np.zeros((NL, N, N), np.int32)
        off = 0
        st = np.ones((3, 3), bool)
        for l in range(NL):
            lb, n = ndimage.label(cu[l], structure=st)
            lab[l] = np.where(lb > 0, lb + off, 0); off += n
        par = list(range(off + 1))

        def f(a):
            while par[a] != a:
                par[a] = par[par[a]]; a = par[a]
            return a
        for (x, y, n, *_r) in self.vias:
            if n != name:
                continue
            i, j = w2c(y), w2c(x)
            ids = [lab[l, i, j] for l in range(NL) if lab[l, i, j] > 0]
            for a in ids[1:]:
                ra, rb = f(a), f(ids[0])
                if ra != rb:
                    par[ra] = rb
        roots = np.array([f(a) for a in range(off + 1)])
        lab = roots[lab]
        lab[cu == False] = 0  # noqa: E712
        return lab

    # ------------------------------------------------------------- routing
    def route(self, name, src, dst, w, pad, soft=False, hist=None, block=None, nov=None):
        k = self.nid[name]
        both = src | dst
        zz, yy, xx = np.nonzero(both)
        # window around the src part closest to dst and dst
        i0 = max(0, yy.min() - int(pad / RES)); i1 = min(N, yy.max() + int(pad / RES) + 1)
        j0 = max(0, xx.min() - int(pad / RES)); j1 = min(N, xx.max() + int(pad / RES) + 1)
        H, W = i1 - i0, j1 - j0
        R = (w / 2 + CLR + MARG) / RES
        Rv = (VIA_D / 2 + CLR + MARG) / RES
        cost = np.empty((NL, H, W), np.float32)
        vok = np.ones((H, W), bool)
        vsoft = np.zeros((H, W), np.float32)
        for l in range(NL):
            o = self.own[l, i0:i1, j0:j1]
            other = (o != -1) & (o != k)
            if soft:
                ripable = other & (self.iid[l, i0:i1, j0:j1] >= 0)
                fixed = other & ~ripable
            else:
                fixed = other; ripable = None
            if fixed.any():
                dt = ndimage.distance_transform_edt(~fixed)
                hard = dt < R
                vok &= dt >= Rv
            else:
                hard = np.zeros((H, W), bool)
            c = np.full((H, W), LCOST[l], np.float32)
            if soft:
                if ripable.any():
                    dts = ndimage.distance_transform_edt(~ripable)
                    c[dts < R] += self.pen
                    vsoft[dts < Rv] += self.pen
            if hist is not None:
                c += hist[l, i0:i1, j0:j1]
            c[hard] = -1
            s = src[l, i0:i1, j0:j1] | dst[l, i0:i1, j0:j1]
            c[s & hard] = 40.0
            c[s & ~hard] = 0.3
            if block is not None:
                c[block[l, i0:i1, j0:j1] & ~s] = -1
            cost[l] = c
        vok &= ~self.novia[i0:i1, j0:j1]
        if nov is not None:
            vok &= ~nov[i0:i1, j0:j1]
        for (x, y, d, n, *_r) in self.holes:
            ci, cj = w2c(y) - i0, w2c(x) - j0
            lim = (d + VIA_DRILL / 2 + 0.25 + HMARG) if n != name else (d + VIA_DRILL / 2 + 0.05)
            kk = int(lim / RES) + 1
            if -kk <= ci < H + kk and -kk <= cj < W + kk:
                a0, a1 = max(0, ci - kk), min(H, ci + kk + 1)
                b0, b1 = max(0, cj - kk), min(W, cj + kk + 1)
                y_, x_ = np.mgrid[a0:a1, b0:b1]
                vok[a0:a1, b0:b1] &= ((y_ - ci) ** 2 + (x_ - cj) ** 2) * RES * RES > lim * lim
        vmap = np.where(vok, vsoft, -1.0).astype(np.float32)
        s = np.ascontiguousarray(src[:, i0:i1, j0:j1], np.uint8)
        d = np.ascontiguousarray(dst[:, i0:i1, j0:j1] & ~src[:, i0:i1, j0:j1], np.uint8)
        dy, dx = np.nonzero(d.any(0))
        if len(dy) == 0:
            return None
        out = np.zeros(4000000, np.int32)
        n = lib.astar(NL, H, W, np.ascontiguousarray(cost).ctypes.data, vmap.ctypes.data,
                      s.ctypes.data, d.ctypes.data, 8.0, 0.3, out.ctypes.data, len(out),
                      int(dx.min()), int(dy.min()), int(dx.max()), int(dy.max()))
        if n < 0:
            return None
        idx = out[:n][::-1]
        l = idx // (H * W); y = (idx // W) % H + i0; x = idx % W + j0
        # trim: keep only the last src cell and the first dst cell
        ins = src[l, y, x]
        a = int(np.nonzero(ins)[0].max())
        l, y, x = l[a:], y[a:], x[a:]
        ind = dst[l, y, x]
        bpos = int(np.nonzero(ind)[0].min())
        return l[:bpos + 1], y[:bpos + 1], x[:bpos + 1]

    @staticmethod
    def path_geom(path, w):
        l, y, x = path
        segs, segcells, vias, viacells = [], [], [], []
        start = 0
        for i in range(1, len(l) + 1):
            if i == len(l) or l[i] != l[start]:
                ss = to_segments(int(l[start]), y[start:i], x[start:i], w)
                segs += ss
                # cells of this run, for blocking
                segcells += [(int(l[start]), y[start:i], x[start:i])] * len(ss)
                if i < len(l):
                    vias.append((c2w(x[i]), c2w(y[i]))); viacells.append((y[i], x[i]))
                start = i
        return segs, segcells, vias, viacells

    def route_checked(self, name, src, dst, w, pad, soft=False, hist=None, tries=int(os.environ.get('TRIES', 8))):
        block = None; nov = None
        for _ in range(tries):
            p = self.route(name, src, dst, w, pad, soft, hist, block, nov)
            if p is None:
                return None, None
            segs, segcells, vias, viacells = self.path_geom(p, w)
            bs, bv, hit = self.G.check(name, segs, vias, soft)
            if not bs and not bv:
                return p, hit
            if block is None:
                block = np.zeros((NL, N, N), bool); nov = np.zeros((N, N), bool)
            for i in bs:
                l_, (ax, ay), (cx, cy), _w = segs[i]
                # block the cells of this segment (both ends included; terminals stay usable)
                n_ = max(2, int(math.hypot(cx - ax, cy - ay) / RES) + 2)
                for t_ in np.linspace(0, 1, n_):
                    yy, xx = w2c(ay + t_ * (cy - ay)), w2c(ax + t_ * (cx - ax))
                    block[l_, yy, xx] = True
            for i in bv:
                yy, xx = viacells[i]
                nov[max(0, yy - 1):yy + 2, max(0, xx - 1):xx + 2] = True
        return None, None

    def rip(self, iis):
        """remove items from the raster and restore everything else under them"""
        iis = set(iis)
        boxes = [self.ibox[ii] for ii in iis]
        nets = set(self.items[ii].GetNetname() for ii in iis)
        for ii in iis:
            self.items[ii] = None
            self.G.kill(ii)
        for (i0, i1, j0, j1) in boxes:
            self.own[:, i0:i1, j0:j1] = self.base_own[:, i0:i1, j0:j1]
            self.iid[:, i0:i1, j0:j1] = -1
            for nm in nets:
                if nm in self.copper:
                    k = self.nid[nm]
                    c = self.base_own[:, i0:i1, j0:j1] == k
                    if nm in self.zonecu:
                        c |= self.zonecu[nm][:, i0:i1, j0:j1]
                    self.copper[nm][:, i0:i1, j0:j1] = c
        # re-raster surviving items that overlap the cleared boxes
        for jj, bx in enumerate(self.ibox):
            it = self.items[jj]
            if it is None:
                continue
            for (i0, i1, j0, j1) in boxes:
                if bx[0] < i1 and i0 < bx[1] and bx[2] < j1 and j0 < bx[3]:
                    self._reraster(jj, it)
                    break
        # vias / holes lists: drop ripped vias
        rv = set()
        for ii in iis:
            pass
        self.vias = [v for v in self.vias if not (len(v) > 3 and v[3] in iis)]
        self.holes = [h for h in self.holes if not (len(h) > 4 and h[4] in iis)]

    def _reraster(self, ii, t):
        name = t.GetNetname(); k = self.nid[name]
        if t.GetClass() == "PCB_VIA":
            pos = t.GetPosition()
            self._disk(pos.x / 1e6, pos.y / 1e6, t.GetWidth() / 2e6, k, name, ii)
            return
        li = SL.index(t.GetLayer())
        ys, xs = item_cells(t, t.GetLayer())
        self.own[li, ys, xs] = k; self.iid[li, ys, xs] = ii; self.cu(name)[li, ys, xs] = True

    def conflicts(self, name, path, w):
        k = self.nid[name]
        l, y, x = path
        hit = set()
        R = (w / 2 + CLR + MARG) / RES
        Rv = (VIA_D / 2 + CLR + MARG) / RES
        vias = [i for i in range(1, len(l)) if l[i] != l[i - 1]]
        for li in range(NL):
            mk = np.zeros((N, N), bool)
            m = l == li
            mk[y[m], x[m]] = True
            rr = np.zeros((N, N), bool)
            for i in vias:
                rr[y[i], x[i]] = True
            if not mk.any() and not rr.any():
                continue
            ii, jj = np.nonzero(mk | rr)
            a0, a1, b0, b1 = max(0, ii.min() - 12), min(N, ii.max() + 13), max(0, jj.min() - 12), min(N, jj.max() + 13)
            near = np.zeros((a1 - a0, b1 - b0), bool)
            if mk.any():
                near |= ndimage.distance_transform_edt(~mk[a0:a1, b0:b1]) < R
            if rr.any():
                near |= ndimage.distance_transform_edt(~rr[a0:a1, b0:b1]) < Rv
            o = self.own[li, a0:a1, b0:b1]; it = self.iid[li, a0:a1, b0:b1]
            sel = near & (o >= 0) & (o != k) & (it >= 0)
            hit |= set(np.unique(it[sel]).tolist())
        return hit

    def commit(self, name, path, w):
        l, y, x = path
        segs, vias = [], []
        start = 0
        for i in range(1, len(l) + 1):
            if i == len(l) or l[i] != l[start]:
                segs += to_segments(int(l[start]), y[start:i], x[start:i], w)
                if i < len(l):
                    vias.append((c2w(x[i]), c2w(y[i])))
                start = i
        ni = self.b.FindNet(name)
        objs = []
        for (li, p0, p1, ww) in segs:
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(V(MM(float(p0[0])), MM(float(p0[1])))); t.SetEnd(V(MM(float(p1[0])), MM(float(p1[1]))))
            t.SetWidth(MM(ww)); t.SetLayer(SL[li]); t.SetNet(ni); self.b.Add(t); objs.append(t)
        for (vx, vy) in vias:
            v = pcbnew.PCB_VIA(self.b)
            v.SetPosition(V(MM(float(vx)), MM(float(vy)))); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
            v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            v.SetNet(ni); self.b.Add(v); objs.append(v)
        for o in objs:
            self._track(o)
        return segs, vias


def to_segments(l, ys, xs, w):
    pts = list(zip(xs.tolist(), ys.tolist()))
    if len(pts) == 1:
        return []
    out = []
    a = pts[0]; d = (pts[1][0] - a[0], pts[1][1] - a[1]); prev = pts[1]
    for p in pts[2:]:
        nd = (p[0] - prev[0], p[1] - prev[1])
        if nd != d:
            out.append((a, prev)); a = prev; d = nd
        prev = p
    out.append((a, prev))
    return [(l, (c2w(s[0][0]), c2w(s[0][1])), (c2w(s[1][0]), c2w(s[1][1])), w) for s in out]


def refill(b):
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())


def open_nets(B):
    todo = []
    for name in list(B.copper):
        if not name:
            continue
        lab = B.islands(name)
        n = len(np.unique(lab[lab > 0]))
        if n > 1:
            todo.append((name, n))
    return todo


def join_net(B, name, soft=False, hist=None, max_joins=40, pads=(2.0, 6.0, 40.0)):
    """join the islands of one net; returns (#joins left, set of ripped item objects)"""
    rip = set()
    for _ in range(max_joins):
        lab = B.islands(name)
        ids, cnt = np.unique(lab[lab > 0], return_counts=True)
        if len(ids) < 2:
            return 0, rip
        order = list(ids[np.argsort(-cnt)])
        p = None
        for si in order[:3]:
            src = lab == si
            dst = (lab > 0) & ~src
            for w in width_for(name):
                for pad in pads:
                    p, hit = B.route_checked(name, src, dst, w, pad, soft=soft, hist=hist)
                    if p is not None:
                        break
                if p is not None:
                    break
            if p is not None:
                break
        if p is None:
            return len(ids) - 1, rip
        if soft:
            hitmask = {ii: (B.iid == ii) for ii in hit}
            for ii in hit:
                rip.add(B.items[ii])
            B.rip(hit)
            # history on the cells where nets fought
            for ii in hit:
                m = np.nonzero(hitmask[ii])
                hist[m] += 1.0
        B.commit(name, p, w)
    return -1, rip


def main(inp, outp, iters=int(os.environ.get("ITERS", 12))):
    t0 = time.time()
    b = pcbnew.LoadBoard(inp)
    hist = np.zeros((NL, N, N), np.float32)
    failed = []
    for it in range(iters):
        refill(b)
        B = Board(b)
        todo = open_nets(B)
        print(f"iter {it}: {len(todo)} nets open, {sum(n - 1 for _, n in todo)} joins",
              round(time.time() - t0, 1), "s", flush=True)
        if not todo:
            break
        tot = sum(n - 1 for _, n in todo)
        if it and (not hasattr(main, "best") or tot < main.best):
            main.best = tot; b.Save(outp + ".best.kicad_pcb"); print("  saved best", tot, flush=True)
        prev_failed = failed; failed = []
        for name, _ in sorted(todo, key=lambda t: (t[0] not in prev_failed, t[1])):
            left, _ = join_net(B, name, hist=hist)
            if left:
                failed.append(name)
        print("  strict pass left", len(failed), flush=True)
        if not failed:
            continue
        if os.environ.get("SOFT", "1") == "0":
            break
        rips = set()
        B.pen = 25.0 * (1.25 ** it)
        for name in failed:
            left, rip = join_net(B, name, soft=True, hist=hist)
            rips |= rip
        print("  soft pass ripped", len(rips), "items", flush=True)
        for r in rips:
            b.Remove(r)
        b.Save(outp)
    refill(b)
    b.Save(outp)
    B = Board(pcbnew.LoadBoard(outp))
    left = open_nets(B)
    print("final open:", left, round(time.time() - t0, 1), "s")
    return left


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
