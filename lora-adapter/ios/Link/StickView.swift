import SwiftUI

/// A virtual stick. x/y are -1...1 (y up = +1). Springs back to centre on release, except on
/// axes marked as not centring (the throttle axis), which stay where you leave them.
struct StickView: View {
    @Binding var x: Double
    @Binding var y: Double
    var centreX = true
    var centreY = true
    var label: String = ""

    @State private var dragging = false

    var body: some View {
        GeometryReader { geo in
            let size = min(geo.size.width, geo.size.height)
            let r = size / 2
            let knob = size * 0.28
            ZStack {
                Circle().fill(.thinMaterial)
                Circle().stroke(.secondary.opacity(0.4), lineWidth: 1)
                Path { p in
                    p.move(to: CGPoint(x: r, y: 0)); p.addLine(to: CGPoint(x: r, y: size))
                    p.move(to: CGPoint(x: 0, y: r)); p.addLine(to: CGPoint(x: size, y: r))
                }.stroke(.secondary.opacity(0.25), lineWidth: 1)
                Circle()
                    .fill(dragging ? Color.accentColor : Color.accentColor.opacity(0.7))
                    .frame(width: knob, height: knob)
                    .position(x: r + x * (r - knob / 2), y: r - y * (r - knob / 2))
                Text(label).font(.caption2).foregroundStyle(.secondary).position(x: r, y: size - 12)
            }
            .frame(width: size, height: size)
            .contentShape(Circle())
            .gesture(
                DragGesture(minimumDistance: 0)
                    .onChanged { v in
                        dragging = true
                        x = max(-1, min(1, (v.location.x - r) / (r - knob / 2)))
                        y = max(-1, min(1, (r - v.location.y) / (r - knob / 2)))
                    }
                    .onEnded { _ in
                        dragging = false
                        if centreX { x = 0 }
                        if centreY { y = 0 }
                    }
            )
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }
}
