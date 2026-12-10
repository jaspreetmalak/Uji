import SwiftUI

@main
struct LinkApp: App {
    @StateObject private var ble = LinkBLE()
    @StateObject private var control = ControlModel()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(ble)
                .environmentObject(control)
                .onAppear { control.attach(ble) }
                .onChange(of: phase) { _, p in
                    // iOS stops the app in the background; disarm now, the dongle's 300 ms failsafe covers the rest
                    if p != .active { control.disarm() }
                }
        }
    }
}
