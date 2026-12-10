# Link control protocol v1

Three hops: **iPhone --BLE--> dongle --LoRa 915 MHz--> drone receiver --CRSF UART--> flight controller**.
The dongle and the receiver are the same board (`lora_adapter`) with different firmware roles.

## 1. Phone to dongle (Bluetooth LE GATT)

Service `4C4B0001-0D6C-4A5E-9B5D-1F2A3C4D5E6F` (advertised; device name `Link-XXXX`).

| Characteristic | UUID | Props | Content |
|---|---|---|---|
| control   | `4C4B0002-0D6C-4A5E-9B5D-1F2A3C4D5E6F` | write without response | `ControlFrame`, 19 bytes, sent every 20 ms (50 Hz) |
| telemetry | `4C4B0003-0D6C-4A5E-9B5D-1F2A3C4D5E6F` | notify | `TelemetryFrame`, 12 bytes, 5 Hz |
| config    | `4C4B0004-0D6C-4A5E-9B5D-1F2A3C4D5E6F` | read, write | `ConfigFrame` (bind phrase, power, rate) |

All multi-byte fields are little-endian.

### ControlFrame (19 bytes, fits the default 20-byte ATT payload)
| Byte | Field | Notes |
|---|---|---|
| 0 | version = 1 | frames with another version are dropped |
| 1 | seq | +1 per frame; the dongle uses it only to spot stale/duplicate frames |
| 2 | flags | bit0 ARM, bits1-2 MODE (0 angle, 1 horizon, 2 acro), bit3 BEEPER, bit4 RTH/aux, bits5-7 0 |
| 3..18 | ch[8], uint16 | microseconds 988..2012; ch1 roll, ch2 pitch, ch3 throttle, ch4 yaw (AETR, Betaflight default), ch5 arm, ch6 mode, ch7 beeper, ch8 aux |

The app fills ch5..ch8 from the flags (ARM = 2000 / disarm = 1000, mode = 1000/1500/2000) so the
flight controller sees ordinary AUX switches. **Arming and all arming checks stay in the flight
controller** (Betaflight/INAV refuses to arm with throttle up, in a bad angle, etc.). The app also only
lets you arm with throttle at the bottom.

### TelemetryFrame (12 bytes)
| Byte | Field |
|---|---|
| 0 | version = 1 |
| 1 | state: 0 no drone, 1 searching, 2 linked, 3 link lost (failsafe) |
| 2 | uplink LQ % (packets the drone received, last 100 slots) |
| 3 | int8 uplink RSSI dBm (measured at drone) |
| 4 | int8 uplink SNR dB*4 |
| 5 | int8 downlink RSSI dBm (measured at dongle) |
| 6..7 | drone battery mV/10 (from FC telemetry, 0 = unknown) |
| 8 | battery % (255 unknown) |
| 9 | flight mode echo from FC (0 = unknown) |
| 10 | tx power dBm |
| 11 | flags: bit0 phone failsafe active, bit1 armed echo |

### ConfigFrame (variable)
`[0]=version 1, [1]=tx power dBm (2..22), [2]=rate (0 = 100 Hz), [3..]=bind phrase UTF-8 (max 16)`.
Both ends must have the same bind phrase. Stored in NVS. A new bind phrase takes effect at once.

## 2. Dongle to drone (LoRa air link)

| Item | Value |
|---|---|
| Band | US 902-928 MHz, FCC 15.247 frequency hopping |
| Channels | 40, 903.0 + 0.6 * i MHz (i = 0..39) |
| Modulation | LoRa SF6, BW 500 kHz, CR 4/5, implicit header, CRC on, preamble 8, sync word 0x12 |
| Power | up to 22 dBm conducted (FCC limit for 25-49 hop channels is 0.25 W = 24 dBm) |
| Slot | 10 ms (100 Hz); one hop per slot |
| Dwell | each channel 1/40 of slots: about 25 x 5.8 ms = 0.15 s per 10 s (limit 0.4 s) |

Hop sequence: a pseudo-random permutation of the 40 channels seeded by `uid = FNV-1a32(bind phrase)`;
the slot counter (seq) picks the channel: `chan = perm[seq % 40]`.

### Uplink packet (14 bytes, time on air about 5.8 ms)
| Byte | Field |
|---|---|
| 0..1 | uid low 16 bits (packets with another uid are ignored) |
| 2 | seq (slot counter, 8 bits) |
| 3 | flags: bit0 TLM_NEXT (drone replies in this slot), bit1 FAILSAFE (phone link lost) |
| 4..13 | 8 channels x 10 bits packed LSB-first (value = (us - 988) * 1023 / 1024) |

### Downlink packet (8 bytes), every 8th slot
`[uid lo, uid hi, seq, rssi int8, snr int8, lq %, batt mV/10 lo, batt mV/10 hi]`.
When the dongle sends a packet with TLM_NEXT it stays on that channel and listens; the drone answers
right after it receives the packet; the next uplink goes one slot later (that slot carries no uplink).
Effective uplink rate is 87.5 Hz.

### Receiver sync
* Searching: sit on `perm[0]`'s channel until a valid packet arrives (at most 0.4 s), then follow.
* Linked: after each packet, hop to the next slot's channel; if a slot is missed, keep hopping on the
  local 10 ms timer. After 50 missed slots (0.5 s): link lost, back to searching.

## 3. Drone receiver to flight controller (CRSF)

UART at 420000 baud, 8N1, non-inverted, on pads P3 (TX, to FC RX) / P4 (RX, from FC TX); 5 V on P1/P2.
Frames: `0xC8, len, type, payload, crc8(poly 0xD5 over type+payload)`.
* `0x16` RC channels packed, 16 x 11 bit (ch1..8 from the link, ch9..16 = 992 = centre). CRSF value =
  (us - 1500) * 8 / 5 + 992.
* `0x14` link statistics every 100 ms (uplink RSSI, LQ, SNR, power) so the FC/OSD can show RSSI.
* From the FC: `0x08` battery sensor frames are parsed and sent down in the downlink packet.

Betaflight: Ports -> the UART -> Serial RX; Receiver -> Serial (via UART), provider CRSF.

## 4. Failsafe

| Event | What happens |
|---|---|
| App stops sending (backgrounded, crash, BLE drop) | dongle waits 300 ms, then sends FAILSAFE-flagged packets |
| Receiver gets FAILSAFE flag, or no valid packet for 0.5 s | receiver **stops sending CRSF channel frames** |
| FC sees no CRSF frames | Betaflight/INAV RX-loss failsafe (stage 1 hold, stage 2 drop or land / GPS rescue, as you configure it in the FC) |

The receiver never invents stick values. Configure the FC failsafe before the first flight.
