"""Generate a hierarchical KiCad 7 schematic from design.py.

Every part gets a generated box symbol (pins named after the chip's pin functions), and
every connected pin carries a global label with its net name, so the schematic's netlist
is exactly the board's netlist. One sub-sheet per functional group."""
import sys, uuid, os, math
import design

G = 2.54
PROJECT = design.PROJECT
GROUP_TITLES = [("power", "Power (USB-C, ESD, LDO, drone 5 V in)"), ("mcu", "ESP32-C6 (BLE / Zigbee / Wi-Fi)"),
                ("radio", "LoRa / FSK radio (E22-900M22S, SX1262)")]


def U():
    return str(uuid.uuid4())


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def eff(size=1.27, hide=False, justify=None):
    j = f" (justify {justify})" if justify else ""
    h = " hide" if hide else ""
    return f"(effects (font (size {size} {size})){j}{h})"


def pin_sort_key(n):
    try:
        return (0, int(n))
    except ValueError:
        return (1, n)


def symbol_def(part):
    """Return (lib_name, sexpr, pin_positions{num:(x,y,side)}, (w,h))."""
    pins = sorted(part["pins"].keys(), key=pin_sort_key)
    names = part.get("names") or {}
    n = len(pins)
    if n <= 2:
        left, right = pins[:1], pins[1:]
    else:
        half = math.ceil(n / 2)
        left, right = pins[:half], pins[half:]
    lab = [names.get(p, p) for p in pins]
    maxlen = max([len(x) for x in lab] + [2])
    w = max(4, math.ceil((maxlen * 2 * 0.9 + 2) / 2)) * G if n > 2 else 2 * G
    rows = max(len(left), len(right), 1)
    h = (rows + 1) * G
    name = f"link:{part['ref']}"
    out = [f"(symbol {q(name)} (in_bom yes) (on_board yes)"]
    out.append(f'(property "Reference" {q(part["ref"][0])} (at 0 {h/2 + 1.27:.2f} 0) {eff()})')
    out.append(f'(property "Value" {q(part["value"])} (at 0 {-h/2 - 1.27:.2f} 0) {eff()})')
    out.append(f'(property "Footprint" "" (at 0 0 0) {eff(hide=True)})')
    out.append(f'(property "Datasheet" "" (at 0 0 0) {eff(hide=True)})')
    out.append(f'(symbol {q(part["ref"] + "_0_1")} (rectangle (start {-w/2:.2f} {h/2:.2f}) (end {w/2:.2f} {-h/2:.2f}) '
               f'(stroke (width 0.254) (type default)) (fill (type background))))')
    out.append(f'(symbol {q(part["ref"] + "_1_1")}')
    pos = {}
    for side, lst in (("L", left), ("R", right)):
        for k, p in enumerate(lst):
            y = h / 2 - (k + 1) * G
            if side == "L":
                x, ang = -w / 2 - G, 0
            else:
                x, ang = w / 2 + G, 180
            pos[p] = (x, y, side)
            nm = names.get(p, "~") if n > 2 else "~"
            out.append(f"(pin passive line (at {x:.2f} {y:.2f} {ang}) (length {G}) "
                       f"(name {q(nm)} {eff()}) (number {q(p)} {eff()}))")
    out.append(")")
    out.append(")")
    return name, "\n".join(out), pos, (w + 2 * G, h)


def sheet_file(parts, root_uuid, sheet_uuid, title, page):
    lib, body = [], []
    # pack parts into columns
    x, y, colw = 25.4, 30.48, 0
    maxy = 0
    PAGE_H = 270
    placed = []
    for p in parts:
        name, sdef, pos, (w, h) = symbol_def(p)
        lab_w = max([len(p["pins"][k] or "") for k in p["pins"]] + [4]) * 1.0 + 4
        tw = w + 2 * lab_w
        th = h + 7.62
        if y + th > PAGE_H:
            x += colw + 10.16
            y, colw = 30.48, 0
        cx = round((x + tw / 2) / G) * G
        cy = round((y + h / 2 + 3.81) / G) * G
        placed.append((p, name, sdef, pos, cx, cy))
        y += th
        colw = max(colw, tw)
        maxy = max(maxy, y)
    width = x + colw + 25.4
    paper_w = max(420, math.ceil(width / 10) * 10)
    for p, name, sdef, pos, cx, cy in placed:
        lib.append(sdef)
        fp = f"{p['fp'][0]}:{p['fp'][1]}"
        pr = [f'(property "Reference" {q(p["ref"])} (at {cx:.2f} {cy - 1.27 - (max(abs(v[1]) for v in pos.values()) + G if pos else G):.2f} 0) {eff()})',
              f'(property "Value" {q(p["value"])} (at {cx:.2f} {cy + (max(abs(v[1]) for v in pos.values()) + G if pos else G) + 1.27:.2f} 0) {eff()})',
              f'(property "Footprint" {q(fp)} (at {cx:.2f} {cy:.2f} 0) {eff(hide=True)})',
              f'(property "Datasheet" "" (at {cx:.2f} {cy:.2f} 0) {eff(hide=True)})']
        if p.get("lcsc"):
            pr.append(f'(property "LCSC" {q(p["lcsc"])} (at {cx:.2f} {cy:.2f} 0) {eff(hide=True)})')
        if p.get("mpn"):
            pr.append(f'(property "MPN" {q(p["mpn"])} (at {cx:.2f} {cy:.2f} 0) {eff(hide=True)})')
        pins = "\n".join(f"(pin {q(k)} (uuid {U()}))" for k in p["pins"])
        dnp = "yes" if p.get("dnp") else "no"
        body.append(f"(symbol (lib_id {q(name)}) (at {cx:.2f} {cy:.2f} 0) (unit 1) (in_bom yes) (on_board yes) (dnp {dnp}) "
                    f"(uuid {U()})\n" + "\n".join(pr) + "\n" + pins +
                    f'\n(instances (project {q(PROJECT)} (path {q("/" + root_uuid + "/" + sheet_uuid)} '
                    f'(reference {q(p["ref"])}) (unit 1)))))')
        for k, (px, py, side) in pos.items():
            ax, ay = cx + px, cy - py
            net = p["pins"].get(k)
            if net:
                ang = 180 if side == "L" else 0
                just = "right" if side == "L" else "left"
                body.append(f"(global_label {q(net)} (shape passive) (at {ax:.2f} {ay:.2f} {ang}) (fields_autoplaced) "
                            f"{eff(justify=just)} (uuid {U()}) "
                            f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ax:.2f} {ay:.2f} 0) {eff(hide=True)}))')
            else:
                body.append(f"(no_connect (at {ax:.2f} {ay:.2f}) (uuid {U()}))")
    hdr = (f'(kicad_sch (version 20230121) (generator eeschema)\n(uuid {sheet_uuid})\n'
           f'(paper "User" {paper_w} 297)\n'
           f'(title_block (title {q(title)}) (company "lora-adapter") (comment 1 "Generated from design.py"))\n'
           f"(lib_symbols\n" + "\n".join(lib) + ")\n")
    return hdr + "\n".join(body) + "\n)\n"


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    parts = design.finalize()
    root = U()
    sheets = []
    for i, (g, title) in enumerate(GROUP_TITLES):
        ps = sorted([p for p in parts if p["group"] == g], key=lambda p: (-len(p["pins"]), p["ref"]))
        if not ps:
            continue
        su = U()
        fn = f"{g}.kicad_sch"
        open(os.path.join(outdir, fn), "w").write(sheet_file(ps, root, su, title, i + 2))
        sheets.append((su, title, fn, i + 2))
    body = []
    for k, (su, title, fn, page) in enumerate(sheets):
        x, y = 25.4 + (k % 4) * 60.96, 40.64 + (k // 4) * 40.64
        body.append(f"(sheet (at {x:.2f} {y:.2f}) (size 45.72 20.32) (fields_autoplaced) "
                    f"(stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid {su})\n"
                    f'(property "Sheetname" {q(title)} (at {x:.2f} {y - 0.71:.2f} 0) {eff(justify="left bottom")})\n'
                    f'(property "Sheetfile" {q(fn)} (at {x:.2f} {y + 20.91:.2f} 0) {eff(justify="left top")})\n'
                    f'(instances (project {q(PROJECT)} (path {q("/" + root)} (page {q(str(page))})))))')
    txt = ["30 x 30 mm 6-layer flight controller + 4x AM32 ESC + ESP32-S3 camera video.",
           "Nets connect through global labels on every sub-sheet."]
    for k, t in enumerate(txt):
        body.append(f"(text {q(t)} (at 25.4 {20.32 + k * 5.08:.2f} 0) {eff(size=2.0, justify='left bottom')} (uuid {U()}))")
    rootf = (f'(kicad_sch (version 20230121) (generator eeschema)\n(uuid {root})\n(paper "A4")\n'
             f'(title_block (title "lora-adapter (Link)") (comment 1 "Generated from design.py"))\n(lib_symbols)\n'
             + "\n".join(body) + '\n(sheet_instances (path "/" (page "1")))\n)\n')
    open(os.path.join(outdir, f"{PROJECT}.kicad_sch"), "w").write(rootf)
    if not os.path.exists(os.path.join(outdir, f"{PROJECT}.kicad_pro")):
        open(os.path.join(outdir, f"{PROJECT}.kicad_pro"), "w").write('{"meta": {"filename": "%s.kicad_pro", "version": 1}}\n' % PROJECT)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sch")
