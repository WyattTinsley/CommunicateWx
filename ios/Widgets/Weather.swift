import Foundation

/// What a widget shows, straight from the National Weather Service. The last good answer is kept for when the service doesn't reply.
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
        let spot = "\(town.la),\(town.lo)"
        let links = try await get(Point.self, URL(string: "https://api.weather.gov/points/\(spot)")!).properties
        async let hourly = get(Periods.self, links.forecastHourly)
        async let daily = get(Periods.self, links.forecast)
        async let active = get(Alerts.self, URL(string: "https://api.weather.gov/alerts/active?point=\(spot)")!)
        let (h, d, a) = try await (hourly.properties.periods, daily.properties.periods, active.features.map(\.properties))
        let worst = a.filter { $0.status == "Actual" && $0.messageType != "Cancel" }.min { rank($0.event) < rank($1.event) }
        return Weather(
            town: town,
            hours: h.prefix(36).map { Hour(at: $0.startTime, temp: $0.temperature, sky: $0.shortForecast, day: $0.isDaytime, chance: Int($0.probabilityOfPrecipitation?.value ?? 0)) },
            high: d.first { $0.isDaytime }?.temperature, low: d.first { !$0.isDaytime }?.temperature,
            alert: worst?.event, alertEnds: worst.flatMap { $0.ends ?? $0.expires }, made: Date())
    }

    private static func rank(_ event: String) -> Int { ["Warning", "Watch", "Advisory"].firstIndex { event.contains($0) } ?? 3 }

    /// weather.gov often fails once, then answers.
    private static func get<T: Decodable>(_ type: T.Type, _ url: URL) async throws -> T {
        var request = URLRequest(url: url, timeoutInterval: 12)
        request.setValue("CommunicateWeather iPhone app", forHTTPHeaderField: "User-Agent")
        request.setValue("application/geo+json", forHTTPHeaderField: "Accept")
        let json = JSONDecoder()
        json.dateDecodingStrategy = .iso8601
        for attempt in 0...1 {
            if let (data, reply) = try? await URLSession.shared.data(for: request), (reply as? HTTPURLResponse)?.statusCode == 200 {
                return try json.decode(T.self, from: data)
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
        struct A: Decodable { var event: String, status: String, messageType: String, ends: Date?, expires: Date? }
        struct F: Decodable { var properties: A }
        var features: [F]
    }
}

/// The picture for a weather.gov sky description.
func symbol(_ sky: String, day: Bool) -> String {
    let s = sky.lowercased(), has = { (w: [String]) in w.contains { s.contains($0) } }
    if has(["thunder"]) { return "cloud.bolt.rain.fill" }
    if has(["sleet", "freezing rain", "freezing drizzle", "ice pellets", "wintry"]) || has(["rain"]) && has(["snow"]) { return "cloud.sleet.fill" }
    if has(["snow", "flurr", "blizzard"]) { return "cloud.snow.fill" }
    if has(["rain", "drizzle", "shower"]) { return "cloud.rain.fill" }
    if has(["fog", "haze", "smoke"]) { return "cloud.fog.fill" }
    if has(["partly", "mostly sunny", "mostly clear"]) { return day ? "cloud.sun.fill" : "cloud.moon.fill" }
    if has(["sunny", "clear", "fair"]) { return day ? "sun.max.fill" : "moon.stars.fill" }
    return "cloud.fill"
}
