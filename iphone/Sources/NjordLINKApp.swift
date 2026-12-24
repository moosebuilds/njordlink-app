import SwiftUI
import WebKit

@main
struct NjordLINKApp: App {
    @UIApplicationDelegateAdaptor(Delegate.self) private var delegate
    /// The page that's up, or nothing for the first screen.
    @State private var page: URL? = Places.kept
    @State private var signedIn = Places.kept != nil
    @State private var remembered = false // Viam knows somebody here, even if it's the wrong somebody
    @State private var trouble: String?
    @State private var tries = 0

    var body: some Scene {
        WindowGroup {
            ZStack {
                Color("Page").ignoresSafeArea()
                if let page {
                    // Edge to edge: the page keeps clear of the clock itself, and iOS puts the menu in the strip beside it.
                    BoatPage(page: page, tries: tries, trouble: $trouble, said: heard).ignoresSafeArea().id(page)
                    if let trouble { stuck(trouble) }
                } else {
                    Welcome(signedIn: signedIn, canSignOut: signedIn || remembered, own: { show(Places.start) }, pretend: { show(Places.pretend) }, signOut: signOut)
                        .task { await lookForSignIn() }
                }
            }
            .preferredColorScheme(.dark)
            // A long press on the app's icon gets here too, in case a boat's page has lost its own way back.
            .onReceive(NotificationCenter.default.publisher(for: Delegate.change)) { _ in show(nil) }
            .onAppear { if Delegate.asked { Delegate.asked = false; show(nil) } } // the long press is what opened the app
        }
    }

    private func show(_ next: URL?) {
        trouble = nil
        page = next
    }

    private func heard(_ said: BoatPage.Said) {
        switch said {
        case .change: show(nil)
        case let .open(boat, again):
            Places.kept = again
            signedIn = true
            show(boat)
        }
    }

    private func lookForSignIn() async {
        let kept = await WKWebsiteDataStore.default().httpCookieStore.allCookies()
        signedIn = Places.kept != nil || kept.contains { $0.name == "userToken" }
        remembered = !kept.isEmpty // Google's or Apple's too: they'd choose the same account again
    }

    private func signOut() {
        Places.kept = nil
        Task {
            let store = WKWebsiteDataStore.default(), all = WKWebsiteDataStore.allWebsiteDataTypes()
            await store.removeData(ofTypes: [WKWebsiteDataTypeCookies], modifiedSince: .distantPast)
            // Everything the sign-in sites kept goes. A boat's page keeps her name and the owner's own panels, so that stays.
            let signIns = await store.dataRecords(ofTypes: all).filter { !$0.displayName.hasSuffix("viamapplications.com") && $0.displayName != "pretend" }
            await store.removeData(ofTypes: all, for: signIns)
            signedIn = false
            remembered = false
        }
    }

    private func stuck(_ why: String) -> some View {
        VStack(spacing: 16) {
            Text("Can't reach your boat's page").font(.title2.weight(.semibold))
            Text(why).foregroundStyle(.secondary).multilineTextAlignment(.center)
            Button("Try again") { trouble = nil; tries += 1 }.buttonStyle(.borderedProminent).controlSize(.large)
            Button("Back to the start") { show(nil) }.controlSize(.large)
        }
        .padding(24)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color("Page").ignoresSafeArea())
    }
}

/// Listens for "Change boat" on the app's icon.
final class Delegate: NSObject, UIApplicationDelegate {
    static let change = Notification.Name("change-boat")
    static var asked = false

    func application(_: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        Self.asked = options.shortcutItem != nil
        let scene = UISceneConfiguration(name: nil, sessionRole: session.role)
        scene.delegateClass = SceneDelegate.self
        return scene
    }

    static func ask() { DispatchQueue.main.async { NotificationCenter.default.post(name: change, object: nil) } }
}

final class SceneDelegate: NSObject, UIWindowSceneDelegate {
    func windowScene(_: UIWindowScene, performActionFor _: UIApplicationShortcutItem) async -> Bool {
        Delegate.ask()
        return true
    }
}
