import os
"""Grid router for lora_adapter (adapted from drone-mini/scripts/route.py).

Stackup: F.Cu (sig) / In1 GND plane / In2 +3V3 plane / B.Cu (sig), JLC04161H-7628.
Plane nets get a via in big pads (>= 1.2 mm both ways) or a short fanout to a via (no
via-in-pad on small pads: 4-layer boards are not filled/capped by default). Every other net
is routed with A* (C core in astar.c) on F and B, with rip-up and history costs (PathFinder).

usage: python3 route.py in.kicad_pcb out.kicad_pcb
"""
import sys, math, time, ctypes, os
import numpy as np
import pcbnew
from scipy import ndimage
from matplotlib.path import Path

import design
RES = 0.05
X0 = -32.5
N = 1300   # covers -32.5 .. 32.5 mm
SL = [pcbnew.F_Cu, pcbnew.B_Cu]
NL = len(SL)
PLANES = {"GND": pcbnew.In1_Cu, "+3V3": pcbnew.In2_Cu}
CLR = 0.13         # copper clearance
MARG = 0.045       # raster margin
VIA_D, VIA_DRILL = 0.5, 0.3
EDGE = 0.35
DEFAULT_W = 0.15
WIDTH = dict(design.WIDTH)
PLANE_FANOUT_W = 0.25

lib = ctypes.CDLL(os.environ.get("ASTAR_LIB", "/tmp/claude-0/libastar.so"))
lib.astar.restype = ctypes.c_int
lib.astar.argtypes = [ctypes.c_int] * 3 + [ctypes.c_void_p] * 4 + [ctypes.c_float] * 2 + \
    [ctypes.c_void_p, ctypes.c_int] + [ctypes.c_int] * 4

MM = pcbnew.FromMM
V = pcbnew.VECTOR2I


def c2w(i):
    return X0 + (i + 0.5) * RES


def w2c(x):
    return int(round((x - X0) / RES - 0.5))


def disk(r):
    k = int(math.ceil(r))
    y, x = np.mgrid[-k:k + 1, -k:k + 1]
    return (x * x + y * y) <= r * r + 1e-9


class Router:
    def __init__(self, board):
        self.b = board
        self.own = np.full((NL, N, N), -1, np.int32)     # copper owner (net idx), -2 obstacle
        self.fixed = np.zeros((NL, N, N), bool)           # pads / obstacles (not rip-able)
        self.hist = np.zeros((NL, N, N), np.float32)
        self.nets = {}
        self.netnames = []
        self.terms = {}        # net -> list of (pad, mask cells per layer as list of (l, ys, xs))
        self.routes = {}       # net -> dict(segs=[(l,(x0,y0),(x1,y1),w)], vias=[(x,y)], cells=[(l,ys,xs)])
        self.plane_items = []  # (net, kind, data)
        self.via_xy = []       # all vias placed (x, y, netidx) for hole spacing
        self._obstacles()
        self._pads()
        self._via_pref()
        self._via_keepouts()

    # ------------------------------------------------------------- setup
    def nid(self, name):
        if name not in self.nets:
            self.nets[name] = len(self.netnames)
            self.netnames.append(name)
        return self.nets[name]

    def _obstacles(self):
        ys, xs = np.mgrid[0:N, 0:N]
        X = c2w(xs); Y = c2w(ys)
        Bd = design.BOARD
        sh = EDGE - CLR            # copper band so that clearance dilation gives EDGE
        bx0, bx1, by0, by1, br = Bd["x0"] + sh, Bd["x1"] - sh, Bd["y0"] + sh, Bd["y1"] - sh, Bd["r"] - sh
        inside = (X >= bx0) & (X <= bx1) & (Y >= by0) & (Y <= by1)
        for cx, cy, sx, sy in [(bx0 + br, by0 + br, -1, -1), (bx1 - br, by0 + br, 1, -1),
                               (bx0 + br, by1 - br, -1, 1), (bx1 - br, by1 - br, 1, 1)]:
            corner = (sx * (X - cx) > 0) & (sy * (Y - cy) > 0) & ((X - cx) ** 2 + (Y - cy) ** 2 > br * br)
            inside &= ~corner
        out = ~inside
        for l in range(NL):
            self.own[l][out] = -2
            self.fixed[l][out] = True
        self.inside_via = inside   # via centre extra check done via dilation
        def rect(r, layers):
            x0, y0, x1, y1 = r
            m = (X >= x0 + CLR) & (X <= x1 - CLR) & (Y >= y0 + CLR) & (Y <= y1 - CLR)
            for l in layers:
                self.own[l][m] = -2
                self.fixed[l][m] = True
        for r in design.KEEP_ALL:
            rect(r, range(NL))
        for r in design.KEEP_F:
            rect(r, [0])
        for r in getattr(design, "KEEP_IN", []):
            rect(r, range(1, NL))
        # rule areas carried by footprints (e.g. the U.FL keepout under its signal pin)
        self.fp_vko = np.zeros((N, N), bool)
        for fp in self.b.GetFootprints():
            for z in fp.Zones():
                if not z.GetIsRuleArea():
                    continue
                o = z.Outline().Outline(0)
                pts = np.array([(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())])
                x0_, y0_ = pts.min(0) - 0.5; x1_, y1_ = pts.max(0) + 0.5
                j0, j1 = max(0, w2c(x0_)), min(N, w2c(x1_) + 1); i0, i1 = max(0, w2c(y0_)), min(N, w2c(y1_) + 1)
                yy, xx = np.mgrid[i0:i1, j0:j1]
                P_ = np.stack([c2w(xx).ravel(), c2w(yy).ravel()], 1)
                m = Path(pts).contains_points(P_, radius=CLR).reshape(yy.shape)
                if z.GetDoNotAllowVias():
                    self.fp_vko[i0:i1, j0:j1] |= Path(pts).contains_points(P_, radius=VIA_D / 2 + CLR).reshape(yy.shape)
                if z.GetDoNotAllowTracks():
                    for li, L in enumerate(SL):
                        if z.IsOnLayer(L):
                            sub = self.own[li, i0:i1, j0:j1]; fs = self.fixed[li, i0:i1, j0:j1]
                            mm_ = m & (sub == -1)
                            sub[mm_] = -2; fs[mm_] = True
        # holes (NPTH / mounting)
        for fp in self.b.GetFootprints():
            for p in fp.Pads():
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH or (p.GetDrillSize().x > 0 and not p.IsOnCopperLayer()):
                    d = p.GetDrillSize().x / 1e6
                    pos = p.GetPosition()
                    self._mark_disk(pos.x / 1e6, pos.y / 1e6, d / 2 + 0.2 - CLR, -2, True)

    def _mark_disk(self, x, y, r, val, fixed, layers=None):
        cx, cy = (x - X0) / RES - 0.5, (y - X0) / RES - 0.5
        k = int(r / RES) + 2
        i0, i1 = max(0, int(cy) - k), min(N, int(cy) + k + 2)
        j0, j1 = max(0, int(cx) - k), min(N, int(cx) + k + 2)
        yy, xx = np.mgrid[i0:i1, j0:j1]
        m = ((xx - cx) ** 2 + (yy - cy) ** 2) * RES * RES <= (r + 0.025) ** 2
        for l in (layers if layers is not None else range(NL)):
            sub = self.own[l, i0:i1, j0:j1]
            sub[m] = val
            if fixed:
                self.fixed[l, i0:i1, j0:j1][m] = True
        return (i0, i1, j0, j1, m)

    def _pad_cells(self, pad, L):
        poly = pcbnew.SHAPE_POLY_SET()
        pad.TransformShapeToPolygon(poly, L, 0, 2000)
        cells = []
        for k in range(poly.OutlineCount()):
            o = poly.Outline(k)
            pts = np.array([(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())])
            x0, y0 = pts.min(0); x1, y1 = pts.max(0)
            j0, j1 = max(0, w2c(x0) - 1), min(N, w2c(x1) + 2)
            i0, i1 = max(0, w2c(y0) - 1), min(N, w2c(y1) + 2)
            yy, xx = np.mgrid[i0:i1, j0:j1]
            P = np.stack([c2w(xx).ravel(), c2w(yy).ravel()], 1)
            m = Path(pts).contains_points(P, radius=1e-6).reshape(yy.shape)
            sh = getattr(design, "ROUTER_SHRINK", {}).get(pad.GetParent().GetReference())
            if sh:   # fine-pitch pads with a local clearance below CLR: rasterise them smaller
                X_, Y_ = c2w(xx), c2w(yy)
                m &= (X_ >= x0 + sh) & (X_ <= x1 - sh) & (Y_ >= y0 + sh) & (Y_ <= y1 - sh)
            if not m.any():   # tiny pad: take nearest cell
                m[(i1 - i0) // 2, (j1 - j0) // 2] = True
            cells.append((yy[m], xx[m]))
        ys = np.concatenate([c[0] for c in cells]); xs = np.concatenate([c[1] for c in cells])
        return ys, xs

    def _pads(self):
        for fp in self.b.GetFootprints():
            for p in fp.Pads():
                name = p.GetNetname()
                if not p.IsOnCopperLayer():
                    continue
                nidx = self.nid(name) if name else -3
                cells = []
                for li, L in enumerate(SL):
                    if p.IsOnLayer(L):
                        ys, xs = self._pad_cells(p, L)
                        self.own[li, ys, xs] = nidx if nidx >= 0 else -2
                        self.fixed[li, ys, xs] = True
                        cells.append((li, ys, xs))
                if name and cells:
                    self.terms.setdefault(nidx, []).append((p, cells))

    def _via_keepouts(self):
        """No vias in the antenna keepout(s)."""
        self.vko = np.zeros((N, N), bool)
        for x0, y0, x1, y1 in design.KEEP_ALL:
            self.vko[max(0, w2c(y0 - 0.4)):w2c(y1 + 0.4) + 1, max(0, w2c(x0 - 0.4)):w2c(x1 + 0.4) + 1] = True
        for x0, y0, x1, y1 in getattr(design, "KEEP_IN", []):
            self.vko[max(0, w2c(y0 - 0.4)):w2c(y1 + 0.4) + 1, max(0, w2c(x0 - 0.4)):w2c(x1 + 0.4) + 1] = True
        for x0, y0, x1, y1 in getattr(design, "VIA_KEEP", []):   # via centres, exact
            self.vko[max(0, w2c(y0)):w2c(y1) + 1, max(0, w2c(x0)):w2c(x1) + 1] = True
        self.vko |= self.fp_vko
        self.vko_allowed = set()
        self.vko_plane = np.zeros((N, N), bool)

    def _via_pref(self):
        """Fanout vias stay out of the area around fine-pitch parts (on either side) so the
        signal escape from those parts is not boxed in by plane vias."""
        self.pref = np.ones((N, N), bool)
        for fp in self.b.GetFootprints():
            if len(list(fp.Pads())) < 14:
                continue
            bb = fp.GetBoundingBox(False, False)
            e = 0.7
            j0, j1 = max(0, w2c(bb.GetX() / 1e6 - e)), min(N, w2c(bb.GetRight() / 1e6 + e) + 1)
            i0, i1 = max(0, w2c(bb.GetY() / 1e6 - e)), min(N, w2c(bb.GetBottom() / 1e6 + e) + 1)
            self.pref[i0:i1, j0:j1] = False
        # per side: via sites at least 0.5 mm from the other side's pads
        self.pref_side = []
        for l in range(NL):
            padm = self.fixed[l] & (self.own[l] != -2)
            self.pref_side.append(ndimage.distance_transform_edt(~padm) > 0.5 / RES)

    # ------------------------------------------------------------- helpers
    def window(self, cells_list, pad=2.0):
        ys = np.concatenate([c[1] for c in cells_list]); xs = np.concatenate([c[2] for c in cells_list])
        k = int(pad / RES)
        return (max(0, ys.min() - k), min(N, ys.max() + k + 1), max(0, xs.min() - k), min(N, xs.max() + k + 1))

    def blocked(self, net, win, w, soft):
        """Return (hard, softmask) blocked maps for a centreline of width w in window."""
        i0, i1, j0, j1 = win
        R = (w / 2 + CLR + MARG) / RES
        hard = np.zeros((NL, i1 - i0, j1 - j0), bool)
        sm = np.zeros_like(hard)
        for l in range(NL):
            o = self.own[l, i0:i1, j0:j1]
            f = self.fixed[l, i0:i1, j0:j1]
            other = (o != -1) & (o != net)
            hf = other & f
            if hf.any():
                hard[l] = ndimage.distance_transform_edt(~hf) < R
            st = other & ~f
            if st.any():
                d = ndimage.distance_transform_edt(~st) < R
                if soft:
                    sm[l] = d
                else:
                    hard[l] |= d
        return hard, sm

    def via_ok(self, net, win, plane=False):
        i0, i1, j0, j1 = win
        R = (VIA_D / 2 + CLR + MARG) / RES
        ok = np.ones((i1 - i0, j1 - j0), bool)
        for l in range(NL):
            o = self.own[l, i0:i1, j0:j1]
            other = (o != -1) & (o != net)
            if other.any():
                ok &= ~(ndimage.distance_transform_edt(~other) < R)
        if self.netnames[net] not in self.vko_allowed:
            ok &= ~self.vko[i0:i1, j0:j1]
        if plane:
            ok &= ~self.vko_plane[i0:i1, j0:j1]
        # hole-to-hole spacing against every via already placed
        for (x, y, n) in self.via_xy:
            cx, cy = w2c(x) - j0, w2c(y) - i0
            k = int(0.5 / RES) + 1
            if -k <= cx < (j1 - j0) + k and -k <= cy < (i1 - i0) + k:
                a0, a1 = max(0, cy - k), min(i1 - i0, cy + k + 1)
                b0, b1 = max(0, cx - k), min(j1 - j0, cx + k + 1)
                yy, xx = np.mgrid[a0:a1, b0:b1]
                lim = 0.56 if n == net else 0.64
                ok[a0:a1, b0:b1] &= ((yy - cy) ** 2 + (xx - cx) ** 2) * RES * RES > lim * lim
        return ok

    def add_via(self, net, x, y):
        self._mark_disk(x, y, VIA_D / 2, net, False)
        self.via_xy.append((x, y, net))

    def add_path_copper(self, net, l, ys, xs, w):
        """mark trace copper of width w around centreline cells."""
        r = (w / 2 + 0.02) / RES
        if len(ys) == 0:
            return
        i0, i1 = max(0, ys.min() - 8), min(N, ys.max() + 9)
        j0, j1 = max(0, xs.min() - 8), min(N, xs.max() + 9)
        m = np.zeros((i1 - i0, j1 - j0), bool)
        m[ys - i0, xs - j0] = True
        m = ndimage.binary_dilation(m, structure=disk(r))
        sub = self.own[l, i0:i1, j0:j1]
        free = (sub == -1) | (sub == net)
        sub[m & free] = net
        # cells already owned by another (ripped later) net stay; conflict check handles them

    # ------------------------------------------------------------- A*
    def astar(self, cost, vok, src, dst, via_cost=12.0, bend=0.4):
        L, H, W = cost.shape
        cost = np.ascontiguousarray(cost, np.float32)
        vok = np.ascontiguousarray(vok, np.float32)
        src = np.ascontiguousarray(src, np.uint8)
        dst = np.ascontiguousarray(dst, np.uint8)
        ys, xs = np.nonzero(dst.any(0))
        if len(ys) == 0:
            return None
        out = np.zeros(L * H * W if L * H * W < 4000000 else 4000000, np.int32)
        n = lib.astar(L, H, W, cost.ctypes.data, vok.ctypes.data, src.ctypes.data, dst.ctypes.data,
                      via_cost, bend, out.ctypes.data, len(out),
                      int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
        if n < 0:
            return None
        idx = out[:n][::-1]
        l = idx // (H * W); y = (idx // W) % H; x = idx % W
        return l, y, x

    # ------------------------------------------------------------- plane nets
    def plane_net(self, net):
        name = self.netnames[net]
        pads = self.terms.get(net, [])
        # big pads first so that their vias exist before small fanouts look for a target
        pads = sorted(pads, key=lambda t: -(t[0].GetSize().x * t[0].GetSize().y))
        conn = np.zeros((NL, N, N), bool)    # copper already tied to the plane
        fails = []
        for pad, cells in pads:
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                continue
            l, ys, xs = cells[0]
            bigfp = len(list(pad.GetParent().Pads())) >= 14
            win = self.window([(l, ys, xs)], 3.0 if bigfp else 1.6)
            i0, i1, j0, j1 = win
            sz = pad.GetSize(); sx, sy = sz.x / 1e6, sz.y / 1e6
            ang = pad.GetOrientation().AsDegrees() % 180
            if 45 < ang < 135:
                sx, sy = sy, sx
            pos = pad.GetPosition(); px, py = pos.x / 1e6, pos.y / 1e6
            placed = 0
            if min(sx, sy) >= 1.2:
                cand = []
                if sx >= 1.2 and sy >= 1.2:
                    P_ = 1.0   # via pitch in big pads: leaves a 0.6 mm channel between vias on the other side
                    nx = max(1, int((sx - VIA_D - 0.1) / P_) + 1); ny = max(1, int((sy - VIA_D - 0.1) / P_) + 1)
                    for a in range(nx):
                        for c in range(ny):
                            cand.append((px - (nx - 1) * P_ / 2 + a * P_, py - (ny - 1) * P_ / 2 + c * P_))
                else:
                    cand.append((px, py))
                big = len(cand) > 1
                opp = 1 - l
                for (x, y) in cand:
                    vok = self.via_ok(net, win, plane=True)
                    ci, cj = w2c(y) - i0, w2c(x) - j0
                    # through vias must not land on (or crowd) pads of the other side
                    if not self.pref_side[opp][w2c(y), w2c(x)]:
                        continue
                    if 0 <= ci < vok.shape[0] and 0 <= cj < vok.shape[1] and vok[ci, cj]:
                        self.add_via(net, c2w(w2c(x)), c2w(w2c(y)))
                        self.plane_items.append((net, "via", (c2w(w2c(x)), c2w(w2c(y)))))
                        placed += 1
            if placed:
                conn[l, ys, xs] = True
                for (x, y, n) in self.via_xy[-placed:]:
                    pass
                continue
            if conn[l, ys, xs].any():
                continue
            # fanout on the pad's layer to a via site, or to copper already on the plane
            w = PLANE_FANOUT_W if min(sx, sy) >= 0.35 else 0.15
            hard, _ = self.blocked(net, win, w, False)
            cost = np.where(hard[l], -1.0, 1.0).astype(np.float32)[None] + 0
            # keep fanouts away from other nets' pads so they don't wall signal pads in
            o = self.own[l, i0:i1, j0:j1]
            op = self.fixed[l, i0:i1, j0:j1] & (o >= 0) & (o != net)
            if op.any():
                near = ndimage.distance_transform_edt(~op) < 0.5 / RES
                cost[0][near & (cost[0] > 0)] = 30.0
            cost[0][ys - i0, xs - j0] = 1.0
            vok = self.via_ok(net, win, plane=True)
            src = np.zeros((1, i1 - i0, j1 - j0), np.uint8); src[0][ys - i0, xs - j0] = 1
            c2 = conn[l, i0:i1, j0:j1] & (cost[0] > 0)
            novia = np.full((i1 - i0, j1 - j0), -1.0, np.float32)
            res = None
            for pref in (True, False):
                dst = np.zeros_like(src)
                dst[0] = vok & (cost[0] > 0)
                if pref:
                    opp = 1 - l
                    dst[0] &= self.pref[i0:i1, j0:j1] & self.pref_side[opp][i0:i1, j0:j1]
                dst[0] |= c2
                dst[0][ys - i0, xs - j0] = 0
                res = self.astar(cost, novia, src, dst)
                if res is not None and (len(res[0]) < 30 or not pref or bigfp):
                    break
            if res is None:
                fails.append(pad)
                continue
            _, py_, px_ = res
            gy, gx = py_[-1], px_[-1]
            self.add_path_copper(net, l, py_ + i0, px_ + j0, w)
            self.plane_items.append((net, "trace", (l, py_ + i0, px_ + j0, w)))
            conn[l, ys, xs] = True
            conn[l, py_ + i0, px_ + j0] = True
            if not c2[gy, gx]:
                x, y = c2w(gx + j0), c2w(gy + i0)
                self.add_via(net, x, y)
                self.plane_items.append((net, "via", (x, y)))
                d = self._mark_disk(x, y, VIA_D / 2, net, False)
        return fails

    # ------------------------------------------------------------- signal nets (PathFinder)
    HALO = (CLR + DEFAULT_W / 2 + 0.01) / RES   # a centreline closer than this to other copper breaks clearance

    def pf_init(self):
        self.U = np.zeros((NL, N, N), np.int16)
        self.copper = {}     # net -> list of (l, ys, xs) copper cells
        self.halo = {}       # net -> list of (l, ys, xs) halo cells
        self.paths = {}      # net -> list of (l, y, x) centreline arrays
        self.vias_of = {}

    def _halo_cells(self, cop):
        out = []
        r = disk(self.HALO)
        merged = {}
        for (l, ys, xs) in cop:
            merged.setdefault(int(l), []).append((ys, xs))
        cop = [(l, np.concatenate([a for a, b in v]), np.concatenate([b for a, b in v])) for l, v in merged.items()]
        for (l, ys, xs) in cop:
            if len(ys) == 0:
                continue
            k = int(self.HALO) + 2
            i0, i1 = max(0, ys.min() - k), min(N, ys.max() + k + 1)
            j0, j1 = max(0, xs.min() - k), min(N, xs.max() + k + 1)
            m = np.zeros((i1 - i0, j1 - j0), bool)
            m[ys - i0, xs - j0] = True
            m = ndimage.binary_dilation(m, structure=r)
            yy, xx = np.nonzero(m)
            out.append((l, yy + i0, xx + j0))
        return out

    def pf_rip(self, net):
        for (l, ys, xs) in self.halo.pop(net, []):
            np.subtract.at(self.U[l], (ys, xs), 1)
        self.copper.pop(net, None); self.paths.pop(net, None); self.routes.pop(net, None)
        self.vias_of.pop(net, None)

    def pf_add(self, net, w, cellpaths):
        cop, segs, vias = [], [], []
        rr = disk((w / 2 + 0.02) / RES)
        for (l, y, x) in cellpaths:
            start = 0
            for k in range(1, len(l) + 1):
                if k == len(l) or l[k] != l[k - 1]:
                    ll, ys, xs = l[start], y[start:k], x[start:k]
                    segs.extend(self.to_segments(ll, ys, xs, w))
                    i0, i1 = max(0, ys.min() - 8), min(N, ys.max() + 9)
                    j0, j1 = max(0, xs.min() - 8), min(N, xs.max() + 9)
                    m = np.zeros((i1 - i0, j1 - j0), bool); m[ys - i0, xs - j0] = True
                    m = ndimage.binary_dilation(m, structure=rr)
                    yy, xx = np.nonzero(m); cop.append((int(ll), yy + i0, xx + j0))
                    if k < len(l):
                        vx, vy = int(x[k]), int(y[k])
                        vias.append((c2w(vx), c2w(vy)))
                        rv = int(math.ceil((VIA_D / 2 + 0.025) / RES))
                        yy, xx = np.mgrid[-rv:rv + 1, -rv:rv + 1]
                        mm = (yy * yy + xx * xx) * RES * RES <= (VIA_D / 2 + 0.025) ** 2
                        yy, xx = yy[mm] + vy, xx[mm] + vx
                        ok = (yy >= 0) & (yy < N) & (xx >= 0) & (xx < N)
                        for lv in range(NL):
                            cop.append((lv, yy[ok], xx[ok]))
                    start = k
        self.copper[net] = cop
        self.halo[net] = self._halo_cells(cop)
        for (l, ys, xs) in self.halo[net]:
            np.add.at(self.U[l], (ys, xs), 1)
        self.paths[net] = cellpaths
        self.routes[net] = dict(segs=segs, vias=vias, w=w)

    def pf_route(self, net, pf, pad=2.0, via_cost=10.0):
        name = self.netnames[net]
        w = WIDTH.get(name, DEFAULT_W)
        terms = self.terms[net]
        allcells = [c for t in terms for c in t[1]]
        win = self.window(allcells, pad)
        i0, i1, j0, j1 = win
        H, W = i1 - i0, j1 - j0
        hard, _ = self.blocked(net, win, w, False)
        Uw = self.U[:, i0:i1, j0:j1].astype(np.float32)
        extra = (w - DEFAULT_W) / 2 / RES
        if extra > 0.3:
            Uw = np.stack([ndimage.maximum_filter(Uw[l], footprint=disk(extra)) for l in range(NL)])
        cost = (1.0 + self.hist[:, i0:i1, j0:j1]) * (1.0 + pf * Uw)
        cost[hard] = -1
        vok = self.via_ok(net, win) & (cost > 0).all(0)
        if name in getattr(design, "TOP_ONLY", ()):   # RF: one layer over solid GND, no vias
            cost[1:] = -1
            vok[:] = False
        Uv = sum(ndimage.maximum_filter(self.U[l, i0:i1, j0:j1].astype(np.float32), footprint=disk(3.2))
                 for l in range(NL))
        vmap = np.where(vok, pf * Uv * 4.0 + self.hist[:, i0:i1, j0:j1].sum(0), -1.0).astype(np.float32)
        tmask = []
        for pad_, cells in terms:
            m = np.zeros((NL, H, W), bool)
            for (l, ys, xs) in cells:
                m[l, ys - i0, xs - j0] = True
            tmask.append(m)
        for m in tmask:
            cost[m] = np.maximum(cost[m], 1.0)
        tree = tmask[0].copy()
        left = list(range(1, len(tmask)))
        cellpaths = []
        while left:
            # stacked pads (e.g. USB-C A4/B9) are already in the tree: drop them
            left = [k for k in left if not (tmask[k] & tree).any()]
            if not left:
                break
            dst = np.zeros((NL, H, W), bool)
            for k in left:
                dst |= tmask[k]
            res = self.astar(cost, vmap, tree, dst & ~tree, via_cost=via_cost)
            if res is None:
                return False
            l, y, x = res
            for k in [k for k in left if tmask[k][l[-1], y[-1], x[-1]]]:
                tree |= tmask[k]; left.remove(k)
            tree[l, y, x] = True
            cellpaths.append((l + 0, y + i0, x + j0))
        self.pf_add(net, w, cellpaths)
        return True

    @staticmethod
    def to_segments(l, ys, xs, w):
        pts = list(zip(xs.tolist(), ys.tolist()))
        if len(pts) == 1:
            return []
        out = []
        a = pts[0]
        d = (pts[1][0] - a[0], pts[1][1] - a[1])
        prev = pts[1]
        for p in pts[2:]:
            nd = (p[0] - prev[0], p[1] - prev[1])
            if nd != d:
                out.append((l, a, prev)); a = prev; d = nd
            prev = p
        out.append((l, a, prev))
        return [(int(s[0]), (c2w(s[1][0]), c2w(s[1][1])), (c2w(s[2][0]), c2w(s[2][1])), w) for s in out]

    def pf_overlaps(self, net):
        """centreline cells of `net` that sit in another net's halo, and vias too close to
        another net's via (hole and copper spacing)"""
        bad = []
        mine = self.routes.get(net, {}).get("vias", [])
        if mine:
            others = [(x, y) for n, r in self.routes.items() if n != net for (x, y) in r["vias"]]
            others += [(x, y) for (x, y, n) in self.via_xy if n != net]
            for (x, y) in mine:
                if any((x - a) ** 2 + (y - c) ** 2 < 0.64 ** 2 for (a, c) in others):
                    j, i = w2c(x), w2c(y)
                    bad.append((np.array([0, 1]), np.array([i, i]), np.array([j, j])))
        own = {}
        for (l, ys, xs) in self.halo.get(net, []):
            own.setdefault(l, []).append((ys, xs))
        padm = self.fixed  # own pad cells are already copper; only new copper counts
        for (l, y, x) in self.paths.get(net, []):
            u = self.U[l, y, x].astype(np.int32) - 1      # minus our own halo
            m = (u > 0) & ~((self.own[l, y, x] == net) & padm[l, y, x])
            if m.any():
                bad.append((l[m], y[m], x[m]))
        return bad

def run(inp, outp, max_iter=6):
    t0 = time.time()
    b = pcbnew.LoadBoard(inp)
    R = Router(b)
    print("raster ready", round(time.time() - t0, 1), "s")
    plane_fail = {}
    for name in PLANES:
        if name in R.nets:
            f = R.plane_net(R.nets[name])
            plane_fail[name] = [(p.GetParent().GetReference(), p.GetNumber()) for p in f]
    for name in PLANES:
        if name in R.nets:
            k = R.nets[name]
            R.fixed |= (R.own == k)
    print("planes done", round(time.time() - t0, 1), "s; fanout failures:", plane_fail)
    sig = [n for n in R.terms if R.netnames[n] not in PLANES and len(R.terms[n]) >= 2]

    def hpwl(n):
        c = [cc for t in R.terms[n] for cc in t[1]]
        ys = np.concatenate([x[1] for x in c]); xs = np.concatenate([x[2] for x in c])
        return (ys.max() - ys.min()) + (xs.max() - xs.min())
    R.pf_init()
    order = sorted(sig, key=lambda n: (-WIDTH.get(R.netnames[n], DEFAULT_W), hpwl(n)))   # wide power nets first
    pf = 0.6
    for it in range(int(os.environ.get('ITER', 40))):
        for n in order:
            R.pf_rip(n)
            ok = R.pf_route(n, pf, pad=2.0)
            if ok and R.pf_overlaps(n):
                R.pf_rip(n); ok = R.pf_route(n, pf, pad=6.0)
            if not ok:
                ok = R.pf_route(n, pf, pad=6.0) or R.pf_route(n, pf, pad=40.0)
        nbad = 0
        for n in order:
            bad = R.pf_overlaps(n)
            if bad:
                nbad += 1
                for (l, y, x) in bad:
                    R.hist[l, y, x] += 0.6
        routed = sum(1 for n in order if n in R.routes)
        print(f"iter {it}: routed {routed}/{len(order)} with overlaps {nbad} pf {pf:.2f}",
              round(time.time() - t0, 1), "s", flush=True)
        if nbad == 0 and routed == len(order):
            break
        pf *= 1.5
        # reroute congested nets first next time
        order = sorted(order, key=lambda n: (0 if R.pf_overlaps(n) or n not in R.routes else 1, -WIDTH.get(R.netnames[n], DEFAULT_W), hpwl(n)))
    if os.environ.get('DUMP'):
        import pickle
        pickle.dump(dict(U=R.U, paths=R.paths, halo=R.halo, own=R.own, fixed=R.fixed, names=R.netnames, terms={n:[[(int(l),ys,xs) for (l,ys,xs) in t[1]] for t in R.terms[n]] for n in sig}, routes=R.routes, order=order, unrouted=[n for n in sig if n not in R.routes]), open(os.environ['DUMP'],'wb'))
    for n in sig:
        if n in R.routes and R.pf_overlaps(n):
            R.pf_rip(n)
    unrouted = [R.netnames[n] for n in sig if n not in R.routes]
    print("unrouted:", unrouted)
    write(b, R, outp)
    return R, unrouted


def write(b, R, outp):
    netinfo = {R.netnames[i]: b.FindNet(R.netnames[i]) for i in range(len(R.netnames))}
    def track(l, a, c, w, name):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(V(MM(float(a[0])), MM(float(a[1])))); t.SetEnd(V(MM(float(c[0])), MM(float(c[1]))))
        t.SetWidth(MM(w)); t.SetLayer(SL[l]); t.SetNet(netinfo[name]); b.Add(t)
    def via(x, y, name):
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(V(MM(float(x)), MM(float(y)))); v.SetWidth(MM(VIA_D)); v.SetDrill(MM(VIA_DRILL))
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(netinfo[name]); b.Add(v)
    for net, r in R.routes.items():
        name = R.netnames[net]
        for (l, a, c, w) in r["segs"]:
            track(l, a, c, w, name)
        for (x, y) in r["vias"]:
            via(x, y, name)
    for (net, kind, data) in R.plane_items:
        name = R.netnames[net]
        if kind == "via":
            via(data[0], data[1], name)
        else:
            l, ys, xs, w = data
            for s in Router.to_segments(l, ys, xs, w):
                track(*s, name)
    b.Save(outp)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
