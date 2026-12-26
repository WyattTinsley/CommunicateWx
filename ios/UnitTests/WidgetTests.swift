import SwiftUI
import WidgetKit
import XCTest

/// Draws each widget with live weather, so the pictures can be looked at.
final class WidgetTests: XCTestCase {
    @MainActor
    func testWidgetsWithLiveWeather() async throws {
        let w = try await Weather.fetch(Town(n: "Buffalo", st: "NY", la: 42.8865, lo: -78.8784))
        XCTAssertGreaterThan(w.hours(from: Date()).count, 20)
        XCTAssertNotNil(w.low)
        for (name, family, size) in [("small", WidgetFamily.systemSmall, CGSize(width: 170, height: 170)), ("medium", .systemMedium, CGSize(width: 364, height: 170)),
                                     ("lock bar", .accessoryRectangular, CGSize(width: 172, height: 76)), ("lock circle", .accessoryCircular, CGSize(width: 76, height: 76))] {
            let picture = ImageRenderer(content: WidgetView(entry: Entry(date: Date(), weather: w), family: family)
                .padding(family == .systemSmall || family == .systemMedium ? 16 : 4).frame(width: size.width, height: size.height)
                .background(widgetBackground).environment(\.colorScheme, .dark))
            picture.scale = 3
            let shot = XCTAttachment(image: try XCTUnwrap(picture.uiImage))
            shot.name = "widget \(name)"
            shot.lifetime = .keepAlways
            add(shot)
        }
    }

    @MainActor
    func testStormTimer() throws {
        let now = Date()
        let timer = StormTimer(id: "a", title: "Severe Thunderstorm Warning", town: "Buffalo, NY", label: "Ends in", done: "This warning's time is up", start: now)
        for (name, end, over) in [("running", now.addingTimeInterval(2520), false), ("over", now, true)] {
            let picture = ImageRenderer(content: TimerView(timer: timer, end: end, over: over).frame(width: 370).background(widgetBackground))
            picture.scale = 3
            let shot = XCTAttachment(image: try XCTUnwrap(picture.uiImage))
            shot.name = "timer \(name)"
            shot.lifetime = .keepAlways
            add(shot)
        }
    }

    func testSymbols() {
        XCTAssertEqual(symbol("Chance Rain And Snow Showers", day: true), "cloud.sleet.fill")
        XCTAssertEqual(symbol("Areas Of Blowing Snow", day: true), "cloud.snow.fill")
        XCTAssertEqual(symbol("Mostly Clear", day: false), "cloud.moon.fill")
    }
}
