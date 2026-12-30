import XCTest

/// Taps through the real app with live weather, the way a new person would.
final class AppTests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() { continueAfterFailure = true }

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
        app.resetAuthorizationStatus(for: .location)
        app.launch()
        let no = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Don’t Allow"]   // a new phone is asked by itself
        XCTAssertTrue(no.waitForExistence(timeout: 60), "the app didn't ask for the location")
        shot("0 asks for location")
        no.tap()
        see("Pick a town")
        sleep(5)
        shot("1 first open")
        let box = app.webViews.textFields.firstMatch
        let keys = app.keyboards.firstMatch
        for _ in 0..<4 {   // GitHub's Mac is slow, and Apple's typing tip can close the keyboard again
            box.tap()
            if keys.waitForExistence(timeout: 30) { sleep(5); if keys.exists { break } }
            app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.6)).tap()   // empty page: lets go of the box, since tapping a box that already has the cursor doesn't bring the keyboard
            sleep(2)
        }
        XCTAssertTrue(keys.exists, "the keyboard didn't open")
        sleep(3)
        for _ in 0..<3 {   // the slow Mac has lost all the typing before, with the box still empty
            app.typeText("14201")
            if text("Buffalo, NY").waitForExistence(timeout: 60) || (box.value as? String ?? "").contains("14201") { break }
            box.tap(); sleep(3)
        }
        see("Buffalo, NY", 150)   // typing has taken over 40 seconds on GitHub's Mac
        shot("1b town search")
        app.webViews.buttons.matching(NSPredicate(format: "label CONTAINS 'Buffalo, NY'")).firstMatch.tap()
        see("You're all set")
        shot("1c first setup")
        app.webViews.buttons["See my weather"].firstMatch.tap()
        see("Welcome to CommunicateWeather")
        sleep(2)
        shot("1d welcome tour")
        app.webViews.buttons["Skip tour"].firstMatch.tap()
        see("Hour by hour")
        see("Feels like")
        sleep(6)
        shot("2 today")
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Air'")).firstMatch.tap()
        see("Highest UV today")
        shot("2d air")
        app.webViews.buttons["Today"].firstMatch.tap()
        app.webViews.buttons["Forecast"].firstMatch.tap()
        see("Days that stand out")
        sleep(10)
        shot("2a forecast weekly")
        app.webViews.descendants(matching: .any)["Hourly"].firstMatch.tap()
        see("Slide your finger across the chart")
        sleep(3)
        shot("2b forecast hourly")
        app.webViews.descendants(matching: .any)["Daily"].firstMatch.tap()   // an on/off button isn't a "button" to the test
        see("National Weather Service wording")
        sleep(3)
        shot("2c forecast daily")
        app.webViews.buttons["Radar"].firstMatch.tap()
        see("latest")   // only shown once the newest radar scan is in place
        sleep(6)
        shot("3 radar")
        app.webViews.descendants(matching: .any)["Velocity"].firstMatch.tap()
        sleep(6)
        shot("3a velocity")
        app.webViews.descendants(matching: .any)["Radar + future"].firstMatch.tap()
        sleep(12)
        app.webViews.buttons["12 hr ahead"].firstMatch.tap()   // a test can't drag a web slider
        see("model forecast")
        sleep(8)
        shot("3b future radar")
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Alerts'")).firstMatch.tap()
        see("Straight from the National Weather Service")
        XCTAssertFalse(text("Alerts didn't load").exists)
        shot("4 alerts")
        app.webViews.buttons["More"].firstMatch.tap()
        see("Race weather")
        shot("5 more")
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Tools'")).firstMatch.tap()
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Beach and tides'")).firstMatch.tap()
        see("Water temperature is a NOAA reading")   // Buffalo has a water gauge and no tides
        shot("5b beach")
        app.webViews.buttons["More"].firstMatch.tap()
        text("Race weather").tap()
        XCTAssertTrue(app.buttons["Done"].waitForExistence(timeout: 20) || app.buttons["Close"].waitForExistence(timeout: 5), "website page didn't open")
        shot("6 website page")
        app.terminate()
        app.launch()
        see("Hour by hour")   // the town was remembered
        shot("7 reopened")
        see("How sure is the forecast?", 60)
        app.webViews.buttons.matching(NSPredicate(format: "label CONTAINS 'How sure is the forecast'")).firstMatch.tap()
        see("Highs in the models")
        shot("7b how sure")
    }

    func test2UseMyLocation() {
        app.resetAuthorizationStatus(for: .location)
        app.launch()
        app.webViews.buttons["More"].firstMatch.tap()
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Places'")).firstMatch.tap()
        app.webViews.buttons["Use my location"].firstMatch.tap()
        let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow While Using App"]
        if allow.waitForExistence(timeout: 15) { allow.tap() }
        see("Denver")
        let done = app.webViews.buttons["See my weather"].firstMatch   // only on a first open
        if done.waitForExistence(timeout: 5) { done.tap() }
        see("Hour by hour")
        sleep(10)
        shot("8 my location")
    }

    func test3AlertSettings() {
        app.launch()
        app.webViews.buttons.matching(NSPredicate(format: "label BEGINSWITH 'Alerts'")).firstMatch.tap()
        app.webViews.buttons.matching(NSPredicate(format: "label CONTAINS 'Get alerts on your phone'")).firstMatch.tap()
        app.webViews.switches["Alerts on this phone"].firstMatch.tap()
        let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow"]
        XCTAssertTrue(allow.waitForExistence(timeout: 15), "iOS didn't ask about notifications")
        allow.tap()
        see("Rain or snow starting soon")
        app.webViews.switches["Daily summary"].firstMatch.tap()
        see("Every day around 7 AM")
        app.webViews.switches["Forecast changed"].firstMatch.tap()
        sleep(3)
        shot("9 alert settings")
    }
}
