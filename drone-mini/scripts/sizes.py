import pcbnew, design, fplib
fc = {i+1: n for i, n in enumerate("VBAT PC13 PC14 PC15 PH0 PH1 NRST VSSA VDDA PA0 PA1 PA2 PA3 PA4 PA5 PA6 PA7 PB0 PB1 PB2 PB10 PB11 VSS VDD PB12 PB13 PB14 PB15 PA8 PA9 PA10 PA11 PA12 PA13 VSS VDD PA14 PA15 PB3 PB4 PB5 PB6 PB7 BOOT0 PB8 PB9 VSS VDD".split())}
fc[49] = "EP_VSS"
cam = {i: "" for i in range(1, 25)}; cam["MP"] = "GND"
parts = design.finalize(fc, cam)
b = pcbnew.BOARD()
tot = 0
seen = {}
for p in parts:
    key = p['fp']
    if key in seen: w,h = seen[key]
    else:
        fp = fplib.load(b, *key)
        b.Add(fp)
        bb = fp.GetBoundingBox(False, False)
        w,h = bb.GetWidth()/1e6, bb.GetHeight()/1e6
        seen[key]=(w,h)
    tot += w*h
print(len(parts), "parts, courtyard area %.0f mm2" % tot)
for k,(w,h) in sorted(seen.items(), key=lambda kv:-kv[1][0]*kv[1][1]): print(k[1][:50], round(w,2), round(h,2))
