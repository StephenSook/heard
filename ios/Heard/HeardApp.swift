import SwiftUI

@main
struct HeardApp: App {
    var body: some Scene {
        WindowGroup {
            RootView()
        }
    }
}

struct RootView: View {
    @AppStorage("heard.agreed.v1") private var agreed = false

    var body: some View {
        if agreed {
            ContentView()
        } else {
            FirstRunView(agreed: $agreed)
        }
    }
}
