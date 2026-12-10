// Dongle role: phone (BLE) -> LoRa uplink at 100 Hz; downlink telemetry -> phone.
#ifdef ROLE_DONGLE
#include <NimBLEDevice.h>
#include <Preferences.h>
#include "radio.h"

namespace {
const char *SVC  = "4C4B0001-0D6C-4A5E-9B5D-1F2A3C4D5E6F";
const char *CTRL = "4C4B0002-0D6C-4A5E-9B5D-1F2A3C4D5E6F";
const char *TLM  = "4C4B0003-0D6C-4A5E-9B5D-1F2A3C4D5E6F";
const char *CFG  = "4C4B0004-0D6C-4A5E-9B5D-1F2A3C4D5E6F";
constexpr uint32_t PHONE_TIMEOUT_MS = 300;

lnk::Hop hop;
Preferences prefs;
char bindPhrase[17] = "link-default";
int8_t txPower = 20;
NimBLECharacteristic *tlmChar = nullptr;
volatile bool connected = false;

portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
uint16_t ch[8] = {1500, 1500, 988, 1500, 1000, 1000, 1000, 1000};   // throttle low, disarmed
volatile uint32_t lastCtrlMs = 0;
volatile bool armedEcho = false;

// downlink telemetry
int8_t upRssi = 0, upSnr = 0, dnRssi = 0; uint8_t upLq = 0; uint16_t batt_dV = 0;
uint8_t battPct = 255; uint32_t lastDownMs = 0;

void applyConfig(const uint8_t *d, size_t n, bool save) {
  if (n < 3 || d[0] != 1) return;
  txPower = constrain((int)d[1], 2, 22);
  size_t m = min(n - 3, sizeof(bindPhrase) - 1);
  if (m) { memcpy(bindPhrase, d + 3, m); bindPhrase[m] = 0; }
  hop.init(bindPhrase);
  radio.setOutputPower(txPower);
  if (save) { prefs.putString("bind", bindPhrase); prefs.putChar("pwr", txPower); }
}

class CtrlCB : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic *c, NimBLEConnInfo &) override {
    NimBLEAttValue v = c->getValue();
    const uint8_t *d = v.data();
    if (v.length() != 19 || d[0] != 1) return;
    portENTER_CRITICAL(&mux);
    for (int i = 0; i < 8; ++i) ch[i] = d[3 + 2 * i] | (d[4 + 2 * i] << 8);
    armedEcho = d[2] & 1;
    lastCtrlMs = millis();
    portEXIT_CRITICAL(&mux);
  }
};
class CfgCB : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic *c, NimBLEConnInfo &) override {
    NimBLEAttValue v = c->getValue();
    applyConfig(v.data(), v.length(), true);
  }
  void onRead(NimBLECharacteristic *c, NimBLEConnInfo &) override {
    uint8_t b[20] = {1, (uint8_t)txPower, 0};
    size_t m = strlen(bindPhrase);
    memcpy(b + 3, bindPhrase, m);
    c->setValue(b, 3 + m);
  }
};
class SrvCB : public NimBLEServerCallbacks {
  void onConnect(NimBLEServer *s, NimBLEConnInfo &info) override {
    connected = true;
    s->updateConnParams(info.getConnHandle(), 12, 12, 0, 200);   // 15 ms, iOS minimum
  }
  void onDisconnect(NimBLEServer *, NimBLEConnInfo &, int) override {
    connected = false;
    NimBLEDevice::startAdvertising();
  }
};

void bleInit() {
  char name[16];
  uint64_t mac = ESP.getEfuseMac();
  snprintf(name, sizeof name, "Link-%04X", (unsigned)(mac >> 32) & 0xFFFF);
  NimBLEDevice::init(name);
  NimBLEServer *srv = NimBLEDevice::createServer();
  srv->setCallbacks(new SrvCB());
  NimBLEService *svc = srv->createService(SVC);
  svc->createCharacteristic(CTRL, NIMBLE_PROPERTY::WRITE_NR)->setCallbacks(new CtrlCB());
  tlmChar = svc->createCharacteristic(TLM, NIMBLE_PROPERTY::NOTIFY);
  svc->createCharacteristic(CFG, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::WRITE)->setCallbacks(new CfgCB());
  svc->start();
  NimBLEAdvertising *adv = NimBLEDevice::getAdvertising();
  adv->addServiceUUID(SVC);
  adv->setName(name);
  adv->enableScanResponse(true);
  adv->start();
}

void sendTelemetry(bool phoneFs) {
  if (!connected || !tlmChar) return;
  uint32_t age = millis() - lastDownMs;
  uint8_t state = lastDownMs == 0 ? 1 : (age < 1000 ? 2 : 3);
  uint8_t t[12] = {1, state, upLq, (uint8_t)upRssi, (uint8_t)upSnr, (uint8_t)dnRssi,
                   (uint8_t)((batt_dV * 10) & 0xFF), (uint8_t)((batt_dV * 10) >> 8), battPct, 0,
                   (uint8_t)txPower, (uint8_t)((phoneFs ? 1 : 0) | (armedEcho ? 2 : 0))};
  tlmChar->setValue(t, sizeof t);
  tlmChar->notify();
}
}  // namespace

void roleSetup() {
  prefs.begin("link", false);
  String b = prefs.getString("bind", bindPhrase);
  strlcpy(bindPhrase, b.c_str(), sizeof bindPhrase);
  txPower = prefs.getChar("pwr", txPower);
  hop.init(bindPhrase);
  if (!radioInit(txPower)) { digitalWrite(PIN_LED_R, HIGH); while (true) delay(1000); }
  bleInit();
  Serial.printf("dongle up, bind '%s' uid %08lx\n", bindPhrase, (unsigned long)hop.uid);
}

void roleLoop() {
  static uint32_t next = micros();
  static uint8_t seq = 0;
  static bool listening = false;
  static uint32_t lastTlmMs = 0;

  // wait for the slot boundary; sleep while it is far so the idle task (and its watchdog) can run
  while ((int32_t)(next - micros()) > 1500) vTaskDelay(1);
  while ((int32_t)(micros() - next) < 0) {}
  next += lnk::SLOT_US;

  if (listening) {                                 // downlink slot: no uplink, read the reply
    listening = false;
    if (g_dio1) {
      g_dio1 = false;
      uint8_t d[lnk::DOWN_LEN];
      if (radio.readData(d, lnk::DOWN_LEN) == RADIOLIB_ERR_NONE &&
          d[0] == (hop.uid & 0xFF) && d[1] == ((hop.uid >> 8) & 0xFF)) {
        upRssi = (int8_t)d[3]; upSnr = (int8_t)d[4]; upLq = d[5];
        batt_dV = d[6] | (d[7] << 8);
        dnRssi = (int8_t)radio.getRSSI();
        lastDownMs = millis();
      }
    }
    radio.standby();
    radio.implicitHeader(lnk::UP_LEN);
    seq++;
    return;
  }

  uint16_t c[8]; uint32_t last;
  portENTER_CRITICAL(&mux);
  memcpy(c, ch, sizeof c); last = lastCtrlMs;
  portEXIT_CRITICAL(&mux);
  bool phoneFs = !connected || (millis() - last) > PHONE_TIMEOUT_MS;
  bool tlmNext = (seq % lnk::TLM_EVERY) == lnk::TLM_EVERY - 2;

  uint8_t p[lnk::UP_LEN];
  p[0] = hop.uid & 0xFF; p[1] = (hop.uid >> 8) & 0xFF; p[2] = seq;
  p[3] = (tlmNext ? lnk::F_TLM_NEXT : 0) | (phoneFs ? lnk::F_FAILSAFE : 0);
  lnk::pack10(c, p + 4);
  radioHop(hop.freq(seq));
  radio.transmit(p, lnk::UP_LEN);                  // blocking, ~6 ms
  if (tlmNext) {                                   // stay on this channel for the reply
    radio.implicitHeader(lnk::DOWN_LEN);
    g_dio1 = false;
    radio.startReceive();
    listening = true;
  }
  seq++;

  digitalWrite(PIN_LED_G, (millis() - lastDownMs) < 1000 ? HIGH : ((millis() / 250) & 1));
  digitalWrite(PIN_LED_R, phoneFs);
  if (millis() - lastTlmMs >= 200) { lastTlmMs = millis(); sendTelemetry(phoneFs); }
}
#endif
