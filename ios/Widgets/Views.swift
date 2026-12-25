import SwiftUI
import WidgetKit

struct Entry: TimelineEntry { var date: Date, weather: Weather? }

private let navy = Color(red: 0.039, green: 0.106, blue: 0.188), yellow = Color(red: 1, green: 0.816, blue: 0.169)

struct WidgetView: View {
    var entry: Entry, family: WidgetFamily

    var body: some View {
        if let w = entry.weather, let now = w.hours(from: entry.date).first {
            switch family {
            case .accessoryInline: Label("\(w.degrees(now.temp)) \(now.sky)", systemImage: symbol(now.sky, day: now.day))
            case .accessoryCircular: circle(w, now)
            case .accessoryRectangular: bar(w, now)
            case .systemMedium: medium(w, now)
            default: small(w, now)
            }
        } else {
            Text(Town.saved == nil ? "Open the app to pick your town" : "Weather didn't load. Trying again soon.")
                .font(.caption).multilineTextAlignment(.center).foregroundStyle(family == .systemSmall || family == .systemMedium ? .white : .primary)
        }
    }

    private func highLow(_ w: Weather) -> String {
        [w.high.map { "H \(w.degrees($0))" }, w.low.map { "L \(w.degrees($0))" }].compactMap { $0 }.joined(separator: "  ")
    }

    private func small(_ w: Weather, _ now: Weather.Hour) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack {
                Text(w.town.n).font(.subheadline.bold()).lineLimit(1).minimumScaleFactor(0.7)
                Spacer(minLength: 4)
                Image(systemName: symbol(now.sky, day: now.day)).symbolRenderingMode(.multicolor).font(.title3)
            }
            Text(w.degrees(now.temp)).font(.system(size: 46, weight: .bold)).minimumScaleFactor(0.7)
            Spacer(minLength: 0)
            if let alert = w.alert(at: entry.date) { flag(alert) } else { Text(now.sky).font(.caption).lineLimit(1).minimumScaleFactor(0.8) }
            Text(highLow(w)).font(.caption.weight(.semibold)).opacity(0.8)
        }
        .foregroundStyle(.white)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
    }

    private func medium(_ w: Weather, _ now: Weather.Hour) -> some View {
        HStack(spacing: 14) {
            small(w, now).frame(width: 118)
            VStack(spacing: 7) {
                ForEach(w.hours(from: entry.date).dropFirst().prefix(4), id: \.at) { h in
                    HStack {
                        Text(h.at, format: .dateTime.hour()).font(.caption).opacity(0.8).frame(width: 46, alignment: .leading)
                        Image(systemName: symbol(h.sky, day: h.day)).symbolRenderingMode(.multicolor).font(.caption).frame(width: 24)
                        Text("\(h.chance)%").font(.caption).opacity(0.8).frame(maxWidth: .infinity, alignment: .trailing)
                        Text(w.degrees(h.temp)).font(.subheadline.bold()).frame(width: 38, alignment: .trailing)
                    }
                }
            }
        }
        .foregroundStyle(.white)
    }

    private func flag(_ alert: String) -> some View {
        Text(alert).font(.caption2.bold()).lineLimit(2).minimumScaleFactor(0.8).foregroundStyle(navy)
            .padding(.horizontal, 6).padding(.vertical, 3).background(yellow, in: RoundedRectangle(cornerRadius: 6))
    }

    private func circle(_ w: Weather, _ now: Weather.Hour) -> some View {
        ZStack {
            AccessoryWidgetBackground()
            VStack(spacing: 0) {
                Image(systemName: symbol(now.sky, day: now.day)).font(.caption)
                Text(w.degrees(now.temp)).font(.title3.bold())
            }
        }
    }

    private func bar(_ w: Weather, _ now: Weather.Hour) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            Text("\(w.degrees(now.temp)) \(w.town.n)").font(.headline).lineLimit(1)
            Text(w.alert(at: entry.date) ?? now.sky).font(.caption).lineLimit(1).minimumScaleFactor(0.8)
            Text(highLow(w)).font(.caption).opacity(0.8)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

let widgetBackground = LinearGradient(colors: [Color(red: 0.07, green: 0.19, blue: 0.35), navy], startPoint: .top, endPoint: .bottom)
