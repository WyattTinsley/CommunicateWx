import Foundation

/// What a widget shows, straight from the National Weather Service, or Environment and Climate Change Canada. The last good answer is kept for when the service doesn't reply.
struct Weather: Codable {
    struct Hour: Codable { var at: Date, temp: Int, sky: String, day: Bool, chance: Int }
    var town: Town, hours: [Hour], high: Int?, low: Int?, alert: String?, alertEnds: Date?, made: Date

    func hours(from now: Date) -> [Hour] { hours.filter { $0.at.addingTimeInterval(3600) > now } }
    func alert(at now: Date) -> String? { alertEnds.map { $0 > now } ?? true ? alert : nil }
    func degrees(_ f: Int) -> String { "\(town.c ? Int((Double(f - 32) * 5 / 9).rounded()) : f)°" }

    private static let cache = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0].appendingPathComponent("weather.json")

    static func load(_ town: Town) async -> Weather? {
        if let fresh = try? await fetch(town) {
            try? JSONEncoder().encode(fresh).write(to: cache)
            return fresh
        }
        guard let old = (try? Data(contentsOf: cache)).flatMap({ try? JSONDecoder().decode(Weather.self, from: $0) }),
              old.town.n == town.n, old.town.st == town.st, old.made > Date().addingTimeInterval(-6 * 3600) else { return nil }
        return old
    }

    static func fetch(_ town: Town) async throws -> Weather {
        if let site = town.s { return try await canada(town, site) }
        let spot = "\(town.la),\(town.lo)"
        let links = try await get(Point.self, URL(string: "https://api.weather.gov/points/\(spot)")!).properties
        async let hourly = get(Periods.self, links.forecastHourly)
        async let daily = get(Periods.self, links.forecast)
        async let active = get(Alerts.self, URL(string: "https://api.weather.gov/alerts/active?point=\(spot)")!)
        let (h, d, a) = try await (hourly.properties.periods, daily.properties.periods, active.features.map(\.properties))
        let worst = a.filter { $0.status == "Actual" && $0.messageType != "Cancel" && !$0.over }.min { rank($0.event) < rank($1.event) }
        return Weather(
            town: town,
            hours: h.prefix(36).map { Hour(at: $0.startTime, temp: $0.temperature, sky: $0.shortForecast, day: $0.isDaytime, chance: Int($0.probabilityOfPrecipitation?.value ?? 0)) },
            high: d.first { $0.isDaytime }?.temperature, low: d.first { !$0.isDaytime }?.temperature,
            alert: worst?.event, alertEnds: worst.flatMap { $0.ends ?? $0.expires }, made: Date())
    }

    /// The same reading of a city page as caRead in ios/canada.js.
    private static func canada(_ town: Town, _ site: String) async throws -> Weather {
        let root = "https://api.weather.gc.ca/collections/", d = 0.001
        async let page = data(URL(string: "\(root)citypageweather-realtime/items/\(site)?f=json")!)
        async let active = data(URL(string: "\(root)weather-alerts/items?f=json&limit=100&skipGeometry=true&bbox=\(town.lo),\(town.la),\(town.lo + d),\(town.la + d)")!)
        return try await readCanada(town, page: page, alerts: active)
    }

    static func readCanada(_ town: Town, page: Data, alerts: Data) throws -> Weather {
        func at(_ o: Any?, _ path: String...) -> Any? { path.reduce(o) { ($0 as? [String: Any])?[$1] } }
        func number(_ o: Any?) -> Double? { (o as? NSNumber)?.doubleValue ?? (o as? String).flatMap(Double.init) }
        func fahrenheit(_ c: Double) -> Int { Int((c * 1.8 + 32).rounded()) }
        let plain = ISO8601DateFormatter(), exact = ISO8601DateFormatter()
        exact.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        func date(_ o: Any?) -> Date? { (o as? String).flatMap { plain.date(from: $0) ?? exact.date(from: $0) } }
        let p = at(try JSONSerialization.jsonObject(with: page), "properties")
        let hours = (at(p, "hourlyForecastGroup", "hourlyForecasts") as? [Any] ?? []).compactMap { h -> Hour? in
            guard let start = date(at(h, "timestamp")), let temp = number(at(h, "temperature", "value", "en")) else { return nil }
            return Hour(at: start, temp: fahrenheit(temp), sky: at(h, "condition", "en") as? String ?? "", day: !(30...39).contains(number(at(h, "iconCode", "value")) ?? 0), chance: Int(number(at(h, "lop", "value", "en")) ?? 0))
        }
        guard !hours.isEmpty else { throw URLError(.cannotParseResponse) }
        let temps = (at(p, "forecastGroup", "forecasts") as? [Any] ?? []).compactMap { (at($0, "temperatures", "temperature") as? [Any])?.first }
        func first(_ kind: String) -> Int? { temps.first { at($0, "class", "en") as? String == kind }.flatMap { number(at($0, "value", "en")) }.map(fahrenheit) }
        let worst = (at(try JSONSerialization.jsonObject(with: alerts), "features") as? [Any] ?? []).compactMap { f -> (String, Date?)? in
            guard at(f, "properties", "status_en") as? String != "ended", let name = at(f, "properties", "alert_name_en") as? String else { return nil }
            let ends = [date(at(f, "properties", "event_end_datetime")), date(at(f, "properties", "expiration_datetime"))].compactMap { $0 }.max()
            return ends.map { $0 < Date() } ?? false ? nil : (name.capitalized, ends)
        }.min { rank($0.0) < rank($1.0) }
        return Weather(town: town, hours: hours, high: first("high"), low: first("low"), alert: worst?.0, alertEnds: worst?.1, made: Date())
    }

    private static func rank(_ event: String) -> Int { ["Warning", "Watch", "Advisory"].firstIndex { event.contains($0) } ?? 3 }

    /// weather.gov often fails once, then answers.
    private static func get<T: Decodable>(_ type: T.Type, _ url: URL) async throws -> T {
        let json = JSONDecoder()
        json.dateDecodingStrategy = .iso8601
        return try await json.decode(T.self, from: data(url))
    }

    private static func data(_ url: URL) async throws -> Data {
        var request = URLRequest(url: url, timeoutInterval: 12)
        request.setValue("CommunicateWeather iPhone app", forHTTPHeaderField: "User-Agent")
        request.setValue("application/geo+json", forHTTPHeaderField: "Accept")
        for attempt in 0...1 {
            if let (data, reply) = try? await URLSession.shared.data(for: request), (reply as? HTTPURLResponse)?.statusCode == 200 {
                return data
            }
            if attempt == 0 { try await Task.sleep(for: .seconds(1.2)) }
        }
        throw URLError(.badServerResponse)
    }

    private struct Point: Decodable { struct P: Decodable { var forecast: URL, forecastHourly: URL }; var properties: P }
    private struct Periods: Decodable {
        struct Chance: Decodable { var value: Double? }
        struct Period: Decodable { var startTime: Date, isDaytime: Bool, temperature: Int, probabilityOfPrecipitation: Chance?, shortForecast: String }
        struct P: Decodable { var periods: [Period] }
        var properties: P
    }
    private struct Alerts: Decodable {
        struct Codes: Decodable { var VTEC: [String]? }
        struct A: Decodable { var event: String, status: String, messageType: String, ends: Date?, expires: Date?, parameters: Codes?
            /// Cancelled or replaced by another alert, but still on the list for a while.
            var over: Bool { ["/O.CAN.", "/O.UPG."].contains { (parameters?.VTEC?.first ?? "").hasPrefix($0) } }
        }
        struct F: Decodable { var properties: A }
        var features: [F]
    }
}

/// The picture for a sky description from weather.gov or Canada.
func symbol(_ sky: String, day: Bool) -> String {
    let s = sky.lowercased(), has = { (w: [String]) in w.contains { s.contains($0) } }
    if has(["thunder"]) { return "cloud.bolt.rain.fill" }
    if has(["sleet", "freezing rain", "freezing drizzle", "ice pellets", "wintry"]) || has(["rain"]) && has(["snow"]) { return "cloud.sleet.fill" }
    if has(["snow", "flurr", "blizzard"]) { return "cloud.snow.fill" }
    if has(["rain", "drizzle", "shower"]) { return "cloud.rain.fill" }
    if has(["fog", "haze", "smoke", "mist"]) { return "cloud.fog.fill" }
    if has(["partly", "mostly sunny", "mostly clear", "mainly sunny", "mainly clear", "sun and cloud", "few clouds", "cloudy periods", "clearing"]) { return day ? "cloud.sun.fill" : "cloud.moon.fill" }
    if has(["sunny", "clear", "fair"]) { return day ? "sun.max.fill" : "moon.stars.fill" }
    return "cloud.fill"
}
