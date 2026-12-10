# Link: USB-C LoRa / Zigbee / BLE radio stick, drone receiver and iPhone app

One small board does two jobs:
* **Dongle**: a male USB-C plug on the long edge pushes straight into the iPhone, so the stick hangs
  flat off the phone's bottom edge (also works in a power bank or laptop). The iPhone app talks to it over
  **Bluetooth LE** and it sends the sticks to the drone over **915 MHz LoRa** (frequency hopping).
* **Drone receiver**: the same board on the drone, powered from 5 V, outputs **CRSF** to the flight
  controller (Betaflight/INAV) like an ExpressLRS receiver.

Why Bluetooth and not USB data to the iPhone: iOS gives apps no access to custom USB devices
(serial/CDC, vendor or raw HID) on iPhone; that needs Apple's MFi programme (companies only). Bluetooth
LE (Core Bluetooth) and Wi-Fi need no MFi, so USB-C is used for power and for flashing only.

## Hardware (`kicad/`)
| | |
|---|---|
| Board | 64 x 22 mm, 4 layers (signal / GND / 3V3 / signal), **0.8 mm** (JLC04081H-3313) so the board edge fits a USB-C plug |
| MCU + 2.4 GHz | ESP32-C6-MINI-1-N4: BLE 5, 802.15.4 (Zigbee/Thread), Wi-Fi 6, USB Serial/JTAG |
| Sub-GHz | Ebyte E22-900M22S (Semtech SX1262, TCXO): LoRa and (G)FSK, 850-930 MHz, 22 dBm, feeding an on-board chip antenna |
| 915 MHz antenna | Johanson 0915AT43A0026 chip antenna (7 x 2 mm, 902-928 MHz, 1.0 dBi peak) in the bottom-right corner; the right 8 mm of the board has no copper on any layer except the feed. Pi match at the ground edge: C8 / R7 / C9, fitted as 0 ohm with both shunts empty until it is tuned |
| Power | Male USB-C plug, Molex 105444-0001 straddle mount on the long top edge (5.1k Rd on CC, USB 2.0 D+/D-, USBLC6 ESD) or 5 V on pad P1, Schottky OR-ing, AP2112K 3.3 V LDO |
| Drone pads | P1 5 V in, P2 GND, P3 TX (to FC RX), P4 RX (from FC TX) |
| Status | green LED = link, red LED = failsafe; TP1+TP2 shorted at plug-in = ROM download mode |

Files: `lora_adapter.kicad_pcb` (placed, routed, zones filled; DRC 0 errors, 0 unconnected),
`lora_adapter.kicad_sch` + 3 sheets and `lora_adapter_schematic.pdf` (netlist matches the board),
`drc.rpt`. Fab files in `fab/`: gerbers + drill (`lora_adapter_gerbers.zip`), `jlc_bom.csv`,
`jlc_cpl.csv`, `bom.csv` with prices. `docs/pcb_render.png` is a quick copper picture; `docs/3d_*.png`
are 3D renders of the board (`3d_plug.png` is a close-up of the USB-C plug).

## Case (`case/lora_adapter_case.scad`)
Rounded two-part shell, about 68.5 x 26.5 x 6.5 mm (the phone is 71.5 mm wide), split at the board's top face. The face against the
phone is flat; the plug, centred, comes out of a 9.4 x 3.2 mm opening. Light holes over the two LEDs, a 1 mm ledge in the bottom half for the board and four posts in the
top half that clamp it. Renders: `docs/case_closed.png`, `docs/case_exploded.png`, `docs/case_on_phone.png`
(iPhone 17 at 149.6 x 71.5 x 7.95 mm, Apple's spec page). The case is 6.5 mm thick, thinner than the phone,
but it sits about 0.7 mm proud of the screen side because the plug is at mid-board and the E22 is 3 mm tall.
The .scad file was written without OpenSCAD to hand: open it, press F6 and check it before printing.
Print in PETG or resin; 1.0 mm walls.

Everything is generated from `scripts/design.py` (netlist + placement): `sh scripts/make.sh`.

### BOM cost (LCSC prices read 2026-12-01)
About **$9.62 of parts per board plus the chip antenna**: ESP32-C6-MINI-1-N4 $2.74, E22-900M22S $5.25,
Molex USB-C plug ~$1.40 (LCSC qty-1 price as summarised; verify), the rest ~$0.25. The Johanson antenna is not
listed at LCSC (Digi-Key lists it as 0915AT43A0026001E); its price isn't confirmed yet.
The E22 is **not stocked at LCSC** right now (its LCSC page says part not found), so `jlc_bom.csv` /
`jlc_cpl.csv` leave U2 out. The straddle-mount USB-C plug (J1) is left out too, because pick-and-place
can't fit a part that grips both sides of the board edge. JLC assembles everything else; the E22
(castellated pads), the plug and the chip antenna are soldered by hand. RobotShop listed it at $5.25 with 80 in stock; Tindie at $7.88.
JLC adds a setup fee per extended part type (ESP32 module, USB-C, LDO, ESD, green LED).

### Check before ordering
* USB-C plug: how far the Molex 105444 shell sticks out past the board edge (renders assume 7.2 mm,
  which leaves about 5.8 mm showing past the case). Check the Molex drawing against how deep the
  plug has to go into the phone, and the plug footprint against the drawing.
* 0.8 mm stackup: the 50 ohm antenna feed is 0.18 mm wide (about 0.1 mm to GND), top layer only, about
  22 mm long along the bottom edge; confirm the width with JLC's impedance calculator.
* Chip antenna: I couldn't open Johanson's mounting drawing, so the pad sizes (1.0 x 2.3 mm, 6.0 mm apart)
  and the 8 x 22 mm clearance are my estimate. Check both against the drawing.
* Antenna tuning: a chip antenna on a board this small, next to a phone, will be detuned. Plan to tune
  C8 / R7 / C9 with a VNA (a NanoVNA is enough) with the board in its case on the phone. Johanson's own
  evaluation board used 4.7 nH, 10 nH and 0.5 pF as a starting point. Expect less range than with an
  external whip; the board end with the antenna should face away from your hand.
* E22 footprint came from an EasyEDA-derived library: check it against the E22 manual drawing
  (pins checked against the manual's pin table; pad sizes not measured).
* E22 TCXO voltage (firmware assumes 1.8 V on DIO3) and that TXEN is driven by DIO2 (it is tied to
  DIO2 on this board; RXEN comes from IO18).
* ESP32-C6 antenna sits on the plug edge, next to the phone, with a copper keepout on all layers. The
  Bluetooth link to the phone is only centimetres, so that is fine; on the drone keep metal away from it
  and from the 915 MHz antenna end.
* JLC CPL rotations: check each part in JLC's placement preview.

## Firmware (`firmware/`, PlatformIO + Arduino-ESP32 3.x, RadioLib, NimBLE)
```
pio run -e dongle -t upload      # the stick for the phone
pio run -e receiver -t upload    # the drone receiver
```
Flash over the USB-C port (ESP32-C6 USB Serial/JTAG). The link details are in `docs/protocol.md`:
915 MHz LoRa SF6/BW500, 40 hop channels, 100 Hz slots, 1 in 8 slots carries telemetry back,
bind phrase -> hop sequence. Failsafe: phone silent for 300 ms -> dongle flags failsafe -> receiver
stops CRSF -> the flight controller's own RX-loss failsafe. Not compiled for the chip yet; the
packing and CRC code is host-tested (`firmware/test_host`).

US (FCC 15.247) band plan only. The link is not encrypted (a bind phrase only keeps two links apart).
Zigbee/Thread (802.15.4) and plain FSK are supported by the hardware but not yet in this firmware.

## iPhone app (`ios/`)
SwiftUI, iOS 17+. Two virtual sticks (mode 2), arm button (only with throttle at the bottom and the
drone linked), flight mode, beeper, link quality / RSSI / battery, game controller support
(Xbox / PlayStation / MFi pads: left stick yaw, right stick roll/pitch, right trigger throttle, Menu
arm, B disarm, Y mode). `xcodegen` in `ios/` makes the Xcode project; run it on your own iPhone with a
free Apple ID, no App Store needed.

## On the drone
Wire P1/P2 to a 5 V pad, P3 to a free FC UART RX and P4 to its TX. In Betaflight: Ports -> that UART
-> Serial RX; Receiver -> Serial, CRSF. Set the failsafe (stage 2: drop or land) before flying.
For drone-mini use its receiver UART pads; Kyoto has no receiver yet, the same wiring applies.
