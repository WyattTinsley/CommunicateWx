// Taps through the real app with live weather on a simulated phone, the way a new person would. Run by .github/workflows/android.yml.
const { _android } = require("playwright"), { execFileSync } = require("child_process"), fs = require("fs"), path = require("path");
const PKG = "com.communicateweather.app", OUT = path.join(__dirname, "shots");
const adb = (...a) => execFileSync("adb", ["shell", ...a], { encoding: "utf8" }), sleep = s => new Promise(r => setTimeout(r, s * 1000));
const STORE = process.env.MAPS_FROM;   // GitHub's machines get Cloudflare's robot check at the map server (real phones don't), so test_maps.py answers instead
const problems = [], reports = [], flags = [];
let n = 0;

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  execFileSync("adb", ["install", "-r", path.join(__dirname, "app/build/outputs/apk/debug/app-debug.apk")]);
  const [device] = await _android.devices();
  device.setDefaultTimeout(60000);
  const shot = async name => fs.writeFileSync(path.join(OUT, `${++n} ${name}.png`), await device.screenshot());
  const open = async () => {
    adb("am", "start", "-W", "-n", `${PKG}/.MainActivity`);
    let w; const pid = Number(adb("pidof", PKG));
    for (let i = 0; i < 30 && !(w = device.webViews().find(x => x.pid() === pid)); i++) await sleep(1);   // not the one of an app that was closed
    const p = await w.page();
    p.setDefaultTimeout(60000);
    p.on("console", m => { if (m.type() === "error" || m.type() === "warning") console.log("page:", m.text()); });
    p.on("pageerror", e => problems.push("page error: " + e.message));
    if (STORE) await p.route(/^https:\/\/(maps\.communicatewx\.com\/|communicatewx\.com\/data\/manifest\.json)/, async (route, req) => {
      try {
        const r = await fetch(STORE + req.url().split("communicatewx.com")[1].replace(/^\/data\/manifest/, "/site/manifest"), { headers: req.headers().range ? { range: req.headers().range } : {} });
        await route.fulfill({ status: r.status, headers: { ...Object.fromEntries(r.headers), "access-control-allow-origin": "*" }, body: Buffer.from(await r.arrayBuffer()) });
      } catch (e) { await route.abort().catch(() => {}); }
    });
    // Never put a made-up report on everyone's radar: the test answers for the report server
    await p.route(/^https:\/\/alerts\.communicatewx\.com:8443\/v1\/report$/, (route, req) => { reports.push(JSON.parse(req.postData())); return route.fulfill({ status: 200, headers: { "access-control-allow-origin": "*" }, body: "{}" }); });
    await p.route(/^https:\/\/alerts\.communicatewx\.com:8443\/v1\/flag$/, (route, req) => { flags.push(JSON.parse(req.postData()).ref); return route.fulfill({ status: 200, headers: { "access-control-allow-origin": "*" }, body: "{}" }); });
    await p.route(/^https:\/\/alerts\.communicatewx\.com:8443\/v1\/reports$/, route => route.fulfill({ status: 200, headers: { "access-control-allow-origin": "*", "content-type": "application/json" }, body: JSON.stringify({ r: [[42.72, -78.83, "rain", 5, "0123456789abcdef"]] }) }));   // somebody else's, in Hamburg
    return p;
  };
  // A button on one of Android's own screens, by its words
  const system = async (words, seconds = 15) => {
    for (let i = 0; i < seconds; i++) {
      let ui; try { adb("uiautomator", "dump", "/sdcard/ui.xml"); ui = adb("cat", "/sdcard/ui.xml"); } catch (e) { await sleep(1); continue; }   // it fails while something on the screen is moving
      const m = [...ui.matchAll(/<node [^>]*>/g)].map(x => x[0]).find(x => words.test((/ text="([^"]*)"/.exec(x) || [])[1] || ""));
      if (m) { const [, a, b, c, d] = /bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/.exec(m).map(Number); adb("input", "tap", String((a + c) >> 1), String((b + d) >> 1)); return true; }
      await sleep(1);
    }
    return false;
  };
  const top = () => adb("dumpsys", "activity", "activities").split("\n").find(l => /topResumedActivity/.test(l)) || "";
  const step = async (name, f) => { try { await f(); console.log("ok:", name); } catch (e) { problems.push(`${name}: ${e.message.split("\n")[0]}`); console.log("FAILED:", name, e.message); await shot("failed " + name).catch(() => {}); } };

  let page = await open();
  const see = (t, ms = 60000) => page.getByText(t).first().waitFor({ timeout: ms }), tab = t => page.locator(`#tabs [data-tab="${t}"]`).click();

  await step("pick a town", async () => {
    if (!await system(/^Don.t allow$/i, 30)) throw Error("a new phone wasn't asked for its location");
    for (let i = 0; i < 4 && await system(/^Don.t allow$/i, 3); i++);   // a tap while the question is still sliding in does nothing
    await see("Pick a town");
    await sleep(3); await shot("first open");
    await page.locator("#q").click(); await sleep(3);
    adb("input", "text", "14201");
    await page.getByRole("button", { name: /Buffalo, NY/ }).first().waitFor();
    await shot("town search with the keyboard");
    await page.getByRole("button", { name: /Buffalo, NY/ }).first().click();
    await see("You're all set"); await sleep(2); await shot("first setup");
    await page.getByRole("button", { name: "See my weather" }).click();
    await see("Welcome to CommunicateWeather"); await sleep(1); await shot("welcome tour");
    await page.getByRole("button", { name: "Skip tour" }).click();
    await see("Hour by hour"); await see("Feels like"); await sleep(5); await shot("today");
  });
  await step("forecast", async () => {
    await tab("forecast"); await see("The week on one chart"); await sleep(6); await shot("forecast weekly");   // Weekly opens first
    await page.getByText("Hourly", { exact: true }).first().click(); await see("Slide your finger across the chart"); await sleep(2); await shot("forecast hourly");
  });
  await step("radar", async () => {
    await tab("radar"); await see(/latest/); await sleep(8); await shot("radar");
    await page.getByRole("button", { name: "Velocity" }).click(); await sleep(5); await shot("velocity");
    await page.getByText("Radar + future").first().click(); await sleep(8); await shot("radar and future");
    await page.getByRole("button", { name: "12 hr ahead" }).click(); await see(/model forecast/); await sleep(8); await shot("future radar");
  });
  await step("alerts", async () => {
    await tab("alerts"); await see("Straight from the National Weather Service"); await sleep(2); await shot("alerts");
    if (await page.getByText("Alerts didn't load").count()) throw Error("alerts didn't load");
  });
  await step("the Back button", async () => {
    await tab("more"); await see("Race weather"); await shot("more");
    if (await page.locator('#tabs [data-tab="coffee"]').count()) throw Error("the Coffee tab is there");
    await page.locator('[data-sub="settings"]').first().click(); const dark = page.getByRole("switch", { name: "Dark mode" }); await dark.waitFor(); await sleep(2); await shot("settings");
    adb("input", "keyevent", "BACK"); await dark.waitFor({ state: "detached", timeout: 10000 }); await see("Race weather", 10000);
  });
  await step("a website page", async () => {
    await page.getByText("Race weather").first().click(); await sleep(8); await shot("website page");
    const t = top(); if (t.includes(PKG)) throw Error("it opened inside the app: " + t);
    adb("input", "keyevent", "BACK"); await sleep(2); if (!top().includes(PKG)) adb("am", "start", "-n", `${PKG}/.MainActivity`);
    await see("Race weather", 10000);
  });
  const tool = async (k, title) => {
    await tab("more"); await page.locator('#screen [data-sub="tools"]').first().click(); await page.locator(`#screen [data-sub="${k}"]`).first().click();
    await page.getByRole("heading", { name: title }).first().waitFor();
  };
  const driveTo = async town => {
    await page.locator('[data-act="drvb"]').click(); await page.locator("#dq").fill(town); await page.locator("#dr [data-dt]").first().click();
    await see("Each stretch, when you get there"); await sleep(3);
  };
  await step("a report from outside", async () => {
    await tab("radar"); await page.locator("#repb").click(); await see("You're reporting from"); await see("Terms of Use"); await sleep(1); await shot("outside");
    await page.locator('[data-rep="snow"]').click(); await see(/Thanks\. Snow in /, 15000); await sleep(1); await shot("outside sent");
    if (reports.length !== 1 || reports[0].kind !== "snow" || Math.abs(reports[0].la - 42.89) > .1) throw Error("it sent " + JSON.stringify(reports));
    await page.locator(".rpm.me").first().dispatchEvent("click"); await see("Snow in Buffalo", 15000); if (await page.getByText("This looks wrong").count()) throw Error("your own report can be flagged"); await page.locator('#sheet [data-act="close"]').click();
    await page.locator("#repb").click(); await page.getByRole("button", { name: "Take my report back" }).click(); await see("Your report is off the map", 15000);
    if (reports.length !== 2 || reports[1].kind !== "" || reports[1].id !== reports[0].id) throw Error("taking it back sent " + JSON.stringify(reports));
  });
  await step("somebody else's report", async () => {
    await page.locator(".rpm:not(.me)").first().dispatchEvent("click"); await page.getByRole("button", { name: "This rain report looks wrong" }).waitFor(); await sleep(1); await shot("somebody's report");
    await page.getByRole("button", { name: "This rain report looks wrong" }).click(); await see("Hidden on your phone and flagged", 15000); await sleep(1);
    if (flags.join() !== "0123456789abcdef") throw Error("it flagged " + flags); if (await page.locator(".rpm").count()) throw Error("the report is still on the map");
  });
  await fetch("https://alerts.communicatewx.com:8443/v1/reports").then(r => console.log("report server:", r.status, "robot check:", r.headers.get("cf-mitigated") || "no", "open to the app:", r.headers.get("access-control-allow-origin") || "no")).catch(e => console.log("report server:", e.message));   // a robot check here is GitHub's problem, not the app's
  await step("storm brief", async () => {
    await tool("brief", "Storm brief"); await page.getByRole("button", { name: "Send a link" }).waitFor(); await sleep(3); await shot("storm brief");
    await page.getByRole("button", { name: "Send a link" }).click(); await sleep(4); await shot("sharing the brief");
    const t = top(); if (t.includes(`${PKG}/.MainActivity`)) throw Error("Android's share screen didn't open: " + t);
    adb("input", "keyevent", "BACK"); await sleep(2); if (!top().includes(PKG)) throw Error("Back didn't return to the app");
  });
  await step("weather along the drive", async () => { await tool("drive", "Weather along your drive"); await driveTo("Rochester"); await shot("drive"); });
  await step("what changed", async () => { await tool("changed", "What changed"); await sleep(3); await shot("what changed"); });
  await step("report card", async () => { await tool("score", "Report card"); await sleep(5); await shot("report card"); });   // its numbers come from the site's data, which GitHub's machines may be refused
  await step("beach, sun and visibility", async () => {
    await tool("beach", "Beach and tides"); await sleep(5); await shot("beach");
    for (const [k, title] of [["sun", "Sunrise and sunset"], ["vis", "Visibility"]]) { await tab("today"); await page.locator(`#screen [data-sub="${k}"]`).first().click(); await page.getByRole("heading", { name: title }).first().waitFor(); await sleep(4); await shot(k); }
    await tab("more");
  });
  await step("timer", async () => {
    const asked = page.evaluate(end => webkit.messageHandlers.native.postMessage({ k: "timer", v: JSON.stringify({ id: "test|Test", title: "Test of the storm timer", town: "Buffalo, NY", label: "Ends in", done: "", end }) }), Date.now() + 42 * 60000);
    if (!await system(/^Allow$/)) throw Error("Android didn't ask about notifications");
    await asked; adb("cmd", "statusbar", "expand-notifications"); await sleep(3); await shot("timer"); adb("cmd", "statusbar", "collapse"); await sleep(1);
    if (!adb("dumpsys", "notification", "--noredact").includes("Test of the storm timer")) throw Error("no timer");
    await page.evaluate(() => webkit.messageHandlers.native.postMessage({ k: "timers", v: "" })); await sleep(2);
    if (/NotificationRecord\(.*tag=test\|Test/.test(adb("dumpsys", "notification", "--noredact").split("Notification List:")[1]?.split("mArchive")[0] || "")) throw Error("the timer didn't end");
  });
  await step("widget", async () => {
    await page.getByRole("button", { name: /Add the widget/ }).click();
    if (!await system(/^Add( to home screen| automatically)?$/i)) throw Error("Android didn't offer the widget");
    await sleep(20); adb("input", "keyevent", "HOME"); await sleep(3); await shot("widget");
    if (!adb("dumpsys", "appwidget").includes(`${PKG}/.TownWidget`) && !adb("dumpsys", "appwidget").includes("TownWidget")) throw Error("no widget");
  });
  await step("opened again", async () => {
    adb("am", "force-stop", PKG); page = await open();
    await see("Hour by hour"); await sleep(2); await shot("opened again");
    if (STORE) await page.reload();   // what it asked for before the test could answer
    await page.getByRole("button", { name: /How sure is the forecast/ }).first().click(); await see("Highs in the models"); await sleep(1); await shot("how sure");
  });
  // Pictures for the store, when android.yml is started by hand with towns that have weather: "Memphis,TN,35.15,-90.05;..."
  if (process.env.STORMS) await step("store pictures", async () => {
    adb("settings", "put", "global", "sysui_demo_allowed", "1");
    const demo = (...a) => adb("am", "broadcast", "-a", "com.android.systemui.demo", "-e", "command", ...a);
    demo("enter"); demo("clock", "-e", "hhmm", "0941"); demo("notifications", "-e", "visible", "false"); demo("battery", "-e", "level", "100", "-e", "plugged", "false");
    const at = async (n, st, la, lo) => {
      await page.evaluate(c => { localStorage.removeItem("cwxapp1.drive"); localStorage.setItem("cwxapp1", JSON.stringify({ city: c.n, mine: [c.n], places: { [c.n]: { id: c.n, ...c } } })); }, { n, st, la: +la, lo: +lo });
      await page.reload(); await see("Hour by hour"); await sleep(6);
    };
    const from = async k => { await tab("today"); await page.locator(`#screen [data-sub="${k}"]`).first().click(); await sleep(4); };
    await at("Truckee", "CA", 39.33, -120.18); await shot("store today"); await from("snow"); await shot("store snow");
    await at("Sacramento", "CA", 38.58, -121.49); await tool("drive", "Weather along your drive"); await driveTo("Reno"); await shot("store drive");
    await at("Miami Beach", "FL", 25.79, -80.13); await tool("beach", "Beach and tides"); await sleep(6); await shot("store beach");
    await at("Dallas", "TX", 32.78, -96.8); await tab("forecast"); await see("The week on one chart"); await sleep(5); await shot("store week");
    for (const c of process.env.STORMS.split(";")) {
      const [n, st, la, lo] = c.split(","); await at(n, st, la, lo);
      await tab("radar"); await page.getByText("Storm view").first().click(); await see(/latest/); await sleep(12); await shot(`store storm ${n}`);
      if (await page.locator(".stp").count()) { await page.locator(".stp").first().dispatchEvent("click"); await sleep(2); await shot(`store tap ${n}`); await page.locator('#sheet [data-act="close"]').first().click(); }
      await page.getByText("Radar + future").first().click(); await sleep(8);
      for (const h of [3, 12]) { await page.getByRole("button", { name: `${h} hr ahead` }).click(); await see(/model forecast/); await sleep(8); await shot(`store future ${h} ${n}`); }
    }
    demo("exit");
  });
  await step("my location", async () => {
    await tab("more"); await page.getByRole("button", { name: /^Places/ }).first().click();
    await page.getByRole("button", { name: "Use my location" }).first().click();
    if (!await system(/While using the app/i)) throw Error("Android didn't ask about location");
    const gps = setInterval(() => execFileSync("adb", ["emu", "geo", "fix", "-104.9903", "39.7392"]), 2000);   // a simulated phone only has a place while it is told one
    try { await see(/Denver/); } finally { clearInterval(gps); } await see("Hour by hour"); await sleep(6); await shot("my location");
  });
  await step("dark mode", async () => {
    await page.evaluate(() => document.querySelector('#tabs [data-tab="more"]').click()); await page.locator('[data-sub="settings"]').first().click();
    await page.getByRole("switch", { name: "Dark mode" }).click(); await tab("forecast"); await sleep(5); await shot("dark");
  });
  const crash = execFileSync("adb", ["logcat", "-d", "-b", "crash"], { encoding: "utf8" });
  if (crash.includes(PKG)) problems.push("the app crashed:\n" + crash);
  if (execFileSync("adb", ["logcat", "-d", "-s", "ActivityManager:E"], { encoding: "utf8", maxBuffer: 1e8 }).includes("ANR in " + PKG)) problems.push("the app froze");
  await device.close();
  if (problems.length) { console.log("\nPROBLEMS\n" + problems.join("\n")); process.exit(1); }
  console.log("All good.");
})().catch(e => { console.error(e); process.exit(1); });
