import ActivityKit
import SwiftUI
import WidgetKit

struct TimerWidget: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: StormTimer.self) { c in
            TimerView(timer: c.attributes, end: c.state.end, over: c.isStale)
                .activityBackgroundTint(Color(red: 0.039, green: 0.106, blue: 0.188)).activitySystemActionForegroundColor(.white)
        } dynamicIsland: { c in
            DynamicIsland {
                DynamicIslandExpandedRegion(.bottom) { TimerView(timer: c.attributes, end: c.state.end, over: c.isStale) }
            } compactLeading: {
                Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.yellow)
            } compactTrailing: {
                count(c).frame(width: 56)
            } minimal: {
                Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(.yellow)
            }
        }
    }

    private func count(_ c: ActivityViewContext<StormTimer>) -> some View {
        Group {
            if c.isStale { Text("Over") } else { Text(timerInterval: c.attributes.start...max(c.state.end, c.attributes.start), countsDown: true) }
        }
        .font(.caption.monospacedDigit()).multilineTextAlignment(.trailing)
    }
}
