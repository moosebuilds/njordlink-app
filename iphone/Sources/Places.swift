import Foundation

/// The addresses the app may show, and the one it starts at next time.
enum Places {
    /// The boat that comes with the app. It needs no internet and no sign-in.
    static let pretend = URL(string: "\(PretendBoat.scheme)://pretend/index.html")!

    /// Where the owner signs in and their boat is found. `-start <address>` at launch tries another.
    static var start: URL {
        let asked = UserDefaults.standard.string(forKey: "start")
        return (asked ?? Bundle.main.object(forInfoDictionaryKey: "StartPage") as? String).flatMap(URL.init) ?? pretend
    }

    /// Signing in to Viam passes through these.
    private static let signIn = ["viam.com", "accounts.google.com", "appleid.apple.com", "github.com"]

    /// The start page's own site. Nothing else may tell the app which boat to open.
    static func isStart(_ url: URL?) -> Bool {
        url?.host()?.lowercased() == start.host()?.lowercased() && url?.scheme?.lowercased() == start.scheme?.lowercased()
    }

    /// The start page and what's beside it, a page an owner's agent handed to Viam, or the pretend boat.
    static func isBoat(_ url: URL?) -> Bool {
        guard let url, let host = url.host()?.lowercased() else { return false }
        if url.scheme == PretendBoat.scheme { return true }
        if isStart(url) { return true }
        return url.scheme == "https" && host.wholeMatch(of: /njordlink_[a-z0-9-]+\.viamapplications\.com/) != nil
    }

    static func isSignIn(_ url: URL) -> Bool {
        guard url.scheme == "https", let host = url.host()?.lowercased() else { return false }
        return host.hasSuffix(".viamapplications.com") || signIn.contains { host == $0 || host.hasSuffix("." + $0) }
    }

    /// The owner's boat, kept for next time.
    static var kept: URL? {
        get { UserDefaults.standard.url(forKey: "boat").flatMap { isBoat($0) ? $0 : nil } }
        set { UserDefaults.standard.set(newValue, forKey: "boat") }
    }
}
