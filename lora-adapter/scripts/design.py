"""lora-adapter ("Link"): netlist, parts and placement. One source of truth for schematic, PCB and BOM.

USB-C radio stick that plugs straight into the phone (male USB-C plug on the long top edge): ESP32-C6-MINI-1 (Bluetooth LE to the phone, Zigbee/Thread 802.15.4, Wi-Fi 6)
+ Ebyte E22-900M22S (Semtech SX1262: LoRa and (G)FSK, 850-930 MHz).
The same board is the drone-side receiver: solder pads P1-P4 give 5 V in and a UART (CRSF) to the FC.

Board: 56 x 22 mm, 4 layers (F.Cu signals, In1 GND, In2 +3V3, B.Cu signals), 0.8 mm (JLC04081H-3313),
because the straddle-mount plug (Molex 105444) is made for a 0.8 mm board.
Coordinates: mm, KiCad orientation (y down). Board outline x -32..24, y -11..11.
"""
PROJECT = "lora_adapter"
BOARD = dict(x0=-32.0, x1=32.0, y0=-11.0, y1=11.0, r=1.0)   # x 24..32 = 915 MHz antenna end

R0402 = ("Resistor_SMD", "R_0402_1005Metric")
C0402 = ("Capacitor_SMD", "C_0402_1005Metric")
C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
LED0603 = ("LED_SMD", "LED_0603_1608Metric")
SOD323 = ("Diode_SMD", "D_SOD-323")
TP15 = ("TestPoint", "TestPoint_Pad_1.5x1.5mm")
TP10 = ("TestPoint", "TestPoint_Pad_D1.0mm")

parts = []


def add(ref, value, fp, pins, lcsc="", mpn="", names=None, group="", note="", dnp=False):
    parts.append(dict(ref=ref, value=value, fp=fp, pins={str(k): v for k, v in pins.items()},
                      lcsc=lcsc, mpn=mpn, names={str(k): v for k, v in (names or {}).items()},
                      group=group, note=note, dnp=dnp))


def R(ref, val, a, b, group, lcsc):
    add(ref, val, R0402, {1: a, 2: b}, lcsc=lcsc, group=group)


def C(ref, val, a, b, group, lcsc, size=C0402):
    add(ref, val, size, {1: a, 2: b}, lcsc=lcsc, group=group)


# ------------------------------------------------------------------ USB-C and power
G = "power"
usb = {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "S1": "GND",
       "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS",
       "A5": "CC1", "B5": "",          # plug: A5 = CC, B5 = VCONN (unused, no e-marker)
       "A6": "USB_DP", "A7": "USB_DN",
       "A2": "", "A3": "", "A10": "", "A11": "", "B2": "", "B3": "", "B10": "", "B11": "", "A8": "", "B8": ""}
add("J1", "USB-C plug", ("Connector_USB", "USB_C_Plug_Molex_105444"), usb, lcsc="C134082",
    mpn="105444-0001", names={k: k for k in usb}, group=G,
    note="male plug, board-edge straddle mount on 0.8 mm board; 5.1k Rd on CC so the phone supplies 5 V; hand-soldered")
R("R1", "5.1k", "CC1", "GND", G, "C25905")
add("U3", "USBLC6-2SC6", ("Package_TO_SOT_SMD", "SOT-23-6"),
    {1: "USB_DN", 2: "GND", 3: "USB_DP", 4: "USB_DP", 5: "VBUS", 6: "USB_DN"},
    lcsc="C7519", mpn="USBLC6-2SC6", names={1: "IO1", 2: "GND", 3: "IO2", 4: "IO2", 5: "VBUS", 6: "IO1"},
    group=G, note="USB ESD; flow-through on IO1/IO2")
# OR-ing: USB VBUS or the drone's 5 V (pad P1) feed +5V; nothing back-feeds the phone
add("D1", "B5819WS", SOD323, {1: "+5V", 2: "VBUS"}, lcsc="C64886", mpn="B5819WS", names={1: "K", 2: "A"}, group=G)
add("D2", "B5819WS", SOD323, {1: "+5V", 2: "VIN_EXT"}, lcsc="C64886", mpn="B5819WS", names={1: "K", 2: "A"}, group=G)
add("U4", "AP2112K-3.3", ("Package_TO_SOT_SMD", "SOT-23-5"),
    {1: "+5V", 2: "GND", 3: "+5V", 4: "", 5: "+3V3"}, lcsc="C51118", mpn="AP2112K-3.3TRG1",
    names={1: "VIN", 2: "GND", 3: "EN", 4: "NC", 5: "VOUT"}, group=G,
    note="600 mA LDO; worst case ~0.35 A (Wi-Fi TX + LoRa TX)")
C("C1", "10uF", "+5V", "GND", G, "C19702", C0603)
C("C2", "10uF", "+3V3", "GND", G, "C19702", C0603)

# ------------------------------------------------------------------ ESP32-C6
G = "mcu"
c6_names = {1: "GND", 2: "GND", 3: "3V3", 4: "NC", 5: "IO2", 6: "IO3", 7: "NC", 8: "EN", 9: "IO4", 10: "IO5",
            11: "GND", 12: "IO0", 13: "IO1", 14: "GND", 15: "IO6", 16: "IO7", 17: "IO12/D-", 18: "IO13/D+",
            19: "IO14", 20: "IO15", 21: "NC", 22: "IO8", 23: "IO9", 24: "IO18", 25: "IO19", 26: "IO20",
            27: "IO21", 28: "IO22", 29: "IO23", 30: "RXD0/IO17", 31: "TXD0/IO16", 32: "NC", 33: "NC", 34: "NC",
            35: "NC"}
for k in range(36, 54):
    c6_names[k] = "GND"
c6_nets = {k: "" for k in c6_names}
c6_nets.update({k: "GND" for k, v in c6_names.items() if v == "GND"})
c6_nets.update({
    3: "+3V3", 8: "EN",
    9: "UART_TX",      # IO4 -> FC RX (CRSF), receiver mode
    10: "UART_RX",     # IO5 <- FC TX
    12: "LED_G",       # IO0
    13: "LED_R",       # IO1
    17: "USB_DN", 18: "USB_DP",
    22: "IO8_PU",      # strapping, pulled up
    23: "BOOT",        # IO9 strapping (low at reset = download mode); test pad TP1
    24: "LORA_RXEN",   # IO18
    25: "LORA_NSS",    # IO19
    26: "LORA_SCK",    # IO20
    27: "LORA_MOSI",   # IO21
    28: "LORA_MISO",   # IO22
    29: "LORA_BUSY",   # IO23
    30: "LORA_DIO1",   # IO17 (RXD0: input only here, so no clash with the boot log)
    31: "LORA_NRST",   # IO16 (TXD0: boot log only toggles reset high/low before init)
})
add("U1", "ESP32-C6-MINI-1-N4", ("lora_adapter", "ESP32-C6-MINI-1"), c6_nets, lcsc="C5736265",
    mpn="ESP32-C6-MINI-1-N4", names=c6_names, group=G,
    note="BLE 5 + 802.15.4 + Wi-Fi 6; PCB antenna at board edge with copper keepout")
C("C3", "100nF", "+3V3", "GND", G, "C1525")
C("C4", "10uF", "+3V3", "GND", G, "C19702", C0603)
R("R3", "10k", "+3V3", "EN", G, "C25744")
C("C5", "1uF", "EN", "GND", G, "C52923")
R("R4", "10k", "+3V3", "IO8_PU", G, "C25744")
add("TP1", "BOOT", TP10, {1: "BOOT"}, group=G, note="short to TP2 while plugging in = ROM download mode")
add("TP2", "GND", TP10, {1: "GND"}, group=G)
R("R5", "1k", "LED_G", "LED_G_A", G, "C11702")
R("R6", "1k", "LED_R", "LED_R_A", G, "C11702")
add("D3", "green", LED0603, {1: "GND", 2: "LED_G_A"}, lcsc="C12624", mpn="KT-0603G", names={1: "K", 2: "A"}, group=G)
add("D4", "red", LED0603, {1: "GND", 2: "LED_R_A"}, lcsc="C2286", mpn="KT-0603R", names={1: "K", 2: "A"}, group=G)
# receiver-mode pads (drone side): 5 V in, GND, UART to the flight controller
add("P1", "5V_IN", TP15, {1: "VIN_EXT"}, group=G, note="drone 5 V in (receiver mode)")
add("P2", "GND", TP15, {1: "GND"}, group=G)
add("P3", "TX", TP15, {1: "UART_TX"}, group=G, note="to FC UART RX (CRSF)")
add("P4", "RX", TP15, {1: "UART_RX"}, group=G, note="from FC UART TX")

# ------------------------------------------------------------------ LoRa / sub-GHz
G = "radio"
e22_names = {1: "GND", 2: "GND", 3: "GND", 4: "GND", 5: "GND", 6: "RXEN", 7: "TXEN", 8: "DIO2", 9: "VCC",
             10: "GND", 11: "GND", 12: "GND", 13: "DIO1", 14: "BUSY", 15: "NRST", 16: "MISO", 17: "MOSI",
             18: "SCK", 19: "NSS", 20: "GND", 21: "ANT", 22: "GND"}
e22_nets = {k: ("GND" if v == "GND" else "") for k, v in e22_names.items()}
e22_nets.update({6: "LORA_RXEN", 7: "LORA_TXEN", 8: "LORA_TXEN",   # DIO2 drives TXEN (Ebyte manual option)
                 9: "+3V3", 13: "LORA_DIO1", 14: "LORA_BUSY", 15: "LORA_NRST", 16: "LORA_MISO",
                 17: "LORA_MOSI", 18: "LORA_SCK", 19: "LORA_NSS", 21: "LORA_ANT"})
add("U2", "E22-900M22S", ("lora_adapter", "E22-900M22S"), e22_nets, lcsc="C411293", mpn="E22-900M22S",
    names=e22_names, group=G, note="SX1262 module, 22 dBm, TCXO; LoRa + FSK 850-930 MHz")
C("C6", "10uF", "+3V3", "GND", G, "C19702", C0603)
C("C7", "100nF", "+3V3", "GND", G, "C1525")
# 915 MHz chip antenna on the board's right end (no external antenna). Pi match at the ground edge:
# C8 shunt / R7 series / C9 shunt. Fitted as 0 ohm + two empty shunts; tune on the finished board with a VNA.
C("C8", "DNP", "LORA_ANT", "GND", G, "")
R("R7", "0R", "LORA_ANT", "ANT_FEED", G, "C17168")
C("C9", "DNP", "ANT_FEED", "GND", G, "")
for p in parts:
    if p["ref"] in ("C8", "C9"):
        p["dnp"] = True
        p["note"] = "antenna match shunt; fit after tuning"
add("AE1", "0915AT43A0026", ("lora_adapter", "Johanson_0915AT43A0026"), {1: "ANT_FEED", 2: ""},
    mpn="0915AT43A0026E", names={1: "FEED", 2: "NC"}, group=G,
    note="Johanson 902-928 MHz chip antenna, 7 x 2 mm; pad 2 soldered for anchoring only; not stocked at LCSC, hand-soldered")

# ------------------------------------------------------------------ placement (x, y, rot, side)
# Plug centred on the long top edge (x = 0, board centre) so the stick hangs centred under the phone.
# ESP32-C6 antenna to the top edge left of the plug; E22 on the right; 915 MHz chip antenna on the right end.
P = {
    "J1": (0.0, -10.04, 0, "F"),     # footprint's PCB-edge line sits on y = -11
    "R1": (-3.2, -6.6, 90, "F"),
    "U3": (0.0, -5.4, 0, "F"),
    "D1": (0.0, 4.55, 0, "F"),
    "U4": (0.0, 7.6, 0, "F"),
    "C1": (-3.0, 7.6, 90, "F"),
    "C2": (0.0, 10.05, 0, "F"),
    # ESP32-C6, antenna to the top edge beside the plug; its LoRa pins face the E22
    "U1": (-23.1, -2.7, 0, "F"),
    "C4": (-29.6, 6.6, 0, "F"),
    "C3": (-27.1, 6.6, 0, "F"),
    "R3": (-25.1, 6.6, 0, "F"),
    "C5": (-23.1, 6.6, 0, "F"),
    "R4": (-21.1, 6.6, 0, "F"),
    "TP1": (-16.2, 9.6, 0, "F"),
    "TP2": (-14.0, 9.6, 0, "F"),
    "R5": (-12.0, 6.4, 0, "F"),
    "R6": (-12.0, 8.0, 0, "F"),
    "D3": (-9.4, 6.4, 180, "F"),
    "D4": (-9.4, 8.0, 180, "F"),
    # receiver-mode pads (drone side) along the bottom edge
    "P1": (-22.0, 9.6, 0, "F"),
    "P2": (-24.5, 9.6, 0, "F"),
    "P3": (-27.0, 9.6, 0, "F"),
    "P4": (-29.5, 9.6, 0, "F"),
    "D2": (-18.9, 9.6, 0, "F"),
    # radio (right), its match at the ground edge and the chip antenna in the bottom-right corner
    "U2": (13.0, -0.6, 0, "F"),        # 1.1 mm up so the antenna feed can run below it along the bottom edge
    "C7": (22.6, -6.56, 90, "F"),
    "C6": (22.6, -4.0, 90, "F"),
    "C8": (21.8, 8.6, 90, "F"),
    "R7": (22.4, 10.1, 0, "F"),
    "C9": (23.3, 8.6, 90, "F"),
    "AE1": (27.8, 9.0, 0, "F"),
}

# ESP32-C6 antenna: no copper on any layer under and beside the printed antenna (top edge, left of the plug)
KEEP_ALL = [(-32.0, -11.0, -14.1, -5.5)]
# no top-layer routing under the module bodies (inside their pad rings)
KEEP_F = [(-28.3, -4.3, -17.9, 4.3), (6.8, -10.7, 18.6, 9.6),   # E22 body; RF feed exits pin 21 to the left
          (24.0, -11.0, 32.0, 7.6)]            # antenna end: top copper only for the feed along the bottom edge
# 915 MHz antenna end: no copper on the inner and bottom layers (and no pour on top; see build_pcb)
ANT_CLEAR = (24.0, -11.0, 32.0, 11.0)
KEEP_IN = [ANT_CLEAR]

# plug pads sit 0.12 mm apart with a 0.1 mm local clearance; the router rasterises them 0.04 mm smaller
ROUTER_SHRINK = {"J1": 0.04}
# ...so keep via centres clear of the plug pad row by hand (0.1 mm copper / 0.2 mm hole clearance)
VIA_KEEP = [(-3.4, -11.0, 3.4, -9.1)]

TOP_ONLY = ("LORA_ANT", "ANT_FEED")   # 915 MHz feed stays on the top layer over the GND plane
WIDTH = {"VBUS": 0.2, "+5V": 0.4, "VIN_EXT": 0.4, "LORA_ANT": 0.18, "ANT_FEED": 0.18}   # ~50 ohm on JLC04081H-3313 (L1-L2 ~0.1 mm); check in JLC impedance calc


def finalize():
    return parts
