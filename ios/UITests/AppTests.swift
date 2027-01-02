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

    /// The app's page is up. GitHub's Mac has shown an empty screen for over 14 seconds after a launch
    private func ready() {
        XCTAssertTrue(app.webViews.buttons["More"].firstMatch.waitForExistence(timeout: 90), "the app's page never came up")
    }

    /// What a government site answers when asked from this Mac, to tell its bad moments from ours
    private func ask(_ address: String) -> String {
        let answer = expectation(description: address); var body = ""
        URLSession.shared.dataTask(with: URL(string: address)!) { d, r, e in body = "\((r as? HTTPURLResponse)?.statusCode ?? 0) \(e?.localizedDescription ?? "") " + String(decoding: d ?? Data(), as: UTF8.self); answer.fulfill() }.resume()
        wait(for: [answer], timeout: 70)
        print("asked \(address): \(body.prefix(90)) ... \(body.suffix(160))")
        return body
    }

    private func uvIsToday(_ zip: String) -> Bool {
        let day = DateFormatter(); day.locale = Locale(identifier: "en_US_POSIX"); day.timeZone = TimeZone(identifier: "America/New_York"); day.dateFormat = "MMM/dd/yyyy"
        let body = ask("https://data.epa.gov/efservice/getEnvirofactsUVDAILY/ZIP/\(zip)/JSON")
        return body.lowercased().contains("\"" + day.string(from: Date()).lowercased() + "\"")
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
            if text("Buffalo, NY").waitForExistence(timeout: 60) || (box.value as? String ?? "").contains("1") { break }   // part of it is there: the rest is still coming, and typing again would make it 1420114201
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
        // The EPA posts the day's number some hours after midnight, and until then the app must not show yesterday's
        if uvIsToday("14202") { see("Highest UV today") } else { sleep(8); XCTAssertFalse(text("Highest UV today").exists, "an old UV number is showing") }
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
        see("latest", 120)   // only shown once the newest radar scan is in place, which has taken over 40 seconds on GitHub's Mac
        sleep(6)
        shot("3 radar")
        app.webViews.descendants(matching: .any)["Velocity"].firstMatch.tap()
        sleep(6)
        shot("3a velocity")
        app.webViews.descendants(matching: .any)["Radar + future"].firstMatch.tap()
        sleep(12)
        XCTAssertTrue(app.webViews.buttons["12 hr ahead"].firstMatch.waitForExistence(timeout: 60), "the future radar didn't load")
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
        _ = ask("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?units=english&format=json&product=water_temperature&time_zone=gmt&station=9063020&date=recent&interval=h")
        see("Water temperature is a NOAA reading")   // Buffalo has a water gauge and no tides
        shot("5b beach")
        app.webViews.buttons["More"].firstMatch.tap()
        text("Race weather").tap()
        XCTAssertTrue(app.buttons["Done"].waitForExistence(timeout: 90) || app.buttons["Close"].waitForExistence(timeout: 5), "website page didn't open")
        shot("6 website page")
        app.terminate()
        app.launch()
        see("Hour by hour")   // the town was remembered
        shot("7 reopened")
        // the same card has another title in the copy with the CW One tab (trust.js)
        let title = app.webViews.buttons["CW One"].firstMatch.exists ? "Do the models agree?" : "How sure is the forecast?"
        see(title, 60)
        app.webViews.buttons.matching(NSPredicate(format: "label CONTAINS %@", title)).firstMatch.tap()
        see("Highs in the models")
        shot("7b how sure")
    }

    func test2UseMyLocation() {
        app.resetAuthorizationStatus(for: .location)
        app.launch()
        ready()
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
        ready()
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

    /// CommunicateWeather One and Plus. Only in the test copy (prepare.py --test), where purchases and sign-in are pretend.
    func test4OneAndPlus() throws {
        app.launch()
        let web = app.webViews
        func tap(_ label: String, sheet: Bool = false) {
            // Buttons that stay pressed count as switches here. The labels of other parts are skipped.
            let b = web.descendants(matching: .any).matching(NSPredicate(format: "(elementType == %lu OR elementType == %lu) AND label BEGINSWITH %@", XCUIElement.ElementType.button.rawValue, XCUIElement.ElementType.switch.rawValue, label)).firstMatch
            XCTAssertTrue(b.waitForExistence(timeout: 40), "no button: \(label)")
            func drag(_ from: CGFloat, _ to: CGFloat) { app.coordinate(withNormalizedOffset: CGVector(dx: 0.03, dy: from)).press(forDuration: 0.1, thenDragTo: app.coordinate(withNormalizedOffset: CGVector(dx: 0.03, dy: to))); sleep(1) }
            for _ in 0..<8 where !sheet && b.frame.midY > app.frame.height - 140 { drag(0.7, 0.4) }   // out from under the tab bar
            for _ in 0..<8 where b.frame.midY < 90 { drag(0.4, 0.7) }
            b.tap()
        }
        guard web.buttons["CW One"].firstMatch.waitForExistence(timeout: 40) else { throw XCTSkip("CommunicateWeather One isn't in this copy") }
        shot("10a answer first")
        tap("Do the models agree"); see("What each model says", 60); shot("10b what each model says")   // trust.js
        tap("CW One", sheet: true)
        XCTAssertTrue(web.buttons["Model: Global"].firstMatch.waitForExistence(timeout: 90), "no map")   // the website's map, in a frame (onemap.html)
        sleep(15); shot("10 one")
        tap("Temperature", sheet: true); sleep(8); shot("11 temperature")
        tap("Model: Global", sheet: true); tap("Short range", sheet: true); sleep(20); shot("12 short range")
        tap("Model: Short range", sheet: true); tap("Ensemble", sheet: true)
        see("This model is in Plus", 90)
        shot("13 ensemble locked")
        let offer = web.links["See Plus"].firstMatch; XCTAssertTrue(offer.waitForExistence(timeout: 20)); offer.tap()
        see("$29.99 a year")
        shot("14 plus")
        tap("Subscribe")
        tap("Pretend to pay", sheet: true)
        see("Paid through")
        shot("15 plus is on")
        tap("Continue with Google")
        tap("Continue as tester", sheet: true)
        see("tester@example.com")
        shot("16 signed in")
        tap("Open CommunicateWeather One")
        XCTAssertTrue(web.buttons["Model: Ensemble"].firstMatch.waitForExistence(timeout: 90), "the ensemble didn't open")
        sleep(15); shot("17 ensemble open")
    }
}
