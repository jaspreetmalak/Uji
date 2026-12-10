#include "radio.h"

SX1262 radio = new Module(PIN_LORA_NSS, PIN_LORA_DIO1, PIN_LORA_NRST, PIN_LORA_BUSY);
volatile bool g_dio1 = false;
volatile uint32_t g_dio1_us = 0;

static void IRAM_ATTR onDio1() { g_dio1_us = micros(); g_dio1 = true; }

bool radioInit(int8_t powerDbm) {
  SPI.begin(PIN_LORA_SCK, PIN_LORA_MISO, PIN_LORA_MOSI, PIN_LORA_NSS);
  int st = radio.begin(lnk::F0_MHZ, 500.0, 6, 5, RADIOLIB_SX126X_SYNC_WORD_PRIVATE, powerDbm, 8,
                       LORA_TCXO_V, false);
  if (st != RADIOLIB_ERR_NONE) { Serial.printf("radio.begin failed %d\n", st); return false; }
  radio.setDio2AsRfSwitch(true);                       // DIO2 -> E22 TXEN
  radio.setRfSwitchPins(PIN_LORA_RXEN, RADIOLIB_NC);   // MCU drives RXEN while receiving
  radio.calibrateImage(902.0, 928.0);
  radio.setCRC(2);
  radio.implicitHeader(lnk::UP_LEN);
  radio.setCurrentLimit(140.0);
  radio.setDio1Action(onDio1);
  return true;
}
