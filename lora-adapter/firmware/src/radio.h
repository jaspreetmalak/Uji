#pragma once
#include <RadioLib.h>
#include <SPI.h>
#include "board.h"
#include "link.h"

extern SX1262 radio;
extern volatile bool g_dio1;
extern volatile uint32_t g_dio1_us;

// Set up the SX1262 for the link: LoRa SF6/BW500/CR4-5, implicit header, CRC on.
bool radioInit(int8_t powerDbm);
// Hop without re-running image calibration (it was done for 902-928 MHz at start-up).
inline void radioHop(float mhz) { radio.setFrequency(mhz, true); }
