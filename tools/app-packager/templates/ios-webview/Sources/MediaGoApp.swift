import AVFoundation
import SwiftUI

@main
struct MediaGoClientApp: App {
    init() {
        if AppConfig.backgroundAudio {
            do {
                let session = AVAudioSession.sharedInstance()
                try session.setCategory(.playback, mode: .default, options: [])
                try session.setActive(true)
            } catch {
                // Keep launching even if audio session activation is deferred
            }
        }
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .preferredColorScheme(.dark)
        }
    }
}
