#if PLUS
import AuthenticationServices
import StoreKit
import UIKit

/// Plus, bought through Apple (ios/model.js is its screen). Neither is in the app until site/plus.json says "app": true: ios/prepare.py sets PLUS then. The page gets Apple's signed
/// purchase as text and sends it to our server (server/plus.py), which checks the signature. Nothing is unlocked here.
enum Plus {
    private static let ids = ["com.communicateweather.app.plus.year", "com.communicateweather.app.plus.month"]
    private struct Price: Encodable { let id: String, price: String, year: Bool }
    enum Problem: String, Error { case cancelled, pending, unverified, missing }

    static func prices() async throws -> String {
        let all = try await Product.products(for: ids).map { Price(id: $0.id, price: $0.displayPrice, year: $0.id.hasSuffix(".year")) }
        return String(decoding: try JSONEncoder().encode(all), as: UTF8.self)
    }

    /// The purchase in force now, or nil. Never asks the person anything.
    static func now() async -> String? {
        var best: (String, Date)?
        for await result in Transaction.currentEntitlements {
            guard case .verified(let t) = result, ids.contains(t.productID) else { continue }
            if t.signedDate > best?.1 ?? .distantPast { best = (result.jwsRepresentation, t.signedDate) }
        }
        return best?.0
    }

    @MainActor static func buy(_ id: String) async throws -> String {
        guard ids.contains(id), let product = try await Product.products(for: [id]).first else { throw Problem.missing }
        switch try await product.purchase() {
        case .success(let result):
            guard case .verified(let t) = result else { throw Problem.unverified }
            await t.finish()   // the page can always ask for it again with now()
            return result.jwsRepresentation
        case .pending: throw Problem.pending
        case .userCancelled: throw Problem.cancelled
        @unknown default: throw Problem.missing
        }
    }

    /// Asks Apple again, which can show its sign-in.
    static func restore() async throws -> String? {
        try await AppStore.sync()
        return await now()
    }

    @MainActor static func manage(in scene: UIWindowScene?) async throws {
        guard let scene else { throw Problem.missing }
        try await AppStore.showManageSubscriptions(in: scene)
    }

    /// Google's or Apple's own sign-in page, in the sheet iPhones have for it. It ends at communicatewx.com/plus.html, which hands the answer back to this app; our server checks who signed it.
    @MainActor static func signIn(_ address: String, over window: UIWindow?) async throws -> String {
        guard let url = URL(string: address), url.scheme == "https", ["accounts.google.com", "appleid.apple.com"].contains(url.host ?? ""), let window else { throw Problem.missing }
        let host = Anchor(window)
        return try await withCheckedThrowingContinuation { done in
            let s = ASWebAuthenticationSession(url: url, callbackURLScheme: "communicatewx") { back, error in
                host.session = nil
                if let part = back.flatMap({ URLComponents(url: $0, resolvingAgainstBaseURL: false)?.percentEncodedFragment }) { done.resume(returning: part) }
                else { done.resume(throwing: (error as? ASWebAuthenticationSessionError)?.code == .canceledLogin ? Problem.cancelled : Problem.missing) }
            }
            s.presentationContextProvider = host
            host.session = s   // both stay alive until the sheet closes
            if !s.start() { host.session = nil; done.resume(throwing: Problem.missing) }
        }
    }
    private final class Anchor: NSObject, ASWebAuthenticationPresentationContextProviding {
        let window: UIWindow
        var session: ASWebAuthenticationSession?
        init(_ w: UIWindow) { window = w }
        func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor { window }
    }

    /// Renewals and approvals that arrive while the app is open or closed: marks them as received.
    static func listen() {
        Task(priority: .background) { for await result in Transaction.updates { if case .verified(let t) = result { await t.finish() } } }
    }
}
#endif
