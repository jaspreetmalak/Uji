# drone-mini: 38 x 38 mm all-in-one drone board

Flight controller, four ESCs and a Wi-Fi camera link on one 6-layer board. M2 mounting holes on a 29.0 mm square.

**Status: routed, design-rule check clean, not ordered.** Every net is connected and KiCad's DRC reports 0 errors.
Nothing has been ordered or uploaded anywhere. Work through "Check before fab" first.

## Board

- 38.0 x 38.0 mm, 1.5 mm corner radius, 6 layers, parts on both sides (84 top, 100 bottom).
- Stackup: F.Cu signals + GND pour, In1 GND plane, In2 signals + GND pour, In3 signals + 3.3 V pour, In4 signals + VBAT pour,
  B.Cu signals + GND pour. Every layer carries some signal routing.
- Rules: 0.09-0.1 mm track, 0.1 mm space, vias 0.4/0.2 mm (338) and 0.35/0.2 mm (215).
  JLCPCB's 6-layer page lists 0.09 mm track/space and 0.15/0.25 mm minimum vias, so this is inside standard capability.
- One via sits in a pad (RN142 pad 3, ESC3 back-EMF). JLCPCB does via-in-pad (epoxy filled, plated over) free on
  6-20 layer boards; pick that option when ordering.
- Mounting holes: the 30.5 mm and 25.5 mm patterns both land on routed copper at this size, so the holes stay at
  29.0 mm. Use soft-mount grommets or a frame/adapter that fits 29 mm.

### DRC (KiCad 7, `outputs/drc_report.txt`)

- Errors: 0. Unconnected items: 0.
- Warnings only: 199 "track has unconnected end" (overlapping track pieces the router left; they are electrically
  part of their nets, and removing them breaks connections) and 184 "library not in configuration" (footprints are
  embedded in the board; there's no library table in this project).

## What's on the board

| Block | Part | Why |
|---|---|---|
| Flight controller | Artery AT32F435CGU7 (Cortex-M4F, 288 MHz, 1 MB flash, QFN48) | Fast, cheap, Betaflight/INAV targets exist; headroom for custom firmware |
| IMU | Bosch BMI270 | Supported by Betaflight/INAV, cheap and in stock |
| ESCs (x4) | AT32F421K8U7 running AM32 + TI DRV8316R (integrated 3-phase FET bridge) | No discrete MOSFETs |
| Video | ESP32-S3FH4R2 + OV2640 on a 24-pin FPC, U.FL antenna | MJPEG over Wi-Fi to a phone browser, no VTX or goggles |
| Power | 2x TPS563201 bucks (3.3 V, 5 V), ME6211 LDOs for the camera (2.8 V, 1.2 V) | Runs from 2S-3S LiPo |
| USB | JST-SH 4-pin | Use a JST-SH to USB-C lead |

## Files

- `kicad/drone_mini.kicad_pcb` routed board (zones filled), `kicad/drone_mini.kicad_pro` with the design rules,
  `kicad/drone_mini.kicad_sch` + sub-sheets. The netlist exported from the schematic matches the board pad for pad
  (693 connected pads checked). `kicad/old_30mm/` holds the earlier unfinished 30 mm attempt.
- `outputs/drone_mini_schematic.pdf`, `outputs/drone_mini_bom.csv` (JLC style, with price and stock),
  `outputs/drc_report.txt`, `outputs/drone_mini_gerbers.zip` (Gerbers + drill, generated locally only),
  `outputs/drone_mini_pos.csv` (placement file; check rotations against JLC's preview before ordering).
- `scripts/` generators and the router: `design.py` (parts and netlist), `gen_sch.py`, `bom.py`, `complete.py` /
  `greedy.py` (A* router with rip-up), `drcloop2.sh` + `ripdrc.py` + `joinfix.py` + `orphans.py` (DRC clean-up loop),
  `finalfix.py`, `tryvia.py`.

## Firmware notes

Pin changes made during routing are listed in `BOARD_PIN_MOVES` in `design.py`. The schematic and BOM include them.

- **Flight controller:** make a custom Betaflight/INAV target from the `fc` group in `design.py`. BMI270 on SPI,
  four DShot outputs (MOTOR1-4) to the ESC MCUs, receiver UART pads, UART1 link to the ESP32-S3, USB on PA11/PA12.
  **Crystal is 16 MHz** (Y1 pad 1 = FC_XO, pad 3 = FC_XI): set HSE to 16 MHz.
- **ESC1 and ESC3 (AM32):** phase A driven from TIM1 CH1 (PA8/PA7), phase C from CH3 (PA10/PB1). Comparator inputs
  PA0, PA4, PA5 with common on PA1, DShot in on PB4, battery sense on PA3.
- **ESC2 and ESC4 (AM32):** CH1 and CH3 are swapped to untangle the gate lines: **PA8/PA7 drive phase C and
  PA10/PB1 drive phase A**. Comparator, DShot and sense pins are the same as ESC1/3. So these two need their own
  AM32 pin map (or the same build with the A/C drive pairs swapped), otherwise the motors won't start properly.
- **DRV8316R:** SPI pins unconnected, default 6x PWM mode, which AM32 drives. Check against the datasheet.
- **Video (ESP32-S3):** `esp32-camera` MJPEG web server in soft-AP mode; the phone joins the drone's Wi-Fi and opens
  the stream. Expect roughly 320x240 to 640x480 at 15-30 fps, 100+ ms latency: fine for line of sight and recording,
  not for racing FPV. **The FC link's ESP TX (net FC_RX1) is on GPIO33 (pad 38)**, not GPIO43; map it through the
  GPIO matrix. Espressif's checklist says the FH4R2's quad PSRAM doesn't use GPIO33-37. ESP_EN and ESP_BOOT go to
  the FC for flashing over the UART.

## Cost

Part prices are LCSC/JLCPCB public prices checked on 30 Nov 2026. JLC assembly fees are from its public price page.
There's no exact JLC quote for this board.

Parts on the board: **$30.53 per board** (42 BOM lines, 7 Extended parts, parts on both sides).

| First order at JLCPCB | 2 boards (JLC minimum) | 5 boards |
|---|---|---|
| Parts | $61.06 | $152.65 |
| Extended part fee ($3 x 7) | $21.00 | $21.00 |
| Double-sided assembly setup + stencils | $67.54 | $67.54 |
| Solder joints ($0.0016 each, about 819 per board) | $2.62 | $6.55 |
| 6-layer PCB, 38 mm, via-in-pad free (estimate, no quote) | about $10-20 | about $10-20 |
| OV2640 camera module (about $7 each) | $14 | $35 |
| **Total** | **about $176-186 (about $90 per board)** | **about $293-303 (about $60 per board)** |

Each finished board, camera included, is well under $150. The first order is over $150 even at 2 boards because of
the one-time setup and stencil fees. Add a few percent for part attrition.

Not included: battery, motors, frame, props, 2.4 GHz U.FL antenna, JST-SH to USB-C lead, shipping and duties.

## Check before fab

1. AT32F435 QFN48 pin table: built from the AT32F403A order with Artery's migration notes; confirm against the F435
   datasheet. The UART alternate pins weren't confirmed, so no UART was remapped.
2. DRV8316R VQFN40 footprint (custom): exposed pad and paste windows against TI's land pattern.
3. Camera FPC contact side against the actual OV2640 ribbon (BOM part AFC07-S24ECC-00, footprint named S24FCA).
4. RF match values (C30, L3, C31) are Espressif reference values.
5. DRV8316R default mode with SPI floating.
6. BOM numbers marked "check" in the Note column; C1552 has no checked price or stock.
7. Placement file rotations in JLC's assembly preview, especially the QFNs and the bottom side.
8. The schematic is generated (box symbols with global net labels), so it reads like a netlist. KiCad warns about
   annotation when it opens; references are unique and the netlist matches the board.
