import SwiftUI

/// The first screen: the owner's own boat, or a pretend one for anybody.
struct Welcome: View {
    let signedIn: Bool
    let canSignOut: Bool
    let own: () -> Void
    let pretend: () -> Void
    let signOut: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 28) {
                VStack(alignment: .leading, spacing: 8) {
                    Image(systemName: "sailboat.fill").font(.system(size: 40)).foregroundStyle(Color(red: 0.62, green: 0.82, blue: 1)).accessibilityHidden(true)
                    Text("NjordLINK").font(.largeTitle.weight(.semibold))
                    Text("Your boat, on your phone.").font(.title3).foregroundStyle(.secondary)
                }
                choice("Got a NjordLINK box?", signedIn ? "Open my boat" : "Sign in with Viam",
                       signedIn ? "You're signed in on this phone." : "Viam is the account your box was set up with.", main: true, own)
                choice("Just looking?", "Look round a pretend boat", "No sign-in, and it works without internet.", main: false, pretend)
                if canSignOut { Button("Sign out", action: signOut).frame(minHeight: 44).accessibilityIdentifier("sign-out") }
            }
            .frame(maxWidth: 440, alignment: .leading)
            .padding(24)
            .frame(maxWidth: .infinity)
        }
        .scrollBounceBehavior(.basedOnSize)
        .background(Color("Page").ignoresSafeArea())
    }

    private func choice(_ ask: String, _ words: String, _ note: String, main: Bool, _ press: @escaping () -> Void) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(ask).font(.title2.weight(.medium))
            Group {
                if main { Button(action: press) { label(words) }.buttonStyle(.borderedProminent) }
                else { Button(action: press) { label(words) }.buttonStyle(.bordered) }
            }
            .controlSize(.large)
            .accessibilityIdentifier(main ? "own-boat" : "pretend-boat")
            Text(note).font(.subheadline).foregroundStyle(.secondary)
        }
    }

    private func label(_ words: String) -> some View { Text(words).font(.headline).frame(maxWidth: .infinity, minHeight: 32) }
}
