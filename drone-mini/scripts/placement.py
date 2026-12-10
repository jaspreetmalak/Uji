"""Placement for drone-mini. Coordinates in mm, board centre = (0,0), +y = rear.
ESC blocks sit on the bottom side with 4-fold rotational symmetry."""
import math
P = {}

H = 25.5 / 2
for k, (x, y) in enumerate([(-H, -H), (H, -H), (H, H), (-H, H)]):
    P[f"H{k+1}"] = (x, y, 0, "F")

# ---- one ESC block in local coords for the rear-right quadrant (bottom side)
# (x, y, rot) ; rot in degrees as KiCad sees it after flipping to bottom
ESC_LOCAL = {
    "DRV": (10.03, 5.8, 180),      # outputs face the rear edge, logic side faces the MCU
    "MCU": (2.4, 5.5, 0),        # PA7-PA10/PB0/PB1 (gate inputs) face the DRV
    "MA": (9.4, 13.6, 0), "MB": (7.6, 13.6, 0), "MC": (5.8, 13.6, 0),
    "C1": (13.95, 10.3, 90),       # 10uF VM bulk (0805), next to VM pins 9-11
    "C2": (13.4, 7.75, 270),       # VM 100nF
    "C4": (14.35, 7.0, 270),        # CP 1uF
    "C5": (13.4, 5.75, 90),       # CPH-CPL 47nF
    "R1": (13.6, 3.5, 270),        # buck series R
    "C8": (13.5, 1.35, 0),       # buck output 22uF 0603
    "C6": (7.9, 1.4, 0),         # AVDD 1uF
    "C7": (9.8, 1.4, 0),         # VREF 100nF
    "C11": (0.75, 1.9, 0),        # MCU VDDA
    "C12": (2.6, 1.9, 0),        # MCU NRST
    "C10": (4.4, 1.9, 0),        # MCU VDD pin 17
    "C9": (3.0, 10.3, 0),        # MCU VDD pin 1
    "R3": (3.0, 9.3, 0),         # NEUT to GND
    "R2": (5.4, 9.6, 0),         # nFAULT pull-up
    "R4": (5.4, 10.6, 0),        # nSLEEP pull-up
    "RN2": (1.2, 9.7, 0),        # BEMF bottoms
    "RN1": (1.2, 12.1, 0),       # BEMF tops
    "RN3": (3.2, 12.1, 0),       # star
    "TPD": (1.0, 14.2, 0), "TPC": (2.3, 14.2, 0),
}


def rot(x, y, k):
    for _ in range(k):
        x, y = -y, x
    return x, y


# quadrant k: rotate the rear-right block by k*90 deg about the centre.
# ESC numbering follows Betaflight: 1 rear-right, 2 front-right, 3 rear-left, 4 front-left
QUAD = {1: 0, 2: 3, 4: 2, 3: 1}
for i in range(1, 5):
    k = QUAD[i]
    b = 100 + 20 * (i - 1)
    refs = {"DRV": f"U{20+i}", "MCU": f"U{10+i}", "MA": f"M{i}A", "MB": f"M{i}B", "MC": f"M{i}C",
            "TPD": f"TP{20+2*(i-1)}", "TPC": f"TP{21+2*(i-1)}"}
    for n in range(1, 13):
        refs[f"C{n}"] = f"C{b+n}"
    for n in range(1, 5):
        refs[f"R{n}"] = f"R{b+n}"
    for n in range(1, 4):
        refs[f"RN{n}"] = f"RN{b+n}"
    for key, (x, y, r) in ESC_LOCAL.items():
        X, Y = rot(x, y, k)
        P[refs[key]] = (X, Y, (r - 90 * k) % 360, "B")

# ---- top side
P.update({
    # camera FPC on the front edge, cable entry facing forward
    "J5": (0.0, -11.0, 180, "F"),
    # ESP32-S3: camera GPIOs face the FPC (top) and the left; LNA_IN at its top-right corner
    "U5": (6.0, -4.6, 270, "F"),
    "C30": (10.46, -8.85, 90, "F"), "L3": (10.46, -7.0, 90, "F"), "C31": (10.46, -5.15, 90, "F"),
    "J4": (12.72, -7.0, 0, "F"),          # U.FL
    "Y2": (12.4, -3.4, 0, "F"), "C22": (14.3, -3.4, 90, "F"), "C23": (10.6, -3.05, 90, "F"),
    "C24": (3.3, 2.4, 0, "F"), "C25": (11.0, -0.6, 0, "F"), "C26": (13.5, -1.6, 0, "F"),
    "C27": (13.5, -0.6, 0, "F"), "C28": (6.0, 0.0, 0, "F"),
    "R13": (11.0, 0.4, 0, "F"), "C29": (13.5, 0.4, 0, "F"), "R14": (11.0, 1.4, 0, "F"),
    "D4": (13.5, 1.4, 0, "F"), "R15": (13.5, 2.4, 0, "F"),
    "TP11": (8.6, 1.4, 0, "F"), "TP12": (8.6, 2.8, 0, "F"),
    # camera LDOs between the FC and the ESP32
    "U6": (0.2, -5.7, 90, "F"), "U7": (0.2, -1.7, 90, "F"),
    "C32": (2.8, 0.6, 0, "F"), "C33": (0.6, 0.9, 0, "F"), "C34": (4.7, 0.9, 0, "F"),
    # flight controller
    "U1": (-5.8, -4.0, 0, "F"),
    "C13": (-8.0, -8.06, 0, "F"), "R7": (-6.1, -8.06, 0, "F"), "C16": (-4.25, -8.06, 0, "F"),
    "C14": (-2.4, -8.06, 0, "F"), "C15": (-3.6, 0.0, 0, "F"),
    "C17": (-9.9, -2.4, 90, "F"), "C18": (-9.9, -0.5, 90, "F"),
    "Y1": (-11.4, -5.6, 0, "F"), "C11": (-13.6, -6.5, 90, "F"), "C12": (-13.6, -4.6, 90, "F"),
    "TP1": (-11.0, -8.6, 0, "F"), "TP2": (-12.4, -8.6, 0, "F"),
    "TP3": (-11.4, -3.2, 0, "F"), "TP4": (-12.8, -3.2, 0, "F"),
    "D2": (-6.6, 0.0, 0, "F"), "R11": (-6.6, 1.0, 0, "F"),
    "D3": (-8.5, 0.6, 90, "F"), "R12": (-9.5, 1.4, 90, "F"),
    # IMU near the board centre
    "U4": (-1.6, 3.0, 0, "F"), "R10": (-4.4, 2.6, 90, "F"), "C20": (-1.6, 5.0, 0, "F"),
    "C21": (1.0, 2.8, 90, "F"),
    # receiver / peripheral solder pads on the left edge
    "TP5": (-14.0, -1.4, 0, "F"), "TP6": (-14.0, 0.3, 0, "F"), "TP7": (-14.0, 2.0, 0, "F"),
    "TP8": (-14.0, 3.7, 0, "F"), "TP9": (-14.0, 5.4, 0, "F"), "TP10": (-14.0, 7.1, 0, "F"),
    # USB-C on the rear edge, battery pads either side
    "J3": (0.0, 11.95, 0, "F"),
    "C19": (2.4, 5.6, 90, "F"),
    "D1": (6.6, 7.6, 0, "F"),
    "J1": (-7.6, 12.9, 0, "F"), "J2": (7.6, 12.9, 0, "F"),
    "C1": (-7.6, 10.4, 0, "F"), "C2": (7.6, 10.4, 0, "F"),
    # 3V3 buck (left)
    "U2": (-10.4, 4.0, 0, "F"), "C3": (-10.4, 6.6, 0, "F"), "C4": (-12.6, 4.0, 90, "F"),
    "L1": (-6.6, 4.4, 90, "F"), "C5": (-6.4, 8.3, 0, "F"), "C6": (-10.0, 8.3, 0, "F"),
    "R1": (-8.4, 2.6, 90, "F"), "R2": (-7.4, 2.6, 90, "F"),
    # 5V buck (right)
    "U3": (10.4, 5.0, 0, "F"), "C7": (10.4, 7.6, 0, "F"), "C8": (12.6, 5.0, 90, "F"),
    "L2": (7.0, 4.6, 90, "F"), "C9": (13.4, 9.0, 90, "F"),
    "R3": (12.6, 3.0, 90, "F"), "R4": (10.6, 3.0, 90, "F"),
    "R5": (-3.6, 1.0, 0, "F"), "R6": (-5.4, -0.0, 90, "F"), "C10": (-8.2, -0.4, 0, "F"),
})
