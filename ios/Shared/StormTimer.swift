import ActivityKit
import SwiftUI

/// The storm timer on the Lock Screen and in the Dynamic Island: a countdown to a warning's end or to when rain or snow should start.
/// The app starts it when someone taps the button; iOS counts down by itself, so it needs no server.
struct StormTimer: ActivityAttributes {
    struct ContentState: Codable, Hashable { var end: Date }
    var id: String      // "place|event", so the app can end it when the warning is over
    var title: String   // "Winter Storm Warning"
    var town: String
    var label: String   // "Ends in"
    var done: String    // "This warning has ended"
    var start: Date
}

struct TimerView: View {
    var timer: StormTimer, end: Date, over: Bool

    var body: some View {
        HStack(spacing: 12) {
            Image(systemName: "exclamationmark.triangle.fill").font(.title2).foregroundStyle(Color(red: 1, green: 0.816, blue: 0.169))
            VStack(alignment: .leading, spacing: 2) {
                Text(timer.title).font(.headline).lineLimit(2).minimumScaleFactor(0.8)
                Text(timer.town).font(.subheadline).opacity(0.8)
            }
            Spacer(minLength: 8)
            if over {
                Text(timer.done).font(.subheadline.bold()).multilineTextAlignment(.trailing).frame(maxWidth: 120, alignment: .trailing)
            } else {
                VStack(alignment: .trailing, spacing: 0) {
                    Text(timer.label).font(.caption).opacity(0.8)
                    Text(timerInterval: timer.start...max(end, timer.start), countsDown: true)
                        .font(.title.bold().monospacedDigit()).multilineTextAlignment(.trailing).frame(maxWidth: 120, alignment: .trailing)
                    Text("about \(end.formatted(date: .omitted, time: .shortened))").font(.caption2).opacity(0.8)
                }
            }
        }
        .foregroundStyle(.white)
        .padding(16)
    }
}
