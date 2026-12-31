import SafariServices
import StoreKit
import WebKit
import WidgetKit

/// Shows the phone app packed in www/ and gives it the iPhone parts a web page can't use here.
final class WebController: UIViewController, WKNavigationDelegate, WKUIDelegate, UIScrollViewDelegate, WKScriptMessageHandlerWithReply {
    private static let home = URL(string: "app://local/index.html")!
    private static let site = "https://communicatewx.com"
    private let locator = Locator()
    private var lightBar = true { didSet { setNeedsStatusBarAppearanceUpdate() } }
    private var web: WKWebView!

    override var preferredStatusBarStyle: UIStatusBarStyle { lightBar ? .lightContent : .darkContent }

    // The first line stops phone.js from opening app-added.html, which counts home screen installs of the web app.
    private static let bridge = """
    try{localStorage.setItem("cwxapp1.added","ios")}catch(e){}
    {const ask=(k,v)=>webkit.messageHandlers.native.postMessage({k,v});
    Object.defineProperty(navigator,"geolocation",{value:{getCurrentPosition:(ok,no)=>ask("gps","").then(p=>ok({coords:{latitude:p[0],longitude:p[1]}}),()=>no&&no({code:1}))}});
    navigator.share=d=>ask("share",[d.text,d.url].filter(Boolean).join(" "));
    addEventListener("DOMContentLoaded",()=>{const a=document.querySelector("#app"),
      bar=()=>ask("bar",a.dataset.dark==="1"||["today","radar"].includes(a.dataset.scr)?"light":"dark");
      new MutationObserver(bar).observe(a,{attributes:true,attributeFilter:["data-scr","data-dark"]});bar()})}
    """

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(named: "Navy")
        let config = WKWebViewConfiguration()
        config.setURLSchemeHandler(AppFiles(), forURLScheme: "app")
        config.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "native")
        config.userContentController.addUserScript(WKUserScript(source: Self.bridge, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web = WKWebView(frame: view.bounds, configuration: config)
        web.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        web.isOpaque = false
        web.backgroundColor = view.backgroundColor
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.scrollView.bounces = false
        web.scrollView.delegate = self
        web.navigationDelegate = self
        web.uiDelegate = self
        view.addSubview(web)
        web.load(URLRequest(url: Self.home))
    }

    /// The page never moves as a whole; its parts scroll by themselves. Without this the keyboard pushes the town box off the top of the screen.
    func scrollViewDidScroll(_ s: UIScrollView) { if s.contentOffset != .zero { s.contentOffset = .zero } }

    func userContentController(_ c: WKUserContentController, didReceive message: WKScriptMessage, replyHandler: @escaping (Any?, String?) -> Void) {
        let body = message.body as? [String: String]
        let value = body?["v"] ?? ""
        switch body?["k"] {
        case "gps":
            locator.find { place in
                if let place { replyHandler([place.latitude, place.longitude], nil) } else { replyHandler(nil, "no location") }
            }
        case "share":
            present(UIActivityViewController(activityItems: [value], applicationActivities: nil), animated: true)
            replyHandler(nil, nil)
        case "file":   // a backup: {n: file name, t: its text}
            guard let o = try? JSONDecoder().decode([String: String].self, from: Data(value.utf8)), let text = o["t"] else { return replyHandler(nil, "no file") }
            let file = FileManager.default.temporaryDirectory.appendingPathComponent((o["n"] ?? "backup.json").replacingOccurrences(of: "/", with: "-"))
            do { try Data(text.utf8).write(to: file) } catch { return replyHandler(nil, "not saved") }
            present(UIActivityViewController(activityItems: [file], applicationActivities: nil), animated: true)
            replyHandler(nil, nil)
        case "timer":
            Timers.start(value) ? replyHandler(nil, nil) : replyHandler(nil, "not started")
        case "timers":   // ids still in force, one per line
            Timers.tidy(keep: value.components(separatedBy: "\n"))
            replyHandler(nil, nil)
        case "town":
            let town = try? JSONDecoder().decode(Town.self, from: Data(value.utf8))
            if town != Town.saved {
                Town.saved = town
                WidgetCenter.shared.reloadAllTimelines()
            }
            replyHandler(nil, nil)
        case "push":
            Push.shared.address { $0.map { replyHandler($0, nil) } ?? replyHandler(nil, "no") }
        case "signup", "remove":
            Push.shared.send(body?["k"] ?? "", value) { $0 ? replyHandler(nil, nil) : replyHandler(nil, "not saved") }
        case "ready":
            Push.shared.opened = { [weak self] place in self?.web.callAsyncJavaScript("cwxOpen(place)", arguments: ["place": place], in: nil, in: .page) }
            replyHandler(nil, nil)
        case "phone-settings":
            if let url = URL(string: UIApplication.openNotificationSettingsURLString) { UIApplication.shared.open(url) }
            replyHandler(nil, nil)
        case "store":   // the App Store country: outside tips are only allowed in the US store (App Review Guideline 3.1.1(a))
            Task { replyHandler(await Storefront.current?.countryCode ?? "", nil) }
        #if PLUS
        case "plus-prices", "plus-buy", "plus-now", "plus-restore", "plus-manage", "plus-web":
            let kind = body?["k"]
            Task { @MainActor in
                do {
                    switch kind {
                    case "plus-prices": replyHandler(try await Plus.prices(), nil)
                    case "plus-buy": replyHandler(try await Plus.buy(value), nil)
                    case "plus-now": replyHandler(await Plus.now() ?? "", nil)
                    case "plus-web": replyHandler(try await Plus.signIn(value, over: self.view.window), nil)
                    case "plus-restore": replyHandler(try await Plus.restore() ?? "", nil)
                    default: try await Plus.manage(in: self.view.window?.windowScene); replyHandler(nil, nil)
                    }
                } catch { replyHandler(nil, (error as? Plus.Problem)?.rawValue ?? "store") }
            }
        #endif
        case "bar":
            lightBar = value == "light"
            replyHandler(nil, nil)
        default:
            replyHandler(nil, "unknown")
        }
    }

    // Every link leaves the packed app: website pages (snow.html and so on) open from communicatewx.com, on top of the app.
    func webView(_ w: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        #if PLUS   // the CW One tab's map, in its own frame
        if action.targetFrame?.isMainFrame == false, action.request.url?.scheme == Self.home.scheme, action.request.url?.path == "/onemap.html" { return decisionHandler(.allow) }
        #endif
        guard let url = action.request.url, url.path != Self.home.path || url.scheme != Self.home.scheme else { return decisionHandler(.allow) }
        decisionHandler(.cancel)
        open(url)
    }

    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url { open(url) }
        return nil
    }

    private func open(_ url: URL) {
        if url.scheme == "mailto" { return UIApplication.shared.open(url) }
        guard presentedViewController == nil else { return }
        let target = url.scheme == Self.home.scheme ? URL(string: Self.site + url.path) : url
        if let target, target.scheme == "https" { present(SFSafariViewController(url: target), animated: true) }
    }

    // iOS can close the page's process to free memory while the app is in the background.
    func webViewWebContentProcessDidTerminate(_ w: WKWebView) { w.load(URLRequest(url: Self.home)) }
}
