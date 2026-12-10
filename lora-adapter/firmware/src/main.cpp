// Link firmware entry point. The role (dongle or receiver) is chosen at build time, see platformio.ini.
#include <Arduino.h>
#include "board.h"

void roleSetup();
void roleLoop();

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED_G, OUTPUT);
  pinMode(PIN_LED_R, OUTPUT);
  roleSetup();
}

void loop() { roleLoop(); }
