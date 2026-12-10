"""JLCPCB assembly files: BOM (Comment, Designator, Footprint, LCSC Part #) and CPL
(Designator, Mid X, Mid Y, Layer, Rotation) from the finished board. Test pads are not placed.
Rotations are KiCad's; check the part preview on JLC's site before ordering (some reels need an offset)."""
import csv, sys, os, collections
import pcbnew, design

out = sys.argv[1]
HAND = {"U2", "J1"}   # E22 not stocked at LCSC; straddle-mount plug soldered by hand
b = pcbnew.LoadBoard(os.path.join(os.path.dirname(__file__), "..", "kicad", "lora_adapter.kicad_pcb"))
parts = {p["ref"]: p for p in design.finalize()}
g = collections.OrderedDict()
with open(os.path.join(out, "jlc_cpl.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for fp in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
        p = parts[fp.GetReference()]
        if not p["lcsc"] or fp.GetReference() in HAND:
            continue
        pos = fp.GetPosition()
        w.writerow([fp.GetReference(), f"{pos.x/1e6:.3f}mm", f"{-pos.y/1e6:.3f}mm",
                    "Top" if fp.GetLayer() == pcbnew.F_Cu else "Bottom", f"{fp.GetOrientationDegrees() % 360:.0f}"])
        g.setdefault((p["value"], p["fp"][1], p["lcsc"]), []).append(p["ref"])
with open(os.path.join(out, "jlc_bom.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for (v, fpn, l), refs in g.items():
        w.writerow([v, ",".join(refs), fpn, l])
print("jlc_bom.csv, jlc_cpl.csv written")
