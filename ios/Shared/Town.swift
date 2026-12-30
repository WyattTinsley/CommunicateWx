import Foundation

/// The town on screen, written by the app and read by the widgets.
struct Town: Codable, Equatable {
    var n: String, st: String, la: Double, lo: Double
    var c = false   // Celsius
    var s: String?  // in Canada: the city page its forecast is on

    private static let store = UserDefaults(suiteName: "group.com.communicateweather.app")
    static var saved: Town? {
        get { store?.data(forKey: "town").flatMap { try? JSONDecoder().decode(Town.self, from: $0) } }
        set { store?.set(newValue.flatMap { try? JSONEncoder().encode($0) }, forKey: "town") }
    }
}
