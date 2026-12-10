import SwiftUI

/// Mode 2 layout: left stick throttle (stays put) + yaw, right stick pitch + roll.
struct ContentView: View {
    @EnvironmentObject var ble: LinkBLE
    @EnvironmentObject var c: ControlModel
    @State private var showSettings = false

    // left stick y (-1...1) <-> throttle (0...1)
    private var throttleY: Binding<Double> {
        Binding(get: { c.throttle * 2 - 1 }, set: { c.throttle = ($0 + 1) / 2 })
    }

    var body: some View {
        VStack(spacing: 8) {
            statusBar
            HStack(spacing: 24) {
                StickView(x: $c.yaw, y: throttleY, centreX: true, centreY: false, label: "throttle / yaw")
                controls.frame(width: 180)
                StickView(x: $c.roll, y: $c.pitch, label: "pitch / roll")
            }
        }
        .padding()
        .sheet(isPresented: $showSettings) { SettingsView().environmentObject(ble) }
    }

    private var statusBar: some View {
        let t = ble.telemetry
        return HStack(spacing: 16) {
            Label(statusText, systemImage: ble.isConnected ? "dot.radiowaves.left.and.right" : "antenna.radiowaves.left.and.right.slash")
            if t.state == .linked {
                Text("LQ \(t.lq)%")
                Text("RSSI \(t.upRssi) dBm")
                if let v = t.batteryV { Text(String(format: "%.1f V", v)) }
            }
            if let g = c.gamepadName { Label(g, systemImage: "gamecontroller") }
            Spacer()
            Button { showSettings = true } label: { Image(systemName: "gearshape") }
        }
        .font(.footnote.monospacedDigit())
    }

    private var statusText: String {
        switch ble.status {
        case .off: return "Bluetooth off"
        case .scanning: return "Looking for the stick"
        case .connecting(let n): return "Connecting to \(n)"
        case .connected(let n):
            switch ble.telemetry.state {
            case .linked: return "\(n): drone linked"
            case .lost: return "\(n): drone link lost"
            default: return "\(n): looking for the drone"
            }
        }
    }

    private var controls: some View {
        VStack(spacing: 12) {
            Button(action: c.toggleArm) {
                Text(c.armed ? "DISARM" : "ARM")
                    .font(.title2.bold())
                    .frame(maxWidth: .infinity, minHeight: 56)
            }
            .buttonStyle(.borderedProminent)
            .tint(c.armed ? .red : .green)
            if let why = c.armRefusedReason { Text(why).font(.caption).foregroundStyle(.orange) }
            Picker("Mode", selection: $c.mode) {
                ForEach(FlightMode.allCases) { Text($0.label).tag($0) }
            }
            .pickerStyle(.segmented)
            Toggle("Beeper", isOn: $c.beeper).font(.caption)
            Text(String(format: "Throttle %3.0f%%", c.throttle * 100)).font(.caption.monospacedDigit())
        }
    }
}

struct SettingsView: View {
    @EnvironmentObject var ble: LinkBLE
    @Environment(\.dismiss) var dismiss
    @AppStorage("bindPhrase") private var bind = "link-default"
    @AppStorage("powerDbm") private var power = 20

    var body: some View {
        NavigationStack {
            Form {
                Section("Radio link") {
                    TextField("Bind phrase (same on the drone)", text: $bind)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                    Stepper("Power \(power) dBm", value: $power, in: 2...22)
                    Button("Send to stick") { ble.configure(bindPhrase: bind, powerDbm: power) }
                        .disabled(!ble.isConnected)
                }
                Section("Stick") {
                    ForEach(ble.found, id: \.identifier) { p in
                        Button(p.name ?? p.identifier.uuidString) { ble.connect(p) }
                    }
                    Button("Scan again") { ble.scan() }
                    Button("Forget this stick", role: .destructive) { ble.disconnect() }
                }
            }
            .navigationTitle("Settings")
            .toolbar { Button("Done") { dismiss() } }
        }
    }
}
