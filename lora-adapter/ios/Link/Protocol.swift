import Foundation
import CoreBluetooth

/// Link protocol v1 (see docs/protocol.md).
enum LinkUUID {
    static let service   = CBUUID(string: "4C4B0001-0D6C-4A5E-9B5D-1F2A3C4D5E6F")
    static let control   = CBUUID(string: "4C4B0002-0D6C-4A5E-9B5D-1F2A3C4D5E6F")
    static let telemetry = CBUUID(string: "4C4B0003-0D6C-4A5E-9B5D-1F2A3C4D5E6F")
    static let config    = CBUUID(string: "4C4B0004-0D6C-4A5E-9B5D-1F2A3C4D5E6F")
}

enum FlightMode: Int, CaseIterable, Identifiable {
    case angle = 0, horizon = 1, acro = 2
    var id: Int { rawValue }
    var label: String { ["Angle", "Horizon", "Acro"][rawValue] }
    var channelUs: UInt16 { [1000, 1500, 2000][rawValue] }
}

struct ControlFrame {
    var seq: UInt8 = 0
    var armed = false
    var mode: FlightMode = .angle
    var beeper = false
    /// sticks: roll, pitch, yaw in -1...1; throttle in 0...1
    var roll = 0.0, pitch = 0.0, yaw = 0.0, throttle = 0.0

    static func us(_ v: Double) -> UInt16 { UInt16(max(988, min(2012, (1500 + v * 512).rounded()))) }

    func encode() -> Data {
        var flags: UInt8 = armed ? 1 : 0
        flags |= UInt8(mode.rawValue & 3) << 1
        if beeper { flags |= 1 << 3 }
        let ch: [UInt16] = [
            Self.us(roll), Self.us(pitch), Self.us(throttle * 2 - 1), Self.us(yaw),  // AETR
            armed ? 2000 : 1000, mode.channelUs, beeper ? 2000 : 1000, 1000,
        ]
        var d = Data([1, seq, flags])
        for c in ch { d.append(UInt8(c & 0xFF)); d.append(UInt8(c >> 8)) }
        return d   // 19 bytes
    }
}

struct Telemetry {
    enum State: UInt8 { case noDrone = 0, searching, linked, lost }
    var state: State = .noDrone
    var lq = 0, upRssi = 0, upSnr = 0.0, dnRssi = 0
    var batteryV: Double? = nil
    var batteryPct: Int? = nil
    var txPowerDbm = 0
    var phoneFailsafe = false, armedEcho = false

    init() {}
    init?(_ d: Data) {
        let b = [UInt8](d)
        guard b.count >= 12, b[0] == 1 else { return nil }
        state = State(rawValue: b[1]) ?? .noDrone
        lq = Int(b[2]); upRssi = Int(Int8(bitPattern: b[3])); upSnr = Double(Int8(bitPattern: b[4])) / 4
        dnRssi = Int(Int8(bitPattern: b[5]))
        let mv10 = Int(b[6]) | Int(b[7]) << 8
        batteryV = mv10 > 0 ? Double(mv10) / 100 : nil
        batteryPct = b[8] == 255 ? nil : Int(b[8])
        txPowerDbm = Int(b[10])
        phoneFailsafe = b[11] & 1 != 0; armedEcho = b[11] & 2 != 0
    }
}
