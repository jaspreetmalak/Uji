#pragma once
// lora_adapter pin map (see scripts/design.py)
#define PIN_LED_G    0    // IO0, active high
#define PIN_LED_R    1    // IO1, active high
#define PIN_UART_TX  4    // IO4 -> pad P3 (to FC RX)
#define PIN_UART_RX  5    // IO5 <- pad P4 (from FC TX)
#define PIN_BOOT     9    // IO9 strap, TP1
#define PIN_LORA_NRST 16  // IO16 (U0TXD: ROM boot log toggles it at reset, harmless)
#define PIN_LORA_DIO1 17
#define PIN_LORA_RXEN 18  // E22 RXEN; TXEN is driven by SX1262 DIO2 on the board
#define PIN_LORA_NSS  19
#define PIN_LORA_SCK  20
#define PIN_LORA_MOSI 21
#define PIN_LORA_MISO 22
#define PIN_LORA_BUSY 23

// E22-900M22S: SX1262 with a TCXO powered from DIO3. Ebyte/Meshtastic use 1.8 V; check the
// module manual before the first power-up (RadioLib returns an error if the TCXO does not start).
#define LORA_TCXO_V  1.8f
