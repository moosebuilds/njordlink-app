import SwiftUI
import WebKit

/// The boat's page, filling the screen. It keeps you signed in, and sends any other website to Safari.
struct BoatPage: UIViewControllerRepresentable {
    let page: URL
    let tries: Int
    @Binding var trouble: String?
    let said: (Said) -> Void

    /// What a page can ask of the app.
    enum Said {
        case change // back to the first screen
        case open(URL, again: URL) // from the start page: the owner's boat, and where to begin next time
    }

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeUIViewController(context: Context) -> Menu {
        let settings = WKWebViewConfiguration()
        settings.setURLSchemeHandler(PretendBoat(), forURLScheme: PretendBoat.scheme)
        let web = WKWebView(frame: .zero, configuration: settings)
        web.navigationDelegate = context.coordinator
        web.uiDelegate = context.coordinator
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.isOpaque = false
        web.backgroundColor = UIColor(named: "Page")
        web.allowsBackForwardNavigationGestures = true
        web.load(URLRequest(url: page))
        let menu = Menu(Frame(web))
        web.configuration.userContentController.add(menu, name: "menu")
        web.configuration.userContentController.add(context.coordinator, name: "start")
        context.coordinator.menu = menu
        context.coordinator.web = web
        return menu
    }

    func updateUIViewController(_: Menu, context: Context) {
        guard context.coordinator.parent.tries != tries else { return }
        context.coordinator.parent = self
        context.coordinator.web?.load(URLRequest(url: page))
    }

    /// Leaving a boat hangs up on it.
    static func dismantleUIViewController(_: Menu, coordinator: Coordinator) {
        coordinator.web?.stopLoading()
        coordinator.web?.configuration.userContentController.removeAllScriptMessageHandlers()
        coordinator.web?.loadHTMLString("", baseURL: nil)
    }

    /// Holds the page. The boat's own page has the whole screen; a sign-in page, which knows nothing of the clock, stays clear of it.
    final class Frame: UIView {
        let web: WKWebView
        var whole = true { didSet { if whole != oldValue { setNeedsLayout() } } }

        init(_ web: WKWebView) {
            self.web = web
            super.init(frame: .zero)
            addSubview(web)
        }

        required init?(coder: NSCoder) { fatalError("made in code") }

        override func layoutSubviews() { web.frame = whole ? bounds : bounds.inset(by: safeAreaInsets) }
        override func safeAreaInsetsDidChange() { setNeedsLayout() }
    }

    final class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
        var parent: BoatPage
        weak var menu: Menu?
        weak var web: WKWebView?
        init(_ parent: BoatPage) { self.parent = parent }

        /// Only a boat's page is listened to, and only the start page can name another.
        func userContentController(_: WKUserContentController, didReceive message: WKScriptMessage) {
            // The page that spoke, not web.url: that changes as soon as a page sets off for another.
            let from = message.frameInfo.request.url
            guard message.frameInfo.isMainFrame, Places.isBoat(from), let asks = message.body as? [String: Any] else { return }
            if asks["change"] as? Bool == true { return parent.said(.change) }
            guard Places.isStart(from), let open = place(asks["open"]), let again = place(asks["again"]) else { return }
            parent.said(.open(open, again: again))
        }

        private func place(_ words: Any?) -> URL? { (words as? String).flatMap(URL.init).flatMap { Places.isBoat($0) ? $0 : nil } }

        func webView(_ web: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy {
            guard let url = action.request.url, action.targetFrame?.isMainFrame ?? true, !Places.isBoat(url), !Places.isSignIn(url), url.scheme != "about" else { return .allow }
            if ["http", "https"].contains(url.scheme) { await UIApplication.shared.open(url) }
            return .cancel
        }

        func webView(_ web: WKWebView, didCommit _: WKNavigation!) {
            (web.superview as? Frame)?.whole = Places.isBoat(web.url)
            menu?.show([], lit: nil) // the new page says what it has
        }

        /// A link that asks for a new window opens in this one.
        func webView(_ web: WKWebView, createWebViewWith _: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures _: WKWindowFeatures) -> WKWebView? {
            web.load(action.request)
            return nil
        }

        func webView(_ web: WKWebView, didFailProvisionalNavigation _: WKNavigation!, withError error: Error) {
            let code = (error as NSError).code
            // Neither is trouble: a newer page took over, or a link went to Safari.
            if code != NSURLErrorCancelled && code != 102 { parent.trouble = error.localizedDescription }
        }

        /// iOS throws a page away when it runs short of memory.
        func webViewWebContentProcessDidTerminate(_ web: WKWebView) { web.reload() }
    }
}
