#pragma once
// Air-link definitions shared by dongle and receiver. See docs/protocol.md.
#include <Arduino.h>

namespace lnk {

constexpr int      NCH       = 40;          // FCC 15.247: >= 25 channels for >= 250 kHz BW
constexpr float    F0_MHZ    = 903.0f;
constexpr float    STEP_MHZ  = 0.6f;
constexpr uint32_t SLOT_US   = 10000;       // 100 Hz
constexpr uint8_t  UP_LEN    = 14;
constexpr uint8_t  DOWN_LEN  = 8;
constexpr uint8_t  TLM_EVERY = 8;           // one downlink slot in 8
constexpr uint32_t UP_TOA_US = 5800;        // SF6/BW500/CR4-5, 14 bytes, preamble 8
constexpr uint8_t  F_TLM_NEXT = 0x01;
constexpr uint8_t  F_FAILSAFE = 0x02;
constexpr int      NCHAN_RC  = 8;

struct Hop {
  uint32_t uid = 0;
  uint8_t perm[NCH];
  void init(const char *phrase) {
    uint32_t h = 2166136261u;                       // FNV-1a 32
    for (const char *p = phrase; *p; ++p) { h ^= (uint8_t)*p; h *= 16777619u; }
    uid = h ? h : 1;
    for (int i = 0; i < NCH; ++i) perm[i] = i;
    uint32_t x = uid;                                // xorshift32 Fisher-Yates
    for (int i = NCH - 1; i > 0; --i) {
      x ^= x << 13; x ^= x >> 17; x ^= x << 5;
      int j = x % (i + 1);
      uint8_t t = perm[i]; perm[i] = perm[j]; perm[j] = t;
    }
  }
  float freq(uint8_t seq) const { return F0_MHZ + STEP_MHZ * perm[seq % NCH]; }
};

// 8 channels in microseconds (988..2012) <-> 10 bit values packed LSB-first into 10 bytes
inline void pack10(const uint16_t us[NCHAN_RC], uint8_t out[10]) {
  memset(out, 0, 10);
  for (int i = 0; i < NCHAN_RC; ++i) {
    int v = constrain((int)us[i], 988, 2012) - 988;          // 0..1024
    uint32_t q = (uint32_t)v * 1023 / 1024;                    // 0..1023
    int bit = i * 10;
    for (int b = 0; b < 10; ++b, ++bit)
      if (q & (1u << b)) out[bit >> 3] |= 1 << (bit & 7);
  }
}
inline void unpack10(const uint8_t in[10], uint16_t us[NCHAN_RC]) {
  for (int i = 0; i < NCHAN_RC; ++i) {
    uint32_t q = 0; int bit = i * 10;
    for (int b = 0; b < 10; ++b, ++bit)
      if (in[bit >> 3] & (1 << (bit & 7))) q |= 1u << b;
    us[i] = 988 + (q * 1024 + 511) / 1023;
  }
}

}  // namespace lnk
