"""Write the BOM CSV (with price/stock columns) from design.py.
PRICES holds what was checked on LCSC/JLCPCB: lcsc -> (unit_usd, stock, basic_or_ext, note).
Passive prices were checked for drone-mini (same LCSC numbers); module/IC prices checked 2026-12-01."""
import csv, sys, collections
import design

PRICES = {
    # checked for drone-mini (same parts)
    "C25744": (0.0005, 6943800, "", "10k 0402"),
    "C1525": (0.0049, 15600, "Basic", "100nF 0402"),
    "C64886": (0.0096, 465050, "", "B5819WS SOD-323"),
    "C11702": (0.0006, 11626900, "", "1k 0402"),
    "C52923": (0.0023, 1414700, "", "1uF 0402 25 V"),
    "C19702": (0.0065, 2875380, "", "10uF 0603"),
    "C88374": (0.0572, 433025, "", "U.FL"),
    "C25905": (0.0004, 1511100, "", "5.1k 0402"),
}
PRICES.update(__import__("prices_live").PRICES)   # modules / ICs checked 2026-12-01


def rows():
    g = collections.OrderedDict()
    for p in design.finalize():
        if p.get("dnp") or not (p["lcsc"] or p["mpn"]):
            continue
        k = (p["value"], p["fp"][1], p["lcsc"], p["mpn"])
        g.setdefault(k, []).append(p["ref"])
    out = []
    for (val, fp, lcsc, mpn), refs in g.items():
        unit, stock, kind, note = PRICES.get(lcsc, (None, None, "", "not checked"))
        out.append(dict(Comment=val, Designator=",".join(refs), Footprint=fp, LCSC=lcsc, MPN=mpn,
                        Qty_per_board=len(refs), Unit_USD=unit,
                        Per_board_USD=None if unit is None else round(unit * len(refs), 4),
                        Stock=stock, Basic_or_Extended=kind, Note=note))
    return out


def main(path):
    r = rows()
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0].keys()))
        w.writeheader(); w.writerows(r)
    tot = sum(x["Per_board_USD"] or 0 for x in r)
    ext = sum(1 for x in r if str(x["Basic_or_Extended"]).lower().startswith("ext"))
    print(f"{len(r)} lines, parts per board ${tot:.2f}, extended lines {ext}, unchecked {sum(1 for x in r if x['Unit_USD'] is None)}")
    return r, tot


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "bom.csv")
