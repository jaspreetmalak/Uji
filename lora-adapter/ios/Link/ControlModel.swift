import Foundation
import Combine
import GameController

/// Holds the stick state and sends a ControlFrame to the stick every 20 ms (50 Hz).
/// Arming: only with throttle at the bottom; the flight controller still runs its own arming checks.
@MainActor
final class ControlModel: ObservableObject {
    @Published var roll = 0.0, pitch = 0.0, yaw = 0.0
    @Published var throttle = 0.0
    @Published private(set) var armed = false
    @Published var mode: FlightMode = .angle
    @Published var beeper = false
    @Published private(set) var gamepadName: String?
    @Published private(set) var armRefusedReason: String?

    private weak var ble: LinkBLE?
    private var timer: Timer?
    private var seq: UInt8 = 0
    private var bag = Set<AnyCancellable>()

    func attach(_ ble: LinkBLE) {
        self.ble = ble
        timer?.invalidate()
        let t = Timer(timeInterval: 0.02, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated { self?.tick() }
        }
        RunLoop.main.add(t, forMode: .common)      // keeps firing while a stick is being dragged
        timer = t
        ble.$status.sink { [weak self] s in
            if case .connected = s {} else { self?.disarm() }   // lost the stick: disarm in the app
        }.store(in: &bag)
        watchGamepads()
    }

    func toggleArm() { armed ? disarm() : arm() }

    func arm() {
        guard ble?.isConnected == true else { armRefusedReason = "Not connected to the stick"; return }
        guard ble?.telemetry.state == .linked else { armRefusedReason = "No link to the drone"; return }
        guard throttle < 0.05 else { armRefusedReason = "Throttle must be at the bottom"; return }
        armRefusedReason = nil
        armed = true
    }

    func disarm() { armed = false }

    private func tick() {
        readGamepad()
        var f = ControlFrame()
        f.seq = seq; seq &+= 1
        f.armed = armed; f.mode = mode; f.beeper = beeper
        f.roll = roll; f.pitch = pitch; f.yaw = yaw; f.throttle = throttle
        ble?.send(f.encode())
    }

    // MARK: game controllers (Xbox, PlayStation, MFi): no MFi licence needed on our side
    // Mapping: left stick X = yaw, right stick = roll/pitch, right trigger = throttle,
    // Menu = arm/disarm toggle, B/Circle = disarm, Y/Triangle = next flight mode.
    private func watchGamepads() {
        NotificationCenter.default.publisher(for: .GCControllerDidConnect)
            .merge(with: NotificationCenter.default.publisher(for: .GCControllerDidDisconnect))
            .receive(on: RunLoop.main)
            .sink { [weak self] _ in self?.setupGamepad() }
            .store(in: &bag)
        GCController.startWirelessControllerDiscovery {}
        setupGamepad()
    }

    private func setupGamepad() {
        guard let pad = GCController.controllers().first(where: { $0.extendedGamepad != nil }),
              let g = pad.extendedGamepad else { gamepadName = nil; return }
        gamepadName = pad.vendorName ?? "Gamepad"
        g.buttonMenu.pressedChangedHandler = { [weak self] _, _, pressed in
            if pressed { MainActor.assumeIsolated { self?.toggleArm() } }
        }
        g.buttonB.pressedChangedHandler = { [weak self] _, _, pressed in
            if pressed { MainActor.assumeIsolated { self?.disarm() } }
        }
        g.buttonY.pressedChangedHandler = { [weak self] _, _, pressed in
            guard pressed else { return }
            MainActor.assumeIsolated {
                guard let self else { return }
                self.mode = FlightMode(rawValue: (self.mode.rawValue + 1) % FlightMode.allCases.count) ?? .angle
            }
        }
    }

    private func readGamepad() {
        guard gamepadName != nil, let g = GCController.controllers().first?.extendedGamepad else { return }
        yaw = Double(g.leftThumbstick.xAxis.value)
        roll = Double(g.rightThumbstick.xAxis.value)
        pitch = Double(g.rightThumbstick.yAxis.value)
        throttle = Double(g.rightTrigger.value)
    }
}
