"""Pin tables (pad number -> pin name) for the ICs on drone-mini.
Sources are noted per table. Anything marked TODO-VERIFY is not yet checked
against a datasheet PDF."""

# DRV8316R, RGF VQFN-40 7x5 mm, TI SLVSF16B Table 6-1 (SPI variant column)
DRV8316R = {
    1: "NC", 2: "AGND", 3: "FB_BK", 4: "GND_BK", 5: "SW_BK", 6: "CPL", 7: "CPH",
    8: "CP", 9: "VM", 10: "VM", 11: "VM", 12: "PGND", 13: "OUTA", 14: "OUTA",
    15: "PGND", 16: "OUTB", 17: "OUTB", 18: "PGND", 19: "OUTC", 20: "OUTC",
    21: "DRVOFF", 22: "nFAULT", 23: "nSLEEP", 24: "NC", 25: "AVDD", 26: "AGND",
    27: "INHA", 28: "INLA", 29: "INHB", 30: "INLB", 31: "INHC", 32: "INLC",
    33: "SDO", 34: "SDI", 35: "SCLK", 36: "nSCS", 37: "VREF/ILIM", 38: "SOC",
    39: "SOB", 40: "SOA", 41: "EP_GND",
}

# AT32F421K8U7, QFN32 5x5 mm, Artery AT32F421 datasheet v2.02 Table 5
AT32F421_QFN32 = {
    1: "VDD", 2: "PF0", 3: "PF1", 4: "NRST", 5: "VDDA", 6: "PA0", 7: "PA1",
    8: "PA2", 9: "PA3", 10: "PA4", 11: "PA5", 12: "PA6", 13: "PA7", 14: "PB0",
    15: "PB1", 16: "PB2", 17: "VDD", 18: "PA8", 19: "PA9", 20: "PA10",
    21: "PA11", 22: "PA12", 23: "PA13", 24: "PA14", 25: "PA15", 26: "PB3",
    27: "PB4", 28: "PB5", 29: "PB6", 30: "PB7", 31: "BOOT0", 32: "PB8",
    33: "EP_VSS",
}

# ESP32-S3 QFN56 7x7 mm, Espressif ESP32-S3 datasheet v2.2 Table 2-1
ESP32S3_QFN56 = {
    1: "LNA_IN", 2: "VDD3P3", 3: "VDD3P3", 4: "CHIP_PU", 5: "GPIO0", 6: "GPIO1",
    7: "GPIO2", 8: "GPIO3", 9: "GPIO4", 10: "GPIO5", 11: "GPIO6", 12: "GPIO7",
    13: "GPIO8", 14: "GPIO9", 15: "GPIO10", 16: "GPIO11", 17: "GPIO12",
    18: "GPIO13", 19: "GPIO14", 20: "VDD3P3_RTC", 21: "GPIO15", 22: "GPIO16",
    23: "GPIO17", 24: "GPIO18", 25: "GPIO19", 26: "GPIO20", 27: "GPIO21",
    28: "SPICS1", 29: "VDD_SPI", 30: "SPIHD", 31: "SPIWP", 32: "SPICS0",
    33: "SPICLK", 34: "SPIQ", 35: "SPID", 36: "GPIO48", 37: "GPIO47",
    38: "GPIO33", 39: "GPIO34", 40: "GPIO35", 41: "GPIO36", 42: "GPIO37",
    43: "GPIO38", 44: "GPIO39", 45: "GPIO40", 46: "VDD3P3_CPU", 47: "GPIO41",
    48: "GPIO42", 49: "GPIO43", 50: "GPIO44", 51: "GPIO45", 52: "GPIO46",
    53: "XTAL_N", 54: "XTAL_P", 55: "VDDA", 56: "VDDA", 57: "GND",
}

# AT32F435CGU7 QFN48 6x6 mm. Filled from research; see notes.
AT32F435_QFN48 = None  # set below once verified

# BMI270 / ICM-42688-P shared LGA-14 2.5x3 footprint (pins 6,7 GND; 2,3,10,11 NC)
IMU_LGA14 = {
    1: "SDO", 2: "ASDX", 3: "ASCX", 4: "INT1", 5: "VDDIO", 6: "GNDIO", 7: "GND",
    8: "VDD", 9: "INT2", 10: "OCSB", 11: "OSDO", 12: "CSB", 13: "SCX", 14: "SDX",
}

# TPS563201 SOT-23-6 (DDC): 1 GND, 2 SW, 3 VIN, 4 VFB, 5 EN, 6 VBST
TPS563201 = {1: "GND", 2: "SW", 3: "VIN", 4: "VFB", 5: "EN", 6: "VBST"}

# ME6211 SOT-23-5: 1 VIN, 2 GND, 3 CE, 4 NC, 5 VOUT
ME6211 = {1: "VIN", 2: "GND", 3: "CE", 4: "NC", 5: "VOUT"}
