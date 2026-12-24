import UniformTypeIdentifiers
import WebKit

/// Hands the web view the copy of the page that's inside the app. A page can't load its own scripts from a plain file.
final class PretendBoat: NSObject, WKURLSchemeHandler {
    static let scheme = "njordlink"
    private let folder = Bundle.main.url(forResource: "web", withExtension: nil)

    func webView(_: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url, let folder else { return task.didFailWithError(URLError(.badURL)) }
        let file = folder.appending(path: url.path()).standardizedFileURL
        let home = folder.standardizedFileURL.path()
        guard file.path().hasPrefix(home.hasSuffix("/") ? home : home + "/"), let data = try? Data(contentsOf: file) else {
            return task.didFailWithError(URLError(.fileDoesNotExist))
        }
        let kind = file.pathExtension == "js" ? "text/javascript" : UTType(filenameExtension: file.pathExtension)?.preferredMIMEType ?? "application/octet-stream"
        let headers = ["Content-Type": kind.hasPrefix("text/") ? kind + "; charset=utf-8" : kind, "Content-Length": "\(data.count)"]
        task.didReceive(HTTPURLResponse(url: url, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: headers)!)
        task.didReceive(data)
        task.didFinish()
    }

    func webView(_: WKWebView, stop _: WKURLSchemeTask) {}
}
