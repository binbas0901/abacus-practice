import Foundation
import AVFoundation

/// Keeps audio alive the way a professional media/learning app does.
///
/// A web page in a browser can't control the iOS audio session, so Safari suspends Web Audio when the app is
/// backgrounded or left idle — that's the "sound disappears, had to restart" bug. A NATIVE app owns the session:
/// a `.playback` category (spoken-audio mode) stays active through backgrounding, idle, the silent switch, phone
/// calls and Siri. On an interruption/route change/return-to-foreground we re-activate the session and call
/// `onShouldResume`, which the app wires to nudge the web layer to resume its AudioContext immediately.
///
/// This is the mechanism other iPad apps use to never drop audio. Integrated from AppDelegate (see CAPACITOR.md).
final class AudioSessionManager {
    static let shared = AudioSessionManager()

    /// Wired by AppDelegate to tell the web layer to resume (dispatches a window `audioSessionResume` event).
    var onShouldResume: (() -> Void)?

    private init() {}

    /// Call once at launch (application(_:didFinishLaunchingWithOptions:)).
    func configure() {
        let session = AVAudioSession.sharedInstance()
        do {
            // .playback: audio is a primary feature and must not be silenced by the Ring/Silent switch or idle.
            // .spokenAudio: tuned for speech (our number voice), and pauses nicely for other spoken audio.
            try session.setCategory(.playback, mode: .spokenAudio, options: [])
            try session.setActive(true)
        } catch {
            NSLog("[AudioSession] configure failed: \(error.localizedDescription)")
        }
        let nc = NotificationCenter.default
        nc.addObserver(self, selector: #selector(handleInterruption(_:)),
                       name: AVAudioSession.interruptionNotification, object: session)
        nc.addObserver(self, selector: #selector(handleRouteChange(_:)),
                       name: AVAudioSession.routeChangeNotification, object: session)
    }

    /// Call from applicationWillEnterForeground so sound is ready the instant the child reopens the app.
    func reactivate() {
        activate("foreground")
        onShouldResume?()
    }

    @objc private func handleInterruption(_ note: Notification) {
        guard let info = note.userInfo,
              let raw = info[AVAudioSessionInterruptionTypeKey] as? UInt,
              let type = AVAudioSession.InterruptionType(rawValue: raw) else { return }
        switch type {
        case .began:
            break // iOS paused us (call, Siri, another app). Nothing to do until it ends.
        case .ended:
            activate("interruption-ended")
            onShouldResume?()
        @unknown default:
            break
        }
    }

    @objc private func handleRouteChange(_ note: Notification) {
        // Headphones in/out, Bluetooth, etc. — keep the session active and let the web layer resume.
        activate("route-change")
        onShouldResume?()
    }

    private func activate(_ reason: String) {
        do { try AVAudioSession.sharedInstance().setActive(true) }
        catch { NSLog("[AudioSession] reactivate (\(reason)) failed: \(error.localizedDescription)") }
    }
}
