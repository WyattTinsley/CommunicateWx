import CoreLocation

/// One location fix, asking for permission first. Answers nil when the person says no or there is no fix.
final class Locator: NSObject, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private var waiting: [(CLLocationCoordinate2D?) -> Void] = []

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyHundredMeters
    }

    func find(_ done: @escaping (CLLocationCoordinate2D?) -> Void) {
        waiting.append(done)
        if manager.authorizationStatus == .notDetermined { manager.requestWhenInUseAuthorization() } else { ask() }
    }

    private func ask() {
        guard !waiting.isEmpty else { return }
        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways: manager.requestLocation()
        case .notDetermined: break
        default: finish(nil)
        }
    }

    private func finish(_ place: CLLocationCoordinate2D?) {
        let all = waiting
        waiting = []
        all.forEach { $0(place) }
    }

    func locationManagerDidChangeAuthorization(_ m: CLLocationManager) { ask() }
    func locationManager(_ m: CLLocationManager, didUpdateLocations places: [CLLocation]) { finish(places.last?.coordinate) }
    func locationManager(_ m: CLLocationManager, didFailWithError error: Error) { finish(nil) }
}
