#pragma once
// Minimal CRSF (Crossfire) serial protocol, as used by ExpressLRS receivers and Betaflight/INAV.
#include <Arduino.h>

namespace crsf {
constexpr uint32_t BAUD = 420000;
constexpr uint8_t ADDR_FC = 0xC8, T_LINK = 0x14, T_RC = 0x16, T_BATT = 0x08;

uint8_t crc8(const uint8_t *p, int n);
// 8 link channels (us) -> 16 CRSF channels (ch9..16 centred)
void sendChannels(HardwareSerial &s, const uint16_t us[8]);
void sendLinkStats(HardwareSerial &s, int8_t rssi, uint8_t lq, int8_t snr, uint8_t powerIdx,
                   int8_t dlRssi, uint8_t dlLq);

// Incremental parser for frames coming back from the FC (battery telemetry).
struct Parser {
  uint8_t buf[64]; int n = 0;
  uint16_t batt_dV = 0; uint8_t batt_pct = 255; bool have_batt = false;
  void feed(uint8_t c);
};
}  // namespace crsf
