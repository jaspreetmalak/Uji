#include "crsf.h"

namespace crsf {

uint8_t crc8(const uint8_t *p, int n) {
  uint8_t c = 0;
  while (n--) {
    c ^= *p++;
    for (int i = 0; i < 8; ++i) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0xD5) : (uint8_t)(c << 1);
  }
  return c;
}

static void frame(HardwareSerial &s, uint8_t type, const uint8_t *pl, uint8_t n) {
  uint8_t f[64];
  f[0] = ADDR_FC; f[1] = n + 2; f[2] = type;
  memcpy(f + 3, pl, n);
  f[3 + n] = crc8(f + 2, n + 1);
  s.write(f, n + 4);
}

void sendChannels(HardwareSerial &s, const uint16_t us[8]) {
  uint16_t ch[16];
  for (int i = 0; i < 16; ++i) {
    int v = i < 8 ? ((int)us[i] - 1500) * 8 / 5 + 992 : 992;   // 988..2012 us -> 172..1811
    ch[i] = constrain(v, 172, 1811);
  }
  uint8_t pl[22] = {0};
  int bit = 0;
  for (int i = 0; i < 16; ++i)
    for (int b = 0; b < 11; ++b, ++bit)
      if (ch[i] & (1 << b)) pl[bit >> 3] |= 1 << (bit & 7);
  frame(s, T_RC, pl, 22);
}

void sendLinkStats(HardwareSerial &s, int8_t rssi, uint8_t lq, int8_t snr, uint8_t powerIdx,
                   int8_t dlRssi, uint8_t dlLq) {
  uint8_t pl[10] = {(uint8_t)(-rssi), (uint8_t)(-rssi), lq, (uint8_t)snr, 0, 4, powerIdx,
                    (uint8_t)(-dlRssi), dlLq, 0};
  frame(s, T_LINK, pl, 10);
}

void Parser::feed(uint8_t c) {
  if (n == 0 && c != ADDR_FC && c != 0xEA && c != 0xEC && c != 0xEE) return;   // sync byte
  buf[n++] = c;
  if (n == 2 && (buf[1] < 2 || buf[1] > 62)) { n = 0; return; }
  if (n >= 2 && n == buf[1] + 2) {
    if (crc8(buf + 2, buf[1] - 1) == buf[n - 1] && buf[2] == T_BATT && buf[1] >= 10) {
      batt_dV = (buf[3] << 8) | buf[4];          // big-endian, 0.1 V
      batt_pct = buf[10];
      have_batt = true;
    }
    n = 0;
  }
  if (n >= (int)sizeof(buf)) n = 0;
}

}  // namespace crsf
