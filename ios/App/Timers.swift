import ActivityKit
import Foundation

/// Starts and ends the storm timer. iOS keeps one running for up to 8 hours.
enum Timers {
    private struct Ask: Decodable { var id: String, title: String, town: String, label: String, done: String, end: Double }

    static func start(_ json: String) -> Bool {
        guard ActivityAuthorizationInfo().areActivitiesEnabled, let a = try? JSONDecoder().decode(Ask.self, from: Data(json.utf8)) else { return false }
        let end = Date(timeIntervalSince1970: a.end / 1000)
        guard end > Date() else { return false }
        let old = Activity<StormTimer>.activities
        let timer = StormTimer(id: a.id, title: a.title, town: a.town, label: a.label, done: a.done, start: Date())
        guard (try? Activity.request(attributes: timer, content: .init(state: .init(end: end), staleDate: end))) != nil else { return false }
        finish(old)   // one at a time
        return true
    }

    /// Ends every timer that has run out or isn't in `keep`, the ids the app still stands behind.
    static func tidy(keep: [String]) {
        finish(Activity<StormTimer>.activities.filter { $0.content.state.end < Date() || !keep.contains($0.attributes.id) })
    }

    private static func finish(_ list: [Activity<StormTimer>]) {
        for one in list { Task { await one.end(nil, dismissalPolicy: .immediate) } }
    }
}
