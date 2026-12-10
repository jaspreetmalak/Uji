"""drone-mini netlist: every part, its footprint, LCSC number and pad->net map.
One source of truth for the schematic, the PCB and the BOM."""
from pins import *

KL = "/usr/share/kicad/footprints"
R0402 = ("Resistor_SMD", "R_0402_1005Metric")
C0402 = ("Capacitor_SMD", "C_0402_1005Metric")
C0603 = ("Capacitor_SMD", "C_0603_1608Metric")
C0805 = ("Capacitor_SMD", "C_0805_2012Metric")
RN4 = ("Resistor_SMD", "R_Array_Convex_4x0402")
LED0402 = ("LED_SMD", "LED_0402_1005Metric")

parts = []   # list of dicts


def add(ref, value, fp, pins, lcsc="", mpn="", names=None, group="", note="", dnp=False):
    """pins: {pad: net} ; names: {pad: pin name} for the schematic symbol."""
    parts.append(dict(ref=ref, value=value, fp=fp, pins={str(k): v for k, v in pins.items()},
                      lcsc=lcsc, mpn=mpn, names={str(k): v for k, v in (names or {}).items()},
                      group=group, note=note, dnp=dnp))


def R(ref, val, a, b, group, lcsc="", size=R0402):
    add(ref, val, size, {1: a, 2: b}, lcsc=lcsc, group=group)


def C(ref, val, a, b, group, lcsc="", size=C0402):
    add(ref, val, size, {1: a, 2: b}, lcsc=lcsc, group=group)


def ic(ref, value, fp, table, netmap, lcsc, mpn, group, default=None):
    """netmap: pin name -> net (applies to every pad with that name)."""
    pins = {}
    for pad, name in table.items():
        net = netmap.get(name, default)
        if net is None:
            net = ""  # no connect
        pins[pad] = net
    add(ref, value, fp, pins, lcsc=lcsc, mpn=mpn, names=table, group=group)


# ---------------------------------------------------------------- power
G = "power"
add("J1", "BAT+", ("custom", "PAD_BAT"), {1: "VBAT"}, group=G, note="battery +, 2S-3S")
add("J2", "BAT-", ("custom", "PAD_BAT"), {1: "GND"}, group=G, note="battery -")
C("C1", "10uF 25V", "VBAT", "GND", G, "C15850", C0805)
C("C2", "10uF 25V", "VBAT", "GND", G, "C15850", C0805)
# 3.3 V buck, TPS563201: Vout = 0.768*(1+R1/R2) = 0.768*(1+33.2/10)=3.32 V
ic("U2", "TPS563201", ("Package_TO_SOT_SMD", "TSOT-23-6"), TPS563201,
   {"GND": "GND", "SW": "SW_3V3", "VIN": "VBAT", "VFB": "FB_3V3", "EN": "VBAT", "VBST": "BST_3V3"},
   "C116592", "TPS563201DDCR", G)
C("C3", "10uF 25V", "VBAT", "GND", G, "C15850", C0805)
C("C4", "100nF", "BST_3V3", "SW_3V3", G, "C1525")
add("L1", "3.3uH", ("Inductor_SMD", "L_1008_2520Metric"), {1: "SW_3V3", 2: "+3V3"}, lcsc="C17701199",
    mpn="MTQH252010S3R3MBT", group=G)
C("C5", "22uF 10V", "+3V3", "GND", G, "C86295", C0603)
C("C6", "22uF 10V", "+3V3", "GND", G, "C86295", C0603)
R("R1", "33.2k", "+3V3", "FB_3V3", G, "C122548")
R("R2", "10k", "FB_3V3", "GND", G, "C25744")
# 5 V buck for receiver / accessories: 0.768*(1+56/10)=5.07 V
ic("U3", "TPS563201", ("Package_TO_SOT_SMD", "TSOT-23-6"), TPS563201,
   {"GND": "GND", "SW": "SW_5V", "VIN": "VBAT", "VFB": "FB_5V", "EN": "VBAT", "VBST": "BST_5V"},
   "C116592", "TPS563201DDCR", G)
C("C7", "10uF 25V", "VBAT", "GND", G, "C15850", C0805)
C("C8", "100nF", "BST_5V", "SW_5V", G, "C1525")
add("L2", "4.7uH", ("Inductor_SMD", "L_1008_2520Metric"), {1: "SW_5V", 2: "+5V"}, lcsc="C41347762",
    mpn="AFE252012S4R7MBT", group=G)
C("C9", "22uF 10V", "+5V", "GND", G, "C86295", C0603)
R("R3", "56k", "+5V", "FB_5V", G, "C25796")
R("R4", "10k", "FB_5V", "GND", G, "C25744")
# USB power: VBUS -> Schottky -> VBAT rail so the board runs from USB for setup
add("D1", "B5819WS", ("Diode_SMD", "D_SOD-323"), {1: "VBAT", 2: "VBUS"}, lcsc="C64886",
    mpn="B5819WS", group=G)
# battery voltage sense (shared by FC and ESC MCUs): 10k/1k -> 1/11
R("R5", "10k", "VBAT", "VBAT_SENSE", G, "C25744")
R("R6", "1k", "VBAT_SENSE", "GND", G, "C11702")
C("C10", "100nF", "VBAT_SENSE", "GND", G, "C1525")

# ---------------------------------------------------------------- flight controller
G = "fc"
FC_MAP = {
    "VDD": "+3V3", "VSS": "GND", "VDDA": "+3V3", "VSSA": "GND", "VBAT": "+3V3",
    "EP_VSS": "GND", "NRST": "FC_NRST", "BOOT0": "FC_BOOT0",
    "PH0": "FC_XI", "PH1": "FC_XO",
    "PA0": "VBAT_SENSE", "PA2": "UART2_TX", "PA3": "UART2_RX",
    "PA4": "IMU_CS", "PA5": "IMU_SCK", "PA6": "IMU_MISO", "PA7": "IMU_MOSI",
    "PA9": "FC_TX1", "PA10": "FC_RX1", "PA11": "USB_DM", "PA12": "USB_DP",
    "PA13": "FC_SWDIO", "PA14": "FC_SWCLK",
    "PB6": "MOTOR1", "PB7": "MOTOR2", "PB8": "MOTOR3", "PB9": "MOTOR4",
    "PB10": "UART3_TX", "PB11": "UART3_RX", "PB12": "IMU_INT",
    "PB14": "ESP_BOOT", "PB15": "ESP_EN", "PC13": "LED_FC1", "PC14": "LED_FC2",
}
# placeholder, overwritten in finalize() once the AT32F435 table is set
FC_IC = dict(ref="U1", value="AT32F435CGU7",
             fp=("Package_DFN_QFN", "QFN-48-1EP_6x6mm_P0.4mm_EP4.2x4.2mm"),
             lcsc="C5178937", mpn="AT32F435CGU7", group=G)
add("Y1", "16MHz", ("Crystal", "Crystal_SMD_2016-4Pin_2.0x1.6mm"),
    {1: "FC_XO", 2: "GND", 3: "FC_XI", 4: "GND"}, lcsc="C2682778", mpn="X201616MOB4SI (16MHz 12pF)", group=G)
C("C11", "12pF", "FC_XI", "GND", G, "C1547")
C("C12", "12pF", "FC_XO", "GND", G, "C1547")
for i, ref in enumerate(["C13", "C14", "C15"]):
    C(ref, "100nF", "+3V3", "GND", G, "C1525")
C("C16", "4.7uF", "+3V3", "GND", G, "C23733")
C("C17", "1uF", "+3V3", "GND", G, "C52923")   # VDDA
C("C18", "100nF", "FC_NRST", "GND", G, "C1525")
R("R7", "10k", "FC_BOOT0", "GND", G, "C25744")
add("TP1", "BOOT", ("TestPoint", "TestPoint_Pad_D1.0mm"), {1: "FC_BOOT0"}, group=G,
    note="short to 3V3 pad while plugging USB for DFU")
add("TP2", "3V3", ("TestPoint", "TestPoint_Pad_D1.0mm"), {1: "+3V3"}, group=G)
add("TP3", "SWDIO", ("TestPoint", "TestPoint_Pad_D1.0mm"), {1: "FC_SWDIO"}, group=G)
add("TP4", "SWCLK", ("TestPoint", "TestPoint_Pad_D1.0mm"), {1: "FC_SWCLK"}, group=G)
# USB on a 4-pin JST-SH (all-SMD). A USB-C receptacle's through-hole shell pegs would land
# in the ESC blocks on the bottom side, so USB comes in through a short SH-to-USB-C lead.
add("J3", "USB (JST-SH 4p)", ("Connector_JST", "JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal"),
    {"1": "VBUS", "2": "USB_DM", "3": "USB_DP", "4": "GND", "MP": "GND"},
    lcsc="C160404", mpn="SM04B-SRSS-TB(LF)(SN)", group=G)
C("C19", "1uF", "VBUS", "GND", G, "C52923")
# IMU (BMI270 fitted; ICM-42688-P drops in on the same pads)
ic("U4", "BMI270", ("Package_LGA", "Bosch_LGA-14_3x2.5mm_P0.5mm"), IMU_LGA14,
   {"SDO": "IMU_MISO", "INT1": "IMU_INT", "VDDIO": "+3V3_IMU", "GNDIO": "GND", "GND": "GND",
    "VDD": "+3V3_IMU", "CSB": "IMU_CS", "SCX": "IMU_SCK", "SDX": "IMU_MOSI"},
   "C2836813", "BMI270", G)
R("R10", "10R", "+3V3", "+3V3_IMU", G, "C25077")
C("C20", "1uF", "+3V3_IMU", "GND", G, "C52923")
C("C21", "100nF", "+3V3_IMU", "GND", G, "C1525")
# LEDs
add("D2", "blue", LED0402, {1: "LED_FC1_K", 2: "+3V3"}, lcsc="C130724", group=G)
R("R11", "1k", "LED_FC1", "LED_FC1_K", G, "C11702")
add("D3", "green", LED0402, {1: "LED_FC2_K", 2: "+3V3"}, lcsc="C130723", group=G)
R("R12", "1k", "LED_FC2", "LED_FC2_K", G, "C11702")
# receiver / spare UART pads
for ref, net in [("TP5", "+5V"), ("TP6", "GND"), ("TP7", "UART2_TX"), ("TP8", "UART2_RX"),
                 ("TP9", "UART3_TX"), ("TP10", "UART3_RX")]:
    add(ref, net, ("custom", "PAD_SIG"), {1: net}, group=G)

# ---------------------------------------------------------------- ESP32-S3 video link
G = "video"
CAM_GPIO = {  # camera function -> ESP32-S3 GPIO (any GPIO via matrix); tuned to the layout
    "Y2": "GPIO11", "Y3": "GPIO9", "Y4": "GPIO8", "Y5": "GPIO10", "Y6": "GPIO12",
    "Y7": "GPIO18", "Y8": "GPIO17", "Y9": "GPIO16", "XCLK": "GPIO15", "PCLK": "GPIO13",
    "VSYNC": "GPIO6", "HREF": "GPIO7", "SIOD": "GPIO4", "SIOC": "GPIO5",
    "PWDN": "GPIO14", "RESET": "GPIO2",
}
ESP_MAP = {"VDD3P3": "+3V3", "VDD3P3_RTC": "+3V3", "VDD3P3_CPU": "+3V3", "VDDA": "+3V3",
           "VDD_SPI": "ESP_VSPI", "GND": "GND", "CHIP_PU": "ESP_EN", "GPIO0": "ESP_BOOT",
           "LNA_IN": "ESP_RF", "XTAL_N": "ESP_XN", "XTAL_P": "ESP_XP",
           "GPIO19": "ESP_USB_DM", "GPIO20": "ESP_USB_DP",
           "GPIO43": "FC_RX1", "GPIO44": "FC_TX1", "GPIO21": "LED_ESP"}
for f, g in CAM_GPIO.items():
    ESP_MAP[g] = "CAM_" + f
ic("U5", "ESP32-S3FH4R2", ("Package_DFN_QFN", "QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm"), ESP32S3_QFN56,
   ESP_MAP, "C3013940", "ESP32-S3FH4R2", G)
add("Y2", "40MHz", ("Crystal", "Crystal_SMD_2016-4Pin_2.0x1.6mm"),
    {1: "ESP_XP", 2: "GND", 3: "ESP_XN", 4: "GND"}, lcsc="C2933016", mpn="40MHz 2016 10pF", group=G)
C("C22", "15pF", "ESP_XP", "GND", G, "C1548")
C("C23", "15pF", "ESP_XN", "GND", G, "C1548")
C("C24", "10uF", "+3V3", "GND", G, "C19702", C0603)
C("C25", "100nF", "+3V3", "GND", G, "C1525")
C("C26", "100nF", "+3V3", "GND", G, "C1525")
C("C27", "100nF", "+3V3", "GND", G, "C1525")
C("C28", "1uF", "ESP_VSPI", "GND", G, "C52923")
R("R13", "10k", "+3V3", "ESP_EN", G, "C25744")
C("C29", "1uF", "ESP_EN", "GND", G, "C52923")
R("R14", "10k", "+3V3", "ESP_BOOT", G, "C25744")
# RF: pi match to U.FL (values per Espressif reference; tune on the bench)
C("C30", "1.5pF", "ESP_RF", "GND", G, "C1552")
add("L3", "2.4nH", ("Inductor_SMD", "L_0402_1005Metric"), {1: "ESP_RF", 2: "ANT"}, lcsc="C97997",
    group=G)
C("C31", "1.5pF", "ANT", "GND", G, "C1552")
add("J4", "U.FL", ("Connector_Coaxial", "U.FL_Hirose_U.FL-R-SMT-1_Vertical"),
    {1: "ANT", 2: "GND"}, lcsc="C88374", mpn="U.FL-R-SMT-1(10)", group=G)
add("D4", "red", LED0402, {1: "LED_ESP_K", 2: "+3V3"}, lcsc="C130719", group=G)
R("R15", "1k", "LED_ESP", "LED_ESP_K", G, "C11702")
add("TP11", "ESP D-", ("TestPoint", "TestPoint_Pad_D1.0mm"), {1: "ESP_USB_DM"}, group=G)
add("TP12", "ESP D+", ("TestPoint", "TestPoint_Pad_D1.0mm"), {1: "ESP_USB_DP"}, group=G)
# camera supplies
ic("U6", "ME6211C28", ("Package_TO_SOT_SMD", "SOT-23-5"), ME6211,
   {"VIN": "+3V3", "GND": "GND", "CE": "+3V3", "VOUT": "CAM_2V8"}, "C53099", "ME6211C28M5G-N", G)
ic("U7", "ME6211C12", ("Package_TO_SOT_SMD", "SOT-23-5"), ME6211,
   {"VIN": "+3V3", "GND": "GND", "CE": "+3V3", "VOUT": "CAM_1V2"}, "C236672", "ME6211C12M5G-N", G)
C("C32", "1uF", "CAM_2V8", "GND", G, "C52923")
C("C33", "1uF", "CAM_1V2", "GND", G, "C52923")
C("C34", "1uF", "+3V3", "GND", G, "C52923")
CAM_FPC = None  # set in finalize() once the 24-pin pinout is verified

# ---------------------------------------------------------------- ESCs
# AM32-style pin map for AT32F421 (finalised in finalize()).
ESC_MCU_MAP = {
    "PA8": "INHA", "PA9": "INHB", "PA10": "INHC", "PA7": "INLA", "PB0": "INLB", "PB1": "INLC",
    "PA0": "BEMF_C", "PA4": "BEMF_B", "PA5": "BEMF_A", "PA1": "NEUT",
    "PB4": "SIG", "PA3": "VBAT_SENSE",
    "PA12": "NFAULT",
    "PA11": "NSLEEP", "PB7": "DRVOFF", "PA13": "SWDIO", "PA14": "SWCLK", "NRST": "NRST",
}


def esc(i):
    G = f"esc{i}"
    p = f"ESC{i}_"
    mm = {"VDD": "+3V3", "VDDA": "+3V3", "EP_VSS": "GND", "BOOT0": "GND"}
    for pin, fn in ESC_MCU_MAP.items():
        if fn == "SIG":
            mm[pin] = f"MOTOR{i}"
        elif fn == "VBAT_SENSE":
            mm[pin] = "VBAT_SENSE"
        else:
            mm[pin] = p + fn
    ic(f"U{10+i}", "AT32F421K8U7", ("Package_DFN_QFN", "QFN-32-1EP_5x5mm_P0.5mm_EP3.45x3.45mm"),
       AT32F421_QFN32, mm, "C2965611", "AT32F421K8U7", G)
    dm = {"AGND": "GND", "GND_BK": "GND", "PGND": "GND", "EP_GND": "GND", "VM": "VBAT",
          "FB_BK": p + "VBK", "SW_BK": p + "SWBK", "CPL": p + "CPL", "CPH": p + "CPH", "CP": p + "CP",
          "OUTA": p + "OUTA", "OUTB": p + "OUTB", "OUTC": p + "OUTC",
          "DRVOFF": p + "DRVOFF", "nFAULT": p + "NFAULT", "nSLEEP": p + "NSLEEP",
          "AVDD": p + "AVDD", "VREF/ILIM": p + "AVDD",
          "INHA": p + "INHA", "INLA": p + "INLA", "INHB": p + "INHB", "INLB": p + "INLB",
          "INHC": p + "INHC", "INLC": p + "INLC"}
    # SPI pins left open: nSCS has an internal pull-up and SCLK/SDI internal pull-downs, and the
    # register defaults (6x PWM) suit AM32, so no SPI writes are needed. See README.
    ic(f"U{20+i}", "DRV8316R", ("custom", "VQFN40_5x7"), DRV8316R, dm, "C5218861", "DRV8316RRGFR", G)
    b = 100 + 20 * (i - 1)   # ref base for passives
    C(f"C{b+1}", "10uF 25V", "VBAT", "GND", G, "C15850", C0805)
    C(f"C{b+2}", "100nF 50V", "VBAT", "GND", G, "C307331")
    C(f"C{b+4}", "1uF 16V", p + "CP", "VBAT", G, "C52923")
    C(f"C{b+5}", "47nF 50V", p + "CPH", p + "CPL", G, "C307339")
    C(f"C{b+6}", "1uF", p + "AVDD", "GND", G, "C52923")
    C(f"C{b+7}", "100nF", p + "AVDD", "GND", G, "C1525")      # VREF
    R(f"R{b+1}", "22R", p + "SWBK", p + "VBK", G, "C25092")    # buck in resistor mode, unloaded
    C(f"C{b+8}", "22uF 10V", p + "VBK", "GND", G, "C86295", C0603)
    R(f"R{b+2}", "5.1k", p + "NFAULT", "+3V3", G, "C25905")
    R(f"R{b+4}", "10k", p + "NSLEEP", "+3V3", G, "C25744")   # keeps driver awake with stock AM32
    C(f"C{b+9}", "100nF", "+3V3", "GND", G, "C1525")
    C(f"C{b+10}", "100nF", "+3V3", "GND", G, "C1525")
    C(f"C{b+11}", "1uF", "+3V3", "GND", G, "C52923")
    C(f"C{b+12}", "100nF", p + "NRST", "GND", G, "C1525")
    # BEMF sensing: phase dividers 10k/2.2k and a 3x10k star with 750R to ground
    add(f"RN{b+1}", "4x10k", RN4, {1: p + "OUTA", 8: p + "BEMF_A", 2: p + "OUTB", 7: p + "BEMF_B",
                                    3: p + "OUTC", 6: p + "BEMF_C", 4: "", 5: ""},
        lcsc="C25725", mpn="4D02WGJ0103TCE", group=G)
    add(f"RN{b+2}", "4x2.2k", RN4, {1: p + "BEMF_A", 8: "GND", 2: p + "BEMF_B", 7: "GND",
                                     3: p + "BEMF_C", 6: "GND", 4: "", 5: ""},
        lcsc="C26075", mpn="4D02WGJ0222TCE", group=G)
    R(f"R{b+3}", "750R", p + "NEUT", "GND", G, "C137936")
    add(f"RN{b+3}", "4x10k", RN4, {1: p + "OUTA", 8: p + "NEUT", 2: p + "OUTB", 7: p + "NEUT",
                                    3: p + "OUTC", 6: p + "NEUT", 4: "", 5: ""},
        lcsc="C25725", mpn="4D02WGJ0103TCE", group=G)
    for k, (fn, nm) in enumerate([("SWDIO", "DIO"), ("SWCLK", "CLK")]):
        add(f"TP{20+2*(i-1)+k}", f"E{i}{nm}", ("custom", "PAD_TP06"), {1: p + fn}, group=G)
    for k, ph in enumerate("ABC"):
        add(f"M{i}{ph}", f"M{i}{ph}", ("custom", "PAD_MOTOR"), {1: p + "OUT" + ph}, group=G)


for i in range(1, 5):
    esc(i)

# mounting holes
for k in range(4):
    add(f"H{k+1}", "M2", ("MountingHole", "MountingHole_2.2mm_M2"), {}, group="mech")


def finalize(fc_table, cam_fpc):
    """Add the parts whose pin tables come from later research."""
    global parts
    d = FC_IC
    ic(d["ref"], d["value"], d["fp"], fc_table, FC_MAP, d["lcsc"], d["mpn"], d["group"])
    add("J5", "OV2640 FPC", ("Connector_FFC-FPC", "Jushuo_AFC07-S24FCA-00_1x24-1MP_P0.50_Horizontal"),
        cam_fpc, lcsc="C11092", mpn="AFC07-S24ECC-00", group="video")
    # layout-driven pin moves made while routing the 38 mm board (firmware must match, see README)
    for ref, pin, net in BOARD_PIN_MOVES:
        for p in parts:
            if p["ref"] == ref:
                p["pins"][str(pin)] = net
    return parts


BOARD_PIN_MOVES = [
    # FC link RX moved from ESP32-S3 pad 49 to pad 38 (GPIO matrix, any GPIO works)
    ("U5", 38, "FC_RX1"), ("U5", 49, ""),
    # ESC2 and ESC4 MCUs: timer CH1 and CH3 pairs swapped so the gate lines don't cross
    ("U12", 13, "ESC2_INLC"), ("U12", 15, "ESC2_INLA"), ("U12", 18, "ESC2_INHC"), ("U12", 20, "ESC2_INHA"),
    ("U14", 13, "ESC4_INLC"), ("U14", 15, "ESC4_INLA"), ("U14", 18, "ESC4_INHC"), ("U14", 20, "ESC4_INHA"),
]
