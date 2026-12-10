"""Footprint loading: KiCad library footprints plus the few drawn here."""
import pcbnew

KL = "/usr/share/kicad/footprints"
MM = pcbnew.FromMM


def _pad(fp, num, x, y, w, h, shape=pcbnew.PAD_SHAPE_RECT, layerset="F", rr=0.0, paste=True):
    p = pcbnew.PAD(fp)
    p.SetNumber(str(num))
    p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    p.SetShape(shape)
    if shape == pcbnew.PAD_SHAPE_ROUNDRECT:
        p.SetRoundRectRadiusRatio(rr)
    p.SetSize(pcbnew.VECTOR2I(MM(w), MM(h)))
    p.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    p.SetPos0(pcbnew.VECTOR2I(MM(x), MM(y)))
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.F_Mask)
    if paste:
        ls.AddLayer(pcbnew.F_Paste)
    p.SetLayerSet(ls)
    fp.Add(p)
    return p


def _courtyard(fp, x0, y0, x1, y1):
    s = pcbnew.FP_SHAPE(fp)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart0(pcbnew.VECTOR2I(MM(x0), MM(y0)))
    s.SetEnd0(pcbnew.VECTOR2I(MM(x1), MM(y1)))
    s.SetLayer(pcbnew.F_CrtYd)
    s.SetWidth(MM(0.05))
    fp.Add(s); s.SetDrawCoord()
    s2 = pcbnew.FP_SHAPE(fp)
    s2.SetShape(pcbnew.SHAPE_T_RECT)
    s2.SetStart0(pcbnew.VECTOR2I(MM(x0 + 0.2), MM(y0 + 0.2)))
    s2.SetEnd0(pcbnew.VECTOR2I(MM(x1 - 0.2), MM(y1 - 0.2)))
    s2.SetLayer(pcbnew.F_Fab)
    s2.SetWidth(MM(0.1))
    fp.Add(s2); s2.SetDrawCoord()


def vqfn40_5x7(board):
    """TI RGF0040 VQFN-40, 5 x 7 mm body, 0.5 mm pitch.
    Pins 1-12 down the left long side, 13-20 along the bottom, 21-32 up the
    right side, 33-40 along the top (counter-clockwise from pin 1 top-left).
    Land pattern per IPC nominal for 0.4 mm lead length; exposed pad 3.5 x 5.5 mm
    (check against TI RGF0040 drawing before fab)."""
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("drone_mini", "TI_RGF0040_VQFN-40_5x7mm_P0.5mm"))
    bw, bh, pitch = 5.0, 7.0, 0.5
    pl, pw = 0.8, 0.25          # pad length (outward), pad width
    xo = bw / 2 - 0.4 + pl / 2  # pad centre x, 0.4 mm toe inside body edge
    yo = bh / 2 - 0.4 + pl / 2
    n = 1
    for k in range(12):          # left, top -> bottom
        y = -(11 * pitch) / 2 + k * pitch
        _pad(fp, n, -xo, y, pl, pw, pcbnew.PAD_SHAPE_ROUNDRECT, rr=0.25); n += 1
    for k in range(8):           # bottom, left -> right
        x = -(7 * pitch) / 2 + k * pitch
        _pad(fp, n, x, yo, pw, pl, pcbnew.PAD_SHAPE_ROUNDRECT, rr=0.25); n += 1
    for k in range(12):          # right, bottom -> top
        y = (11 * pitch) / 2 - k * pitch
        _pad(fp, n, xo, y, pl, pw, pcbnew.PAD_SHAPE_ROUNDRECT, rr=0.25); n += 1
    for k in range(8):           # top, right -> left
        x = (7 * pitch) / 2 - k * pitch
        _pad(fp, n, x, -yo, pw, pl, pcbnew.PAD_SHAPE_ROUNDRECT, rr=0.25); n += 1
    ep = _pad(fp, 41, 0, 0, 3.5, 5.5, paste=False)
    # paste windows on the EP (about 50 %)
    for yy in (-1.8, -0.6, 0.6, 1.8):
        for xx in (-0.85, 0.85):
            p = pcbnew.PAD(fp); p.SetNumber("41"); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
            p.SetShape(pcbnew.PAD_SHAPE_RECT); p.SetSize(pcbnew.VECTOR2I(MM(1.3), MM(0.9)))
            p.SetPosition(pcbnew.VECTOR2I(MM(xx), MM(yy))); p.SetPos0(pcbnew.VECTOR2I(MM(xx), MM(yy)))
            ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Paste); p.SetLayerSet(ls); fp.Add(p)
    _courtyard(fp, -bw / 2 - 0.25, -bh / 2 - 0.25, bw / 2 + 0.25, bh / 2 + 0.25)
    # pin 1 marker on silk
    c = pcbnew.FP_SHAPE(fp); c.SetShape(pcbnew.SHAPE_T_CIRCLE)
    c.SetStart0(pcbnew.VECTOR2I(MM(-bw / 2 - 0.45), MM(-bh / 2 + 0.3)))
    c.SetEnd0(pcbnew.VECTOR2I(MM(-bw / 2 - 0.45 + 0.1), MM(-bh / 2 + 0.3)))
    c.SetLayer(pcbnew.F_SilkS); c.SetWidth(MM(0.1)); fp.Add(c); c.SetDrawCoord()
    return fp


def simple_pad(board, name, w, h, rr=0.2):
    fp = pcbnew.FOOTPRINT(board)
    fp.SetFPID(pcbnew.LIB_ID("drone_mini", name))
    _pad(fp, 1, 0, 0, w, h, pcbnew.PAD_SHAPE_ROUNDRECT, rr=rr, paste=False)
    _courtyard(fp, -w / 2 - 0.1, -h / 2 - 0.1, w / 2 + 0.1, h / 2 + 0.1)
    return fp


CUSTOM = {
    "VQFN40_5x7": vqfn40_5x7,
    "PAD_BAT": lambda b: simple_pad(b, "PAD_BAT_3.5x2.5", 3.5, 2.5),
    "PAD_MOTOR": lambda b: simple_pad(b, "PAD_MOTOR_1.3x2.0", 1.3, 2.0),
    "PAD_SIG": lambda b: simple_pad(b, "PAD_SIG_1.0x1.3", 1.0, 1.3),
    "PAD_TP06": lambda b: simple_pad(b, "PAD_TP_0.7", 0.7, 0.7, rr=0.5),
}


def load(board, lib, name):
    if lib == "custom":
        return CUSTOM[name](board)
    fp = pcbnew.FootprintLoad(f"{KL}/{lib}.pretty", name)
    if fp is None:
        raise RuntimeError(f"footprint not found {lib}:{name}")
    if lib != "MountingHole":
        tighten(fp)
    return fp


def tighten(fp, margin=0.1):
    """High-density courtyard: bbox of pads and the fab body outline plus 0.1 mm
    (IPC-7351 density level C excess), replacing the library's nominal courtyard."""
    xs = []
    for p in fp.Pads():
        r = p.GetBoundingBox(); xs.append((r.GetX(), r.GetY(), r.GetRight(), r.GetBottom()))
    old = []
    for g in fp.GraphicalItems():
        L = g.GetLayer()
        if L == pcbnew.F_Fab and g.GetClass() == "MGRAPHIC":
            r = g.GetBoundingBox(); xs.append((r.GetX(), r.GetY(), r.GetRight(), r.GetBottom()))
        if L == pcbnew.F_CrtYd:
            old.append(g)
    if not xs or not old:
        return
    m = MM(margin)
    x0 = min(a[0] for a in xs) - m; y0 = min(a[1] for a in xs) - m
    x1 = max(a[2] for a in xs) + m; y1 = max(a[3] for a in xs) + m
    for g in old:
        g.SetLayer(pcbnew.Cmts_User)   # keep the library outline for reference only
    s = pcbnew.FP_SHAPE(fp); s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart0(pcbnew.VECTOR2I(x0, y0)); s.SetEnd0(pcbnew.VECTOR2I(x1, y1))
    s.SetLayer(pcbnew.F_CrtYd); s.SetWidth(MM(0.05)); fp.Add(s); s.SetDrawCoord()
