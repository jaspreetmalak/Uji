import Foundation
import CoreBluetooth

/// Finds the Link stick over Bluetooth LE, keeps the connection, sends control frames and
/// publishes telemetry. Core Bluetooth needs no MFi licence.
@MainActor
final class LinkBLE: NSObject, ObservableObject {
    enum Status: Equatable { case off, scanning, connecting(String), connected(String) }

    @Published private(set) var status: Status = .off
    @Published private(set) var telemetry = Telemetry()
    @Published private(set) var found: [CBPeripheral] = []

    private var central: CBCentralManager!
    private var peripheral: CBPeripheral?
    private var controlChar: CBCharacteristic?
    private var configChar: CBCharacteristic?
    private var autoConnectID: UUID? = UserDefaults.standard.string(forKey: "linkID").flatMap(UUID.init)

    var isConnected: Bool { if case .connected = status { return controlChar != nil }; return false }

    override init() {
        super.init()
        central = CBCentralManager(delegate: self, queue: .main)
    }

    func scan() {
        guard central.state == .poweredOn else { return }
        found = []
        status = .scanning
        central.scanForPeripherals(withServices: [LinkUUID.service])
    }

    func connect(_ p: CBPeripheral) {
        central.stopScan()
        peripheral = p
        p.delegate = self
        status = .connecting(p.name ?? "Link")
        central.connect(p)
    }

    func disconnect() {
        if let p = peripheral { central.cancelPeripheralConnection(p) }
        autoConnectID = nil
        UserDefaults.standard.removeObject(forKey: "linkID")
    }

    /// Fire-and-forget control frame (write without response). Drops the frame if the
    /// Bluetooth queue is full rather than letting stale sticks pile up.
    func send(_ frame: Data) {
        guard let p = peripheral, let c = controlChar, p.canSendWriteWithoutResponse else { return }
        p.writeValue(frame, for: c, type: .withoutResponse)
    }

    /// Bind phrase and power (both ends must use the same phrase).
    func configure(bindPhrase: String, powerDbm: Int) {
        guard let p = peripheral, let c = configChar else { return }
        var d = Data([1, UInt8(max(2, min(22, powerDbm))), 0])
        d.append(contentsOf: Array(bindPhrase.utf8.prefix(16)))
        p.writeValue(d, for: c, type: .withResponse)
    }
}

extension LinkBLE: CBCentralManagerDelegate {
    nonisolated func centralManagerDidUpdateState(_ c: CBCentralManager) {
        MainActor.assumeIsolated {
            if c.state == .poweredOn { scan() } else { status = .off }
        }
    }

    nonisolated func centralManager(_ c: CBCentralManager, didDiscover p: CBPeripheral,
                                    advertisementData: [String: Any], rssi: NSNumber) {
        MainActor.assumeIsolated {
            if !found.contains(where: { $0.identifier == p.identifier }) { found.append(p) }
            if p.identifier == autoConnectID || found.count == 1 && autoConnectID == nil { connect(p) }
        }
    }

    nonisolated func centralManager(_ c: CBCentralManager, didConnect p: CBPeripheral) {
        MainActor.assumeIsolated {
            status = .connected(p.name ?? "Link")
            autoConnectID = p.identifier
            UserDefaults.standard.set(p.identifier.uuidString, forKey: "linkID")
            p.discoverServices([LinkUUID.service])
        }
    }

    nonisolated func centralManager(_ c: CBCentralManager, didDisconnectPeripheral p: CBPeripheral, error: Error?) {
        MainActor.assumeIsolated {
            controlChar = nil; configChar = nil
            telemetry = Telemetry()
            if autoConnectID != nil { status = .connecting(p.name ?? "Link"); c.connect(p) } else { scan() }
        }
    }

    nonisolated func centralManager(_ c: CBCentralManager, didFailToConnect p: CBPeripheral, error: Error?) {
        MainActor.assumeIsolated { scan() }
    }
}

extension LinkBLE: CBPeripheralDelegate {
    nonisolated func peripheral(_ p: CBPeripheral, didDiscoverServices error: Error?) {
        MainActor.assumeIsolated {
            for s in p.services ?? [] where s.uuid == LinkUUID.service {
                p.discoverCharacteristics([LinkUUID.control, LinkUUID.telemetry, LinkUUID.config], for: s)
            }
        }
    }

    nonisolated func peripheral(_ p: CBPeripheral, didDiscoverCharacteristicsFor s: CBService, error: Error?) {
        MainActor.assumeIsolated {
            for ch in s.characteristics ?? [] {
                switch ch.uuid {
                case LinkUUID.control: controlChar = ch
                case LinkUUID.config: configChar = ch
                case LinkUUID.telemetry: p.setNotifyValue(true, for: ch)
                default: break
                }
            }
            objectWillChange.send()
        }
    }

    nonisolated func peripheral(_ p: CBPeripheral, didUpdateValueFor ch: CBCharacteristic, error: Error?) {
        MainActor.assumeIsolated {
            if ch.uuid == LinkUUID.telemetry, let v = ch.value, let t = Telemetry(v) { telemetry = t }
        }
    }
}
