import SwiftUI
import WidgetKit

struct Provider: TimelineProvider {
    private static let sample = Weather(
        town: Town(n: "Your town", st: "", la: 0, lo: 0),
        hours: (0..<6).map { .init(at: Date().addingTimeInterval(Double($0) * 3600), temp: 34 - $0, sky: "Snow", day: true, chance: 80) },
        high: 36, low: 24, alert: nil, alertEnds: nil, made: Date())

    func placeholder(in context: Context) -> Entry { Entry(date: Date(), weather: Self.sample) }

    func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) {
        guard let town = Town.saved else { return completion(placeholder(in: context)) }
        Task { completion(Entry(date: Date(), weather: await Weather.load(town))) }
    }

    /// One entry an hour, so it keeps up between updates. iOS decides how often it really updates: usually every 20 to 60 minutes.
    func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        Task {
            let now = Date()
            var weather: Weather?
            if let town = Town.saved { weather = await Weather.load(town) }
            let fresh = weather.map { now.timeIntervalSince($0.made) < 60 } ?? false
            let hour = Calendar.current.dateInterval(of: .hour, for: now)!.start
            let later = weather == nil ? [] : (1...5).map { Entry(date: hour.addingTimeInterval(Double($0) * 3600), weather: weather) }
            completion(Timeline(entries: [Entry(date: now, weather: weather)] + later, policy: .after(now.addingTimeInterval(fresh ? 1800 : 600))))
        }
    }
}

private struct FamilyView: View {
    @Environment(\.widgetFamily) private var family
    var entry: Entry
    var body: some View { WidgetView(entry: entry, family: family) }
}

@main
struct AllWidgets: WidgetBundle {
    var body: some Widget {
        TownWidget()
        TimerWidget()
    }
}

struct TownWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "town", provider: Provider()) { entry in
            FamilyView(entry: entry).containerBackground(widgetBackground, for: .widget)
        }
        .configurationDisplayName("Your town")
        .description("The weather now, what's next, and any alert.")
        .supportedFamilies([.systemSmall, .systemMedium, .accessoryCircular, .accessoryRectangular, .accessoryInline])
    }
}
