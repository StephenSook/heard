import SwiftUI

@main
struct HeardApp: App {
    @AppStorage("heard.agreed.v1") private var agreed = false

    var body: some Scene {
        WindowGroup {
            if agreed {
                ContentView()
            } else {
                FirstRunView(agreed: $agreed)
            }
        }
    }
}
