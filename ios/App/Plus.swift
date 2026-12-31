#if PLUS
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

    /// Renewals and approvals that arrive while the app is open or closed: marks them as received.
    static func listen() {
        Task(priority: .background) { for await result in Transaction.updates { if case .verified(let t) = result { await t.finish() } } }
    }
}
#endif
