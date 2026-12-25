import UIKit
import UserNotifications

/// Alerts that arrive when the app is closed. Our server (server/alerts.py) sends them; this asks for permission, hands the phone's
/// address to the server, and opens the right town when one is tapped.
final class Push: NSObject, UNUserNotificationCenterDelegate {
    static let shared = Push()
    private static let server = URL(string: "https://alerts.communicatewx.com:8443/v1/")!
    var opened: ((String) -> Void)? { didSet { if let place = waitingPlace { waitingPlace = nil; opened?(place) } } }
    private var waitingPlace: String?
    private var asking: [(String?) -> Void] = []

    /// Asks the first time only; after that iOS answers for the person. Gives the phone's address, or nil.
    func address(_ done: @escaping (String?) -> Void) {
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { yes, _ in
            DispatchQueue.main.async {
                guard yes else { return done(nil) }
                self.asking.append(done)
                UIApplication.shared.registerForRemoteNotifications()
            }
        }
    }

    func answered(_ token: Data?) {
        let all = asking
        asking = []
        all.forEach { $0(token?.map { String(format: "%02x", $0) }.joined()) }
    }

    func send(_ path: String, _ json: String, _ done: @escaping (Bool) -> Void) {
        var request = URLRequest(url: Self.server.appendingPathComponent(path), timeoutInterval: 15)
        request.httpMethod = "POST"
        request.httpBody = Data(json.utf8)
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        URLSession.shared.dataTask(with: request) { _, reply, _ in
            DispatchQueue.main.async { done((reply as? HTTPURLResponse)?.statusCode == 200) }
        }.resume()
    }

    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification) async -> UNNotificationPresentationOptions { [.banner, .list, .sound] }

    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse) async {
        guard let place = r.notification.request.content.userInfo["place"] as? String else { return }
        await MainActor.run { if let opened { opened(place) } else { waitingPlace = place } }
    }
}
