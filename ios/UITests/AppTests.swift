import XCTest

/// Taps through the real app with live weather, the way a new person would.
final class AppTests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() { continueAfterFailure = false }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = name
        a.lifetime = .keepAlways
        add(a)
    }

    private func text(_ part: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] %@", part)).firstMatch
    }

    private func see(_ part: String, _ seconds: TimeInterval = 40) {
        let found = text(part).waitForExistence(timeout: seconds)
        if !found { shot("missing \(part)"); print(app.debugDescription) }
        XCTAssertTrue(found, "never saw: \(part)")
    }

    func test1PickTownRadarAndReopen() {
        app.launch()
        see("Where are you?")
        shot("1 first open")
        let box = app.webViews.textFields.firstMatch
        box.tap()
        box.typeText("14201")
        see("Buffalo, NY")
        app.webViews.buttons.matching(NSPredicate(format: "label CONTAINS 'Buffalo, NY'")).firstMatch.tap()
        see("Hour by hour")
        see("Feels like")
        sleep(6)
        shot("2 today")
        app.webViews.buttons["Radar"].firstMatch.tap()
        see("latest")   // only shown once the newest radar scan is in place
        sleep(6)
        shot("3 radar")
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Alerts'")).firstMatch.tap()
        see("Straight from the National Weather Service")
        XCTAssertFalse(text("Alerts didn't load").exists)
        shot("4 alerts")
        app.webViews.buttons["More"].firstMatch.tap()
        see("Race weather")
        shot("5 more")
        text("Race weather").tap()
        XCTAssertTrue(app.buttons["Done"].waitForExistence(timeout: 20) || app.buttons["Close"].waitForExistence(timeout: 5), "website page didn't open")
        shot("6 website page")
        app.terminate()
        app.launch()
        see("Hour by hour")   // the town was remembered
        shot("7 reopened")
    }

    func test2UseMyLocation() {
        app.launch()
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Places'")).firstMatch.tap()
        app.webViews.buttons["Use my location"].firstMatch.tap()
        let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow While Using App"]
        if allow.waitForExistence(timeout: 15) { allow.tap() }
        see("Denver")
        shot("8 my location")
    }
}
