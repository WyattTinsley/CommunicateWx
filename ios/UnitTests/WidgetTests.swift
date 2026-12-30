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

    func testCanada() async throws {
        let w = try await Weather.fetch(Town(n: "Toronto", st: "ON", la: 43.7064, lo: -79.3986, s: "on-143"))
        XCTAssertGreaterThan(w.hours(from: Date()).count, 15)
        XCTAssertNotNil(w.low)
        XCTAssertFalse(w.hours[0].sky.isEmpty)
        let page = #"{"properties":{"hourlyForecastGroup":{"hourlyForecasts":[{"timestamp":"2026-12-30T02:00:00Z","temperature":{"value":{"en":-8}},"condition":{"en":"Snow"},"iconCode":{"value":30},"lop":{"value":{"en":70}}}]},"forecastGroup":{"forecasts":[{"temperatures":{"temperature":[{"class":{"en":"low"},"value":{"en":-10}}]}}]}}}"#
        let alerts = #"{"features":[{"properties":{"alert_name_en":"wind warning","status_en":"ended"}},{"properties":{"alert_name_en":"snowfall warning","status_en":"issued","event_end_datetime":"2099-01-01T00:00:00.000Z"}}]}"#
        let c = try Weather.readCanada(w.town, page: Data(page.utf8), alerts: Data(alerts.utf8))
        XCTAssertEqual(c.hours[0].temp, 18)
        XCTAssertFalse(c.hours[0].day)
        XCTAssertEqual(c.hours[0].chance, 70)
        XCTAssertEqual(c.low, 14)
        XCTAssertNil(c.high)
        XCTAssertEqual(c.alert(at: Date()), "Snowfall Warning")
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
