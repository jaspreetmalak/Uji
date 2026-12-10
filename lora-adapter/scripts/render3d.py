"""Ray-traced 3D preview of the LoRa adapter (board textures from the real copper/silk,
parts as simple bodies). usage: render3d.py board.kicad_pcb outdir"""
import sys, os, math
import numpy as np
import pcbnew
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design

B = design.BOARD
X0, X1, Y0, Y1, R = B["x0"], B["x1"], B["y0"], B["y1"], B["r"]
TH = 0.8
PX = 24  # texture px per mm
MASK = (22, 92, 48); CU_UNDER = (48, 128, 62); GOLD = (214, 172, 82); SILK = (240, 240, 235)


def rings(item, layer):
    ps = pcbnew.SHAPE_POLY_SET()
    try:
        item.TransformShapeToPolygon(ps, layer, 0, 3000)
    except Exception:
        item.TransformTextToPolySet(ps, 0, 3000, pcbnew.ERROR_INSIDE) if hasattr(pcbnew, "ERROR_INSIDE") else None
    out = []
    for k in range(ps.OutlineCount()):
        o = ps.Outline(k)
        out.append([(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())])
    return out


def layer_tex(b, cu, mask_l, silk_l):
    W, H = int((X1 - X0) * PX), int((Y1 - Y0) * PX)
    im = Image.new("RGB", (W, H), MASK)
    d = ImageDraw.Draw(im)
    P = lambda pts: [((x - X0) * PX, (y - Y0) * PX) for x, y in pts]
    for z in b.Zones():
        if z.GetIsRuleArea() or not z.IsOnLayer(cu):
            continue
        fp_ = z.GetFilledPolysList(cu)
        for k in range(fp_.OutlineCount()):
            o = fp_.Outline(k)
            d.polygon(P([(o.CPoint(i).x / 1e6, o.CPoint(i).y / 1e6) for i in range(o.PointCount())]), fill=CU_UNDER)
            for h in range(fp_.HoleCount(k)):
                hh = fp_.Hole(k, h)
                d.polygon(P([(hh.CPoint(i).x / 1e6, hh.CPoint(i).y / 1e6) for i in range(hh.PointCount())]), fill=MASK)
    for t in b.GetTracks():
        if t.IsOnLayer(cu):
            for r in rings(t, cu):
                d.polygon(P(r), fill=CU_UNDER)
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.IsOnLayer(mask_l):
                for r in rings(p, cu):
                    d.polygon(P(r), fill=GOLD)
        for g in fp.GraphicalItems():
            if g.GetLayer() == silk_l:
                for r in rings(g, silk_l):
                    d.polygon(P(r), fill=SILK)
    for g in b.GetDrawings():
        if g.GetLayer() == silk_l:
            for r in rings(g, silk_l):
                d.polygon(P(r), fill=SILK)
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            c = t.GetPosition(); rr = t.GetDrill() / 2e6
            x, y = (c.x / 1e6 - X0) * PX, (c.y / 1e6 - Y0) * PX
            d.ellipse([x - rr * PX, y - rr * PX, x + rr * PX, y + rr * PX], fill=(30, 50, 32))
    return np.asarray(im, dtype=np.float32) / 255.0


def text_tex(w, h, lines, bg, fg, scale=40):
    im = Image.new("RGB", (int(w * scale), int(h * scale)), bg)
    d = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(scale * 1.1))
        f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", int(scale * 0.8))
    except Exception:
        f = f2 = ImageFont.load_default()
    y = im.height * 0.5 - (len(lines) * scale * 1.3) / 2
    for i, s in enumerate(lines):
        ff = f if i == 0 else f2
        tw = d.textlength(s, font=ff)
        d.text(((im.width - tw) / 2, y), s, fill=fg, font=ff)
        y += scale * 1.4
    return np.asarray(im, dtype=np.float32) / 255.0


def antenna_tex(w, h, scale=40):
    im = Image.new("RGB", (int(w * scale), int(h * scale)), (28, 30, 34))
    d = ImageDraw.Draw(im)
    lw = int(0.5 * scale); x = 1.0 * scale; yb, yt = 0.6 * scale, (h - 0.8) * scale
    pts = [(x, im.height - 0.3 * scale)]
    up = True
    while x < im.width - 1.6 * scale:
        pts += [(x, yb if up else yt), (x + 1.3 * scale, yb if up else yt)]
        x += 1.3 * scale; up = not up
    d.line(pts, fill=(196, 160, 80), width=lw, joint="curve")
    return np.asarray(im, dtype=np.float32) / 255.0


# ---------- scene ----------
boxes = []  # (lo, hi, base_rgb, metal, tex{face:img}, kind)
PLUG = []   # x, z of the USB-C plug axis (set by build)


def kc2w(x, y):
    return x, -y


def add(cx, cy, sx, sy, z0, z1, rgb, metal=0.0, tex=None, rot=0, kind=None, fn=None):
    if rot % 180 == 90:
        sx, sy = sy, sx
    X, Y = kc2w(cx, cy)
    boxes.append(dict(lo=np.array([X - sx / 2, Y - sy / 2, z0], np.float32),
                      hi=np.array([X + sx / 2, Y + sy / 2, z1], np.float32),
                      rgb=np.array(rgb, np.float32) / 255.0, metal=metal, tex=tex or {}, kind=kind, fn=fn))


def chip(cx, cy, L, W, H, body, rot, term=0.25):
    add(cx, cy, L - 2 * term, W, 0, H, body, rot=rot)
    for s in (-1, 1):
        o = (L / 2 - term / 2) * s
        dx, dy = (o, 0) if rot % 180 == 0 else (0, o)
        add(cx + dx, cy + dy, term, W, 0, H, (200, 200, 205), metal=0.6, rot=rot)


def build(b):
    pos = {fp.GetReference(): (fp.GetPosition().x / 1e6, fp.GetPosition().y / 1e6, fp.GetOrientationDegrees()) for fp in b.GetFootprints()}
    top = layer_tex(b, pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_SilkS)
    bot = layer_tex(b, pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_SilkS)
    boxes.append(dict(lo=np.array([X0, -Y1, -TH], np.float32), hi=np.array([X1, -Y0, 0], np.float32),
                      rgb=np.array(MASK, np.float32) / 255, metal=0.0, tex={5: top, 4: bot}, kind="board", fn=None))
    for ref, (x, y, r) in pos.items():
        fpid = [fp for fp in b.GetFootprints() if fp.GetReference() == ref][0].GetFPID().GetUniStringLibItemName()
        if "0402" in fpid:
            body = (60, 60, 60) if ref.startswith("R") else (176, 140, 96)
            chip(x, y, 1.0, 0.5, 0.35 if ref.startswith("R") else 0.5, body, r, 0.2)
        elif fpid.startswith("C_0603"):
            chip(x, y, 1.6, 0.8, 0.8, (170, 132, 88), r, 0.3)
        elif fpid.startswith("LED_0603"):
            col = (90, 230, 120) if "green" in [fp for fp in b.GetFootprints() if fp.GetReference() == ref][0].GetValue() else (240, 70, 60)
            chip(x, y, 1.6, 0.8, 0.55, (235, 235, 225), r, 0.3)
            add(x, y, 0.9, 0.6, 0.55, 0.62, col, rot=r)
        elif "SOD-323" in fpid:
            add(x, y, 1.7, 1.25, 0, 0.9, (30, 30, 32), rot=r)
            add(x - 0.6 if r == 0 else x + 0.6, y, 0.25, 1.25, 0.9, 0.91, (200, 200, 200), rot=r)  # cathode band
            for s in (-1, 1):
                add(x + s * 1.1, y, 0.5, 0.35, 0, 0.12, (200, 200, 205), metal=0.6, rot=r)
        elif fpid.startswith("SOT-23"):
            add(x, y, 1.6, 2.9, 0.05, 1.1, (32, 32, 34), rot=r)
            n = 6 if fpid.endswith("6") else 5
            ys_l = [-0.95, 0, 0.95]; ys_r = [-0.95, 0, 0.95] if n == 6 else [-0.95, 0.95]
            for yy in ys_l:
                add(x - 1.15, y + yy, 0.7, 0.4, 0, 0.15, (200, 200, 205), metal=0.6)
            for yy in ys_r:
                add(x + 1.15, y + yy, 0.7, 0.4, 0, 0.15, (200, 200, 205), metal=0.6)
        elif fpid.startswith("ESP32-C6"):
            ys, ye = y - 8.3, y + 8.3  # 16.6 mm long, antenna end toward -y (board top edge)
            add(x, y, 13.2, 16.6, 0, 0.8, (28, 30, 34))
            # antenna top texture on the PCB part not under the shield
            boxes[-1]["tex"] = {}
            ant_h = 5.6
            add(x, ys + ant_h / 2, 13.2, ant_h, 0.8, 0.81, (28, 30, 34), tex={5: antenna_tex(13.2, ant_h)})
            sh_y0, sh_y1 = ys + ant_h + 0.3, ye - 0.3
            add(x, (sh_y0 + sh_y1) / 2, 12.6, sh_y1 - sh_y0, 0.8, 2.4, (196, 198, 204), metal=0.5,
                tex={5: text_tex(12.6, sh_y1 - sh_y0, ["ESP32-C6-MINI-1", "N4", "2.4 GHz  BLE5  802.15.4"], (196, 198, 204), (40, 40, 44))})
        elif fpid.startswith("E22"):
            add(x, y, 14.0, 20.0, 0, 0.9, (30, 70, 150))
            add(x, y - 1.0, 12.4, 16.4, 0.9, 3.0, (196, 198, 204), metal=0.5,
                tex={5: text_tex(12.4, 16.4, ["E22-900M22S", "SX1262", "915 MHz LoRa"], (196, 198, 204), (40, 40, 44))})
        elif fpid.startswith("USB_C_Plug"):
            # straddle-mount plug: plastic body on the board edge; the metal shell (an SDF, see plug_sdfs) past it
            zc = -TH / 2
            add(x, -9.6, 8.6, 2.8, zc - 1.5, zc + 1.5, (34, 34, 36))
            PLUG[:] = [x, zc]
        elif fpid.startswith("Johanson"):
            # 7 x 2 x 0.8 mm ceramic chip antenna with silver end terminals
            add(x, y, 6.0, 2.0, 0, 0.8, (236, 236, 228))
            for s_ in (-1, 1):
                add(x + s_ * 3.25, y, 0.5, 2.0, 0, 0.8, (200, 200, 205), metal=0.6)
        elif fpid.startswith("U.FL"):
            add(x, y, 2.6, 3.0, 0, 0.4, (40, 40, 42))
            add(x, y, 2.0, 2.0, 0.4, 1.25, (214, 172, 82), metal=0.7, kind="ufl")
    return boxes


def usb_fn(face, P, base):
    out = np.repeat(base[None], len(P), 0)
    if face == 3:  # plug tip faces +Y: show the tongue slot
        xx, zz = P[:, 0] + 4.0, P[:, 2] + TH / 2
        hole = (np.abs(xx) < 3.6) & (np.abs(zz) < 0.85)
        out[hole] = (0.06, 0.06, 0.07)
        out[(np.abs(xx) < 3.0) & (np.abs(zz) < 0.3)] = (0.22, 0.22, 0.24)
        return out
    if face == 0:  # mouth faces -X
        yy, zz = P[:, 1], P[:, 2] - 1.58
        hole = (np.abs(yy) < 4.1) & (np.abs(zz) < 1.2)
        out[hole] = (0.05, 0.05, 0.06)
        tongue = (np.abs(yy) < 3.3) & (np.abs(zz) < 0.33)
        out[tongue] = (0.25, 0.25, 0.27)
    return out


def ufl_fn(face, P, base, c):
    out = np.repeat(base[None], len(P), 0)
    if face == 5:
        r = np.hypot(P[:, 0] - c[0], P[:, 1] - c[1])
        out[r > 1.0] = (0.16, 0.16, 0.17)
        out[(r < 0.35)] = (0.85, 0.85, 0.88)
    return out


def _slab(O, D, lo, hi):
    inv = 1.0 / np.where(np.abs(D) < 1e-9, 1e-9, D)
    t1 = (lo - O) * inv; t2 = (hi - O) * inv
    tmin = np.minimum(t1, t2); tmax = np.maximum(t1, t2)
    return tmin, tmax


def render(boxes, eye, target, fov, W, H, light, out, ss=2, sdfs=(), shadows=True):
    w, h = W * ss, H * ss
    eye = np.array(eye, np.float32); target = np.array(target, np.float32)
    f = target - eye; f /= np.linalg.norm(f)
    up = np.array([0, 0, 1], np.float32)
    rt = np.cross(f, up); rt /= np.linalg.norm(rt); u = np.cross(rt, f)
    a = math.tan(math.radians(fov) / 2)
    asp = w / h
    xs = (np.arange(w, dtype=np.float32) + 0.5) / w * 2 - 1
    ys = 1 - (np.arange(h, dtype=np.float32) + 0.5) / h * 2
    gx, gy = np.meshgrid(xs * a * asp, ys * a)
    D2 = f[None, None] + gx[..., None] * rt + gy[..., None] * u
    D2 /= np.linalg.norm(D2, axis=-1, keepdims=True)

    def screen_rect(lo, hi, pad=2):
        cs = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], np.float32)
        v = cs - eye; zc = v @ f
        if (zc <= 0.05).any():
            return 0, h, 0, w
        px = (v @ rt) / zc / (a * asp); py = (v @ u) / zc / a
        c0 = int((px.min() + 1) / 2 * w) - pad; c1 = int((px.max() + 1) / 2 * w) + pad
        r0 = int((1 - py.max()) / 2 * h) - pad; r1 = int((1 - py.min()) / 2 * h) + pad
        return max(0, r0), min(h, r1), max(0, c0), min(w, c1)

    tbest = np.full((h, w), np.inf, np.float32); bidx = np.full((h, w), -1, np.int32); fidx = np.zeros((h, w), np.int8)

    def box_hit(O, D, bx):
        tmin, tmax = _slab(O, D, bx["lo"], bx["hi"])
        tn = tmin.max(-1); tf = tmax.min(-1)
        ok = (tn <= tf) & (tf > 1e-4) & (tn > 1e-4)
        t = np.where(ok, tn, np.inf)
        if bx["kind"] == "board":
            P = O + D * t[..., None]
            cxs = np.clip(P[..., 0], X0 + R, X1 - R); cys = np.clip(P[..., 1], -Y1 + R, -Y0 - R)
            ok &= np.hypot(P[..., 0] - cxs, P[..., 1] - cys) <= R + 1e-3
            t = np.where(ok, t, np.inf)
        ax = tmin.argmax(-1)
        Dax = np.take_along_axis(D, ax[..., None], -1)[..., 0]
        face = (ax * 2 + (Dax < 0)).astype(np.int8)
        return ok, t, face

    for i, bx in enumerate(boxes):
        r0, r1, c0, c1 = screen_rect(bx["lo"], bx["hi"])
        if r0 >= r1 or c0 >= c1:
            continue
        D = D2[r0:r1, c0:c1]
        ok, t, face = box_hit(eye[None, None], D, bx)
        tb = tbest[r0:r1, c0:c1]
        m = ok & (t < tb)
        tb[m] = t[m]; bidx[r0:r1, c0:c1][m] = i; fidx[r0:r1, c0:c1][m] = face[m]

    # signed-distance objects (the case, the phone), sphere traced
    for k, sd in enumerate(sdfs):
        lo, hi = sd["bbox"]
        r0, r1, c0, c1 = screen_rect(np.array(lo, np.float32), np.array(hi, np.float32))
        D = D2[r0:r1, c0:c1].reshape(-1, 3)
        tmin, tmax = _slab(eye[None], D, np.array(lo, np.float32), np.array(hi, np.float32))
        tn = np.maximum(tmin.max(-1), 0); tf = tmax.min(-1)
        act = np.nonzero(tn < tf)[0]
        t = tn[act].copy(); tfar = tf[act]
        tb_flat = tbest[r0:r1, c0:c1].reshape(-1)
        done = np.zeros(len(act), bool); hitm = np.zeros(len(act), bool)
        for _ in range(160):
            idx = np.nonzero(~done)[0]
            if len(idx) == 0:
                break
            P = eye[None] + D[act[idx]] * t[idx, None]
            d = sd["f"](P)
            hit = d < 0.01
            hitm[idx[hit]] = True; done[idx[hit]] = True
            t[idx] += np.maximum(d, 0.01) * 0.9
            far = (t[idx] > tfar[idx]) | (t[idx] > tb_flat[act[idx]])
            done[idx[far]] = True
        sel = act[hitm]; ts = t[hitm]
        closer = ts < tb_flat[sel]
        sel = sel[closer]; ts = ts[closer]
        tb_flat[sel] = ts
        tbest[r0:r1, c0:c1] = tb_flat.reshape(r1 - r0, c1 - c0)
        bsub = bidx[r0:r1, c0:c1].reshape(-1); bsub[sel] = -10 - k
        bidx[r0:r1, c0:c1] = bsub.reshape(r1 - r0, c1 - c0)

    N = h * w
    D = D2.reshape(-1, 3); tbest = tbest.reshape(-1); bidx = bidx.reshape(-1); fidx = fidx.reshape(-1)
    col = np.zeros((N, 3), np.float32)
    gy_flat = np.repeat(ys, w)
    col[:] = (0.13 + 0.06 * gy_flat)[:, None] * np.array([1, 1.02, 1.08], np.float32)
    hitm = bidx != -1
    P = eye[None] + D[hitm] * tbest[hitm, None]
    face = fidx[hitm]; bi = bidx[hitm]
    nrm = np.zeros_like(P)
    isbox = bi >= 0
    axis = face // 2; sign = np.where(face % 2 == 1, 1.0, -1.0)
    nrm[np.arange(len(P))[isbox], axis[isbox]] = sign[isbox]
    base = np.zeros_like(P); metal = np.zeros(len(P), np.float32)
    for k, sd in enumerate(sdfs):
        m = bi == -10 - k
        if not m.any():
            continue
        Q = P[m]; e = 0.01
        g = np.stack([sd["f"](Q + np.array(v, np.float32) * e) - sd["f"](Q - np.array(v, np.float32) * e)
                      for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], 1)
        nrm[m] = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
        base[m] = sd["colfn"](Q) if "colfn" in sd else sd["rgb"]; metal[m] = sd.get("metal", 0.0)
    for i, bx in enumerate(boxes):
        m = bi == i
        if not m.any():
            continue
        Pi = P[m]; fi = face[m]
        c = np.repeat(bx["rgb"][None], m.sum(), 0)
        for fc, img in bx["tex"].items():
            mm = fi == fc
            if not mm.any():
                continue
            u_ = (Pi[mm, 0] - bx["lo"][0]) / (bx["hi"][0] - bx["lo"][0])
            v_ = (bx["hi"][1] - Pi[mm, 1]) / (bx["hi"][1] - bx["lo"][1])
            hh, ww = img.shape[:2]
            c[mm] = img[np.clip((v_ * hh).astype(int), 0, hh - 1), np.clip((u_ * ww).astype(int), 0, ww - 1)]
        if bx["kind"] == "board":
            c[fi < 4] = (0.70, 0.66, 0.48)
        if bx["kind"] in ("usb", "plug"):
            for fc in range(6):
                mm = fi == fc
                if mm.any():
                    c[mm] = usb_fn(fc, Pi[mm], bx["rgb"])
        if bx["kind"] == "ufl":
            mm = fi == 5
            c[mm] = ufl_fn(5, Pi[mm], bx["rgb"], (bx["lo"] + bx["hi"]) / 2)
        base[m] = c; metal[m] = bx["metal"]
    isgold = (np.abs(base - np.array(GOLD, np.float32) / 255).sum(1) < 0.05)
    metal = np.maximum(metal, isgold * 0.6)
    L = np.array(light, np.float32); L /= np.linalg.norm(L)
    sh = np.zeros(len(P), bool)
    if shadows:
        So = P + nrm * 2e-3
        for bx in boxes:
            ok, _, _ = box_hit(So, np.broadcast_to(L, So.shape), bx)
            sh |= ok
    ndl = np.clip((nrm * L).sum(1), 0, 1) * (~sh)
    Vv = -D[hitm]
    Hh = L + Vv; Hh /= np.linalg.norm(Hh, axis=1, keepdims=True)
    spec = np.clip((nrm * Hh).sum(1), 0, 1) ** 40 * (~sh)
    fill = 0.5 + 0.5 * nrm[:, 2]
    rim = np.clip(1 - np.abs((nrm * Vv).sum(1)), 0, 1) ** 3 * 0.12
    shade = base * (0.30 + 0.12 * fill[:, None] + 0.62 * ndl[:, None]) + (0.08 + 0.7 * metal)[:, None] * spec[:, None] + rim[:, None]
    col[hitm] = np.clip(shade, 0, 1)
    img = (col.reshape(h, w, 3) ** (1 / 1.1) * 255).astype(np.uint8)
    Image.fromarray(img).resize((W, H), Image.LANCZOS).save(out)
    print("wrote", out, flush=True)


# ---------- case (same numbers as cad/case.scad) ----------
CASE = dict(cx=0.0, cz=1.0, core=(31.0, 10.0), r_in=2.25, wall=1.0,
            face=12.4,              # flat face that rests against the phone (world +Y)
            slot=(0.0, (4.0, 5.0, 0.9), 0.7), zplug=-TH / 2, split=0.0)


def rbox(P, c, hsz, r):
    q = np.abs(P - np.array(c, np.float32)) - np.array(hsz, np.float32)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def case_sdf(part, lift=0.0):
    C = CASE
    cx, cz, (ax, ay), ri, wl = C["cx"], C["cz"], C["core"], C["r_in"], C["wall"]

    def f(P):
        P = P - np.array([0, 0, lift], np.float32)
        outer = np.maximum(rbox(P, (cx, 0, cz), (ax, ay, 0), ri + wl), P[:, 1] - C["face"])
        cav = np.maximum(rbox(P, (cx, 0, cz), (ax, ay, 0), ri), P[:, 1] - (C["face"] - wl))
        d = np.maximum(outer, -cav)
        # plug slot through the top wall (world +Y)
        sx, shw, sr = C["slot"]
        d = np.maximum(d, -rbox(P, (sx, 13.0, C["zplug"]), shw, sr))
        # light holes over the two LEDs
        for (lx, ly) in ((-9.4, -6.4), (-9.4, -8.0)):
            d = np.maximum(d, -np.maximum(np.hypot(P[:, 0] - lx, P[:, 1] - ly) - 0.6, -(P[:, 2] - 2.6)))
        if part == "top":
            for (px, py) in ((-31.0, 9.5), (31.0, 5.5), (31.0, -9.5), (-31.2, -10.0)):
                post = np.maximum(np.hypot(P[:, 0] - px, P[:, 1] - py) - 0.7, np.maximum(-P[:, 2] + 0.05, cav))
                d = np.minimum(d, np.maximum(post, outer))
            d = np.maximum(d, -(P[:, 2] - C["split"]))
        else:
            ledge = np.maximum(np.maximum(cav, -cav - 1.0), P[:, 2] + TH + 0.05)
            ledge = np.maximum(ledge, -rbox(P, (cx, 10.5, C["zplug"]), (5.0, 2.5, 3.0), 0))
            d = np.minimum(d, ledge)
            d = np.maximum(d, P[:, 2] - C["split"])
        return d
    lo = (cx - ax - ri - wl - 0.5, -ay - ri - wl - 0.5, cz - ri - wl - 0.5 + lift)
    hi = (cx + ax + ri + wl + 0.5, ay + ri + wl + 0.5, cz + ri + wl + 0.5 + lift)
    if part == "top":
        lo = (lo[0], lo[1], C["split"] + lift - 0.1)
    else:
        hi = (hi[0], hi[1], C["split"] + lift + 0.1)
    return f, (lo, hi)


def plug_sdfs():
    """USB-C plug shell: 8.34 x 2.56 mm stadium, open at the tip, with the tongue inside."""
    px, zc = PLUG
    y0, y1 = 11.0, 11.0 + 7.2           # board edge to tip (7.2 mm past the edge assumed; check the Molex drawing)
    def stadium(P, hw, r):              # 2D distance in x-z to a stadium of half-width hw (straight part) and radius r
        dx = np.maximum(np.abs(P[:, 0] - px) - hw, 0)
        return np.hypot(dx, P[:, 2] - zc) - r
    def shell(P):
        cap = np.maximum(y0 - P[:, 1], P[:, 1] - y1)
        outer = np.maximum(stadium(P, 4.17 - 1.28, 1.28), cap)
        inner = np.maximum(stadium(P, 4.17 - 1.28, 1.28 - 0.22), np.maximum(y1 - 6.0 - P[:, 1], P[:, 1] - y1 - 1))
        return np.maximum(outer, -inner)
    def shell_col(Q):
        c = np.repeat(np.array([[0.80, 0.81, 0.84]], np.float32), len(Q), 0)
        c[stadium(Q, 4.17 - 1.28, 1.28 - 0.22) < 0.02] = (0.22, 0.22, 0.24)   # inside of the shell
        return c
    def tongue(P):
        q = np.abs(P - np.array([px, y1 - 3.3, zc], np.float32)) - np.array([3.3, 2.7, 0.3], np.float32)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - 0.05
    def back(P):                        # end wall inside the shell
        q = np.abs(P - np.array([px, y1 - 6.2, zc], np.float32)) - np.array([3.9, 0.2, 1.1], np.float32)
        return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0)
    bb = ((px - 4.4, y0 - 0.1, zc - 1.5), (px + 4.4, y1 + 0.1, zc + 1.5))
    return [dict(f=shell, bbox=bb, rgb=np.array((0.80, 0.81, 0.84), np.float32), colfn=shell_col, metal=0.7),
            dict(f=tongue, bbox=bb, rgb=np.array((0.12, 0.12, 0.13), np.float32)),
            dict(f=back, bbox=bb, rgb=np.array((0.10, 0.10, 0.11), np.float32))]


def phone_sdf():
    cx, zc = PLUG[0], -TH / 2
    y0 = CASE["face"]          # phone's bottom edge rests on the case's flat face
    r = 7.95 / 2               # iPhone 17: 149.6 x 71.5 x 7.95 mm (apple.com specs)
    def f(P):
        return rbox(P, (cx, y0 + 74.8, zc), (35.75 - r, 74.8 - r, 0), r)
    return f, ((cx - 37, y0 - 0.5, zc - 5), (cx + 37, y0 + 150.5, zc + 5))


if __name__ == "__main__":
    b = pcbnew.LoadBoard(sys.argv[1])
    od = sys.argv[2]
    which = sys.argv[3].split(",") if len(sys.argv) > 3 else ["board", "case"]
    os.makedirs(od, exist_ok=True)
    bx = build(b)
    cx = (X0 + X1) / 2
    CASE_RGB = np.array((0.80, 0.81, 0.84), np.float32)
    PS = plug_sdfs()
    if "board" in which:
        render(bx, (cx - 34, -56, 40), (cx, 1, 0.5), 32, 1500, 900, (-0.4, -0.6, 1.0), os.path.join(od, "3d_iso.png"), sdfs=PS)
        render(bx, (cx + 30, 60, 36), (cx, 3, 0.5), 32, 1500, 900, (0.3, 0.6, 1.0), os.path.join(od, "3d_back.png"), sdfs=PS)
        render(bx, (cx, -6, 98), (cx, 1.5, 0), 34, 1500, 700, (-0.3, -0.4, 1.0), os.path.join(od, "3d_top.png"), sdfs=PS)
        render(bx, (PLUG[0] + 9, 40, 4), (PLUG[0], 14, -0.4), 30, 1200, 800, (0.4, 0.8, 0.6), os.path.join(od, "3d_plug.png"), sdfs=PS)
    if "case" in which:
        ft, bt = case_sdf("top"); fb, bb = case_sdf("bottom")
        render(bx, (cx - 46, 62, 36), (cx, 3, 0.5), 30, 1500, 900, (-0.3, 0.6, 1.0), os.path.join(od, "case_closed.png"),
               sdfs=PS + [dict(f=ft, bbox=bt, rgb=CASE_RGB), dict(f=fb, bbox=bb, rgb=CASE_RGB)], shadows=False)
        ft2, bt2 = case_sdf("top", lift=14.0); fb2, bb2 = case_sdf("bottom", lift=-12.0)
        render(bx, (cx - 46, -78, 40), (cx, 0, 0.5), 34, 1500, 1000, (-0.4, -0.6, 1.0), os.path.join(od, "case_exploded.png"),
               sdfs=PS + [dict(f=ft2, bbox=bt2, rgb=CASE_RGB), dict(f=fb2, bbox=bb2, rgb=CASE_RGB)])
        fp_, bp_ = phone_sdf()
        render(bx, (cx - 95, -70, 70), (cx, 40, 0), 34, 1500, 1000, (-0.4, -0.6, 1.0), os.path.join(od, "case_on_phone.png"),
               sdfs=PS + [dict(f=ft, bbox=bt, rgb=CASE_RGB), dict(f=fb, bbox=bb, rgb=CASE_RGB),
                     dict(f=fp_, bbox=bp_, rgb=np.array((0.16, 0.17, 0.19), np.float32), metal=0.4)], shadows=False)
