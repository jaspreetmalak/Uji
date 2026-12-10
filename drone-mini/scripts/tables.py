"""Pin tables that came from later research (FC MCU, camera FPC)."""
# AT32F435 QFN48 = AT32F403A QFN48 order (Artery MG0018: pin-to-pin compatible) with the
# MG0018 Table 2 differences applied: 5 PH0, 6 PH1, 23 PH3, 35 PH2. EP = VSS (main ground).
# Not yet checked against the F435 datasheet Table 8: confirm before fab.
FC = {i+1: n for i, n in enumerate("VBAT PC13 PC14 PC15 PH0 PH1 NRST VSSA VDDA PA0 PA1 PA2 PA3 PA4 PA5 PA6 PA7 PB0 PB1 PB2 PB10 PB11 PH3 VDD PB12 PB13 PB14 PB15 PA8 PA9 PA10 PA11 PA12 PA13 PH2 VDD PA14 PA15 PB3 PB4 PB5 PB6 PB7 BOOT0 PB8 PB9 VSS VDD".split())}
FC[49] = "EP_VSS"
# OV2640 24-pin DVP module pinout (ESP32-S3-EYE / LyraP-CAM / Waveshare schematics agree).
# Connector pad n = module pin n (Espressif boards); check the ribbon contact side before fab.
_CAMPIN = {1: "", 2: "GND", 3: "CAM_SIOD", 4: "CAM_2V8", 5: "CAM_SIOC", 6: "CAM_RESET",
           7: "CAM_VSYNC", 8: "CAM_PWDN", 9: "CAM_HREF", 10: "CAM_1V2", 11: "CAM_2V8",
           12: "CAM_Y9", 13: "CAM_XCLK", 14: "CAM_Y8", 15: "GND", 16: "CAM_Y7", 17: "CAM_PCLK",
           18: "CAM_Y6", 19: "CAM_Y2", 20: "CAM_Y5", 21: "CAM_Y3", 22: "CAM_Y4", 23: "", 24: ""}
CAM = {str(k): v for k, v in _CAMPIN.items()}
CAM["MP"] = "GND"
