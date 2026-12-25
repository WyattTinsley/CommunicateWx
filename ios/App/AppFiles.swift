import UniformTypeIdentifiers
import WebKit

/// Answers app://local/... from the www folder in the app, and app://local/_maps/... from the map server.
final class AppFiles: NSObject, WKURLSchemeHandler {
    private static let maps = "https://maps.communicatewx.com/"
    private let www = Bundle.main.resourceURL!.appendingPathComponent("www").standardizedFileURL
    private var running: [ObjectIdentifier: URLSessionDataTask] = [:]   // main thread only

    func webView(_ w: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url else { return task.didFailWithError(URLError(.badURL)) }
        if url.path.hasPrefix("/_maps/") { return fetch(url, for: task) }
        let file = www.appendingPathComponent(url.path).standardizedFileURL
        guard file.path.hasPrefix(www.path + "/"), let data = try? Data(contentsOf: file) else {
            return send(Data(), 404, ["Content-Type": "text/plain"], url, to: task)
        }
        let type = UTType(filenameExtension: file.pathExtension)?.preferredMIMEType ?? "application/octet-stream"
        send(data, 200, ["Content-Type": type, "Content-Length": String(data.count)], url, to: task)
    }

    func webView(_ w: WKWebView, stop task: WKURLSchemeTask) {
        running.removeValue(forKey: ObjectIdentifier(task))?.cancel()
    }

    private func fetch(_ url: URL, for task: WKURLSchemeTask) {
        let rest = url.absoluteString.components(separatedBy: "/_maps/").dropFirst().joined(separator: "/_maps/")
        guard let real = URL(string: Self.maps + rest) else { return task.didFailWithError(URLError(.badURL)) }
        var request = URLRequest(url: real, timeoutInterval: 20)
        if let range = task.request.value(forHTTPHeaderField: "Range") { request.setValue(range, forHTTPHeaderField: "Range") }
        let id = ObjectIdentifier(task)
        let job = URLSession.shared.dataTask(with: request) { [weak self] data, response, error in
            DispatchQueue.main.async {
                // A stopped task must not be answered: WebKit raises an exception.
                guard let self, self.running.removeValue(forKey: id) != nil else { return }
                guard let data, let http = response as? HTTPURLResponse else { return task.didFailWithError(error ?? URLError(.badServerResponse)) }
                let type = http.value(forHTTPHeaderField: "Content-Type") ?? "application/octet-stream"
                self.send(data, http.statusCode, ["Content-Type": type, "Content-Length": String(data.count)], url, to: task)
            }
        }
        running[id] = job
        job.resume()
    }

    private func send(_ data: Data, _ status: Int, _ headers: [String: String], _ url: URL, to task: WKURLSchemeTask) {
        task.didReceive(HTTPURLResponse(url: url, statusCode: status, httpVersion: "HTTP/1.1", headerFields: headers)!)
        task.didReceive(data)
        task.didFinish()
    }
}
