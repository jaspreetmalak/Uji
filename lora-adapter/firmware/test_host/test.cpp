// Host test of the pure parts: hop permutation, 10-bit packing, CRSF CRC/channel scaling.
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <algorithm>
#include "../src/link.h"
static uint8_t crc8(const uint8_t *p, int n) { uint8_t c = 0; while (n--) { c ^= *p++; for (int i = 0; i < 8; ++i) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0xD5) : (uint8_t)(c << 1);} return c; }
int main() {
  lnk::Hop h; h.init("link-default");
  int seen[40] = {0}; for (int i = 0; i < 40; ++i) seen[h.perm[i]]++;
  for (int i = 0; i < 40; ++i) if (seen[i] != 1) { printf("perm bad\n"); return 1; }
  printf("uid %08x first chans %.1f %.1f %.1f max %.1f\n", h.uid, h.freq(0), h.freq(1), h.freq(2), lnk::F0_MHZ + 39 * lnk::STEP_MHZ);
  int worst = 0;
  for (int v = 988; v <= 2012; ++v) {
    uint16_t a[8], b[8]; for (int i = 0; i < 8; ++i) a[i] = (uint16_t)(988 + (v - 988 + i * 97) % 1025);
    uint8_t p[10]; lnk::pack10(a, p); lnk::unpack10(p, b);
    for (int i = 0; i < 8; ++i) worst = std::max(worst, abs((int)a[i] - (int)b[i]));
  }
  printf("pack10 worst error %d us\n", worst);
  // CRSF CRC known vector: ELRS/Betaflight use poly 0xD5; crc of {0x16} then zeros
  uint8_t t[] = {0x16, 0x00}; printf("crc8 test %02x\n", crc8(t, 2));
  for (int us : {988, 1000, 1500, 2000, 2012}) printf("us %d -> crsf %d\n", us, (us - 1500) * 8 / 5 + 992);
  return worst > 1;
}
