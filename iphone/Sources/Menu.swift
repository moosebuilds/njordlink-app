import UIKit
import WebKit

/// The phone's own glass menu. The page says which sections the boat has, and iOS draws them: at the foot of most phones,
/// and in the strip beside the clock on a folding phone. A press goes back to the page, which stays in charge of itself.
final class Menu: UITabBarController, UITabBarControllerDelegate, WKScriptMessageHandler {
    struct Section: Equatable { let id, label: String }

    private let holder: BoatPage.Frame
    private var sections: [Section] = []

    private static let icons = [
        "boat": "sailboat.fill", "power": "bolt.fill", "switches": "switch.2", "where": "map.fill",
        "engine": "engine.combustion.fill", "alerts": "bell.fill", "more": "ellipsis",
    ]

    init(_ holder: BoatPage.Frame) {
        self.holder = holder
        super.init(nibName: nil, bundle: nil)
        delegate = self
        tabBar.tintColor = UIColor(red: 0.62, green: 0.82, blue: 1, alpha: 1)
        show([], lit: nil)
    }

    required init?(coder: NSCoder) { fatalError("made in code") }

    /// The page tells us its sections, and which is up, whenever either changes.
    func userContentController(_: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, holder.whole, let said = message.body as? [String: Any], let tabs = said["tabs"] as? [[String: String]] else { return }
        show(tabs.compactMap { tab in tab["id"].flatMap { id in tab["label"].map { Section(id: id, label: $0) } } }, lit: said["lit"] as? String)
    }

    /// No sections, no menu: that's the first look, and signing in.
    func show(_ wanted: [Section], lit: String?) {
        if wanted != sections || viewControllers == nil {
            sections = wanted
            let pages = (wanted.isEmpty ? [Section(id: "", label: "")] : wanted).map { section in
                let page = UIViewController()
                page.view.backgroundColor = UIColor(named: "Page")
                let icon = Self.icons[section.id].flatMap { UIImage(systemName: $0) }
                page.tabBarItem = UITabBarItem(title: section.label, image: icon, selectedImage: icon)
                page.tabBarItem.accessibilityIdentifier = "menu-\(section.id)"
                return page
            }
            setViewControllers(pages, animated: false)
            setTabBarHidden(wanted.isEmpty, animated: false)
        }
        selectedIndex = sections.firstIndex { $0.id == lit } ?? 0
        hold()
    }

    /// The one page moves to whichever section is up.
    private func hold() {
        guard let view = selectedViewController?.view, holder.superview !== view else { return }
        holder.frame = view.bounds
        holder.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(holder)
    }

    func tabBarController(_: UITabBarController, didSelect chosen: UIViewController) {
        hold()
        guard let index = viewControllers?.firstIndex(of: chosen), sections.indices.contains(index) else { return }
        holder.web.callAsyncJavaScript("dispatchEvent(new CustomEvent('menu', { detail: id }))", arguments: ["id": sections[index].id], in: nil, in: .page)
    }
}
