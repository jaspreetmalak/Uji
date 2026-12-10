"""Write the BOM CSV (JLC assembly style plus price/stock columns) from design.py.
PRICES holds what was checked on LCSC/JLC: lcsc -> (unit_usd, stock, basic_or_ext, note)."""
import csv, sys, collections
import design, tables

PRICES = {
    "C15850": (0.0152, 1977120, "", "LCSC 'from' price"),
    "C116592": (0.064, 119790, "Extended", "live, 10+"),
    "C1525": (0.0049, 15600, "Basic", "live, 100+"),
    "C17701199": (0.0198, 2740, "", "replaces C394952 (wrong part); check pads"),
    "C86295": (0.0129, 561420, "", "replaces C59461 (6.3 V)"),
    "C122548": (0.0006, 599200, "", "replaces C25985 (wrong value)"),
    "C25744": (0.0005, 6943800, "", ""),
    "C41347762": (0.0201, 1300, "", "replaces C394950 (wrong part); check pads"),
    "C25796": (0.0006, 327300, "", ""),
    "C64886": (0.0096, 465050, "", "replaces C64885 (SOD-123)"),
    "C11702": (0.0006, 11626900, "", ""),
    "C2682778": (0.0538, 13495, "", "16 MHz: no 8 MHz 12 pF 2016 crystal on LCSC; set HSE = 16 MHz in firmware"),
    "C1547": (0.0008, 651100, "", ""),
    "C23733": (0.0054, 2283800, "", ""),
    "C52923": (0.0023, 1414700, "", "25 V rated"),
    "C160404": (0.1255, 22560, "", "replaces C160390 (vertical, out of stock)"),
    "C2836813": (2.4167, 15572, "Extended", "live, 1+"),
    "C25077": (0.0005, 608000, "", ""),
    "C130724": (0.0221, 226500, "", "replaces dead C2827614"),
    "C130723": (0.0215, 275060, "", "replaces dead C2827612"),
    "C130719": (0.0198, 79780, "", "replaces C2827616 (was an ESD diode)"),
    "C3013940": (3.3261, 5078, "Extended", "live, 1+"),
    "C2933016": (0.0729, 1305, "", "replaces C2901664 (wrong frequency)"),
    "C1548": (0.0009, 591800, "", ""),
    "C19702": (0.0065, 2875380, "", "replaces C15525 (0402 6.3 V)"),
    "C1552": (0.001, None, "Extended", "replaces C76937/C1556; price and stock not checked"),
    "C97997": (0.0206, 10720, "", "replaces dead C27161"),
    "C88374": (0.0572, 433025, "", ""),
    "C53099": (0.0355, 14160, "", "replaces C82942 (was 3.3 V part)"),
    "C236672": (0.0319, 28730, "", "replaces C82943 (wrong part)"),
    "C2965611": (0.7014, 3349, "Extended", "live, 10+"),
    "C5218861": (4.2901, 1361, "Extended", "live, 10+"),
    "C307331": (0.0037, 680200, "", ""),
    "C307339": (0.0089, 69650, "", "replaces C307518 (wrong part)"),
    "C25092": (0.0005, 1678900, "", ""),
    "C25905": (0.0004, 1511100, "", ""),
    "C25725": (0.0034, 56900, "", "replaces C29718 (0603 array)"),
    "C26075": (0.0051, 9550, "", "replaces dead C29713"),
    "C137936": (0.0025, 323400, "", "replaces C25109 (wrong value)"),
    "C5178937": (3.6028, 987, "Extended", "live, 1+"),
    "C11092": (0.0499, 15265, "", "AFC07-S24ECC-00 (top contact); check against camera ribbon"),
}

SKIP_LIBS = ("MountingHole",)


def rows():
    parts = design.finalize(tables.FC, tables.CAM)
    g = collections.OrderedDict()
    for p in parts:
        if p["fp"][0] in SKIP_LIBS or p["fp"][1].startswith(("PAD_", "TestPoint")) or p.get("dnp"):
            continue
        k = (p["value"], p["fp"][1], p["lcsc"], p["mpn"])
        g.setdefault(k, []).append(p["ref"])
    out = []
    for (val, fp, lcsc, mpn), refs in g.items():
        unit, stock, kind, note = PRICES.get(lcsc, (None, None, "", "not checked"))
        out.append(dict(Comment=val, Designator=",".join(refs), Footprint=fp, LCSC=lcsc, MPN=mpn,
                        Qty_per_board=len(refs), Unit_USD=unit, Per_board_USD=None if unit is None else round(unit * len(refs), 3),
                        Stock=stock, Basic_or_Extended=kind, Note=note))
    return out


def main(path):
    r = rows()
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(r[0].keys()))
        w.writeheader(); w.writerows(r)
    tot = sum(x["Per_board_USD"] or 0 for x in r)
    ext = sum(1 for x in r if x["Basic_or_Extended"].lower().startswith("ext"))
    print(f"{len(r)} lines, parts per board ${tot:.2f}, extended lines {ext}, unchecked {sum(1 for x in r if x['Unit_USD'] is None)}")
    return r, tot


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "bom.csv")
