// Receiver role (on the drone): LoRa uplink -> CRSF to the flight controller; telemetry downlink.
#ifdef ROLE_RECEIVER
#include <Preferences.h>
#include "radio.h"
#include "crsf.h"

namespace {
HardwareSerial &fc = Serial1;
lnk::Hop hop;
Preferences prefs;
char bindPhrase[17] = "link-default";
int8_t txPower = 20;

enum State { SEARCH, LINKED } state = SEARCH;
uint8_t seq = 0;                // slot we are listening in
uint32_t slotStart = 0;         // local time of that slot's start
int missed = 0;
uint8_t hist[13] = {0};         // receive bitmap of the last 100 slots
int histPos = 0;
int8_t rssi = -120, snr = 0;
crsf::Parser parser;
uint32_t lastStatsMs = 0;
bool failsafe = true;
uint8_t tuned = 0xFF; uint32_t tunedAt = 0;   // slot the radio is currently set up for

void histPush(bool ok) {
  if (ok) hist[histPos >> 3] |= 1 << (histPos & 7); else hist[histPos >> 3] &= ~(1 << (histPos & 7));
  histPos = (histPos + 1) % 100;
}
uint8_t lq() { int n = 0; for (int i = 0; i < 100; ++i) n += (hist[i >> 3] >> (i & 7)) & 1; return n; }

void listen(uint8_t s) {
  radio.standby();
  radioHop(hop.freq(s));
  g_dio1 = false;
  radio.startReceive();
}

void reply(uint8_t s) {
  uint8_t d[lnk::DOWN_LEN] = {(uint8_t)(hop.uid & 0xFF), (uint8_t)((hop.uid >> 8) & 0xFF), s,
                              (uint8_t)rssi, (uint8_t)snr, lq(),
                              (uint8_t)(parser.batt_dV & 0xFF), (uint8_t)(parser.batt_dV >> 8)};
  radio.implicitHeader(lnk::DOWN_LEN);
  radio.transmit(d, lnk::DOWN_LEN);                // same channel, right after the uplink
  radio.implicitHeader(lnk::UP_LEN);
  g_dio1 = false;                                   // that was our own TX-done interrupt
}

// returns true if a valid uplink packet for us was read
bool readUplink(uint16_t chOut[8], uint8_t &s, uint8_t &flags) {
  uint8_t p[lnk::UP_LEN];
  if (radio.readData(p, lnk::UP_LEN) != RADIOLIB_ERR_NONE) return false;
  if (p[0] != (hop.uid & 0xFF) || p[1] != ((hop.uid >> 8) & 0xFF)) return false;
  s = p[2]; flags = p[3];
  lnk::unpack10(p + 4, chOut);
  rssi = (int8_t)radio.getRSSI();
  snr = (int8_t)(radio.getSNR() * 4);
  return true;
}

void handlePacket(uint32_t rxDoneUs) {
  uint16_t c[8]; uint8_t s, flags;
  if (!readUplink(c, s, flags)) { listen(seq); return; }
  // re-time our slot clock from this packet: TX started ~0.3 ms after its slot boundary
  slotStart = rxDoneUs - lnk::UP_TOA_US - 300;
  seq = s; missed = 0; state = LINKED;
  histPush(true);
  failsafe = flags & lnk::F_FAILSAFE;
  if (!failsafe) crsf::sendChannels(fc, c);       // in failsafe: send nothing, FC failsafe takes over
  if (flags & lnk::F_TLM_NEXT) {
    reply(s);
    seq = s + 2; slotStart += 2 * lnk::SLOT_US;    // next slot carries no uplink
  } else {
    seq = s + 1; slotStart += lnk::SLOT_US;
  }
  // listen() is called at the next slot boundary in roleLoop
}
}  // namespace

void roleSetup() {
  prefs.begin("link", false);
  String b = prefs.getString("bind", bindPhrase);
  strlcpy(bindPhrase, b.c_str(), sizeof bindPhrase);
  txPower = prefs.getChar("pwr", txPower);
  hop.init(bindPhrase);
  fc.begin(crsf::BAUD, SERIAL_8N1, PIN_UART_RX, PIN_UART_TX);
  if (!radioInit(txPower)) { digitalWrite(PIN_LED_R, HIGH); while (true) delay(1000); }
  listen(0);
  Serial.printf("receiver up, bind '%s' uid %08lx\n", bindPhrase, (unsigned long)hop.uid);
}

void roleLoop() {
  while (fc.available()) parser.feed(fc.read());

  if (state == SEARCH) {
    if (g_dio1) { g_dio1 = false; uint32_t t = g_dio1_us; handlePacket(t); if (state == LINKED) return; }
    if (seq != 0) { seq = 0; listen(0); }          // park on perm[0] until the dongle comes by
  } else {
    if (g_dio1) {
      g_dio1 = false;
      handlePacket(g_dio1_us);
    } else if ((int32_t)(micros() - (slotStart + lnk::SLOT_US - 500)) >= 0) {
      // this slot passed without a packet: hop on our own clock
      histPush(false);
      if (++missed > 50) { state = SEARCH; failsafe = true; seq = 0; listen(0); return; }
      seq++; slotStart += lnk::SLOT_US;
    }
    // be on the right channel ~0.5 ms before each slot starts
    if ((tuned != seq || tunedAt != slotStart) && (int32_t)(micros() - (slotStart - 500)) >= 0) {
      listen(seq); tuned = seq; tunedAt = slotStart;
    }
  }

  if (millis() - lastStatsMs >= 100) {
    lastStatsMs = millis();
    if (state == LINKED && !failsafe) crsf::sendLinkStats(fc, rssi, lq(), snr / 4, 3, -120, 0);
  }
  digitalWrite(PIN_LED_G, state == LINKED ? HIGH : ((millis() / 250) & 1));
  digitalWrite(PIN_LED_R, failsafe);
  // let the idle task run when nothing is due for a while (packet times come from the DIO1 ISR)
  uint32_t t = micros();
  bool tunePending = (tuned != seq || tunedAt != slotStart) && (int32_t)(slotStart - 500 - t) < 1500;
  bool missNear = (int32_t)(slotStart + lnk::SLOT_US - 500 - t) < 1500;
  if (!g_dio1 && (state == SEARCH || (!tunePending && !missNear))) vTaskDelay(1);
}
#endif
