# Wrap Bix Abacus as a native iPad app — Mac runbook

The app is already wrap-ready. These are the exact steps to run **on your Mac**. Copy-paste, top to bottom.
Everything here uses the existing web code — no rewrite. The service worker auto-skips in the native app (it serves
from `capacitor://localhost`, not http), so nothing to change there.

Repo: `binbas0901/abacus-practice`, branch `practice-redesign` (this is the v2.0.x app). June's live app at the repo
root on `main` is never touched.

---

## Step 0 — Check Xcode (decides Capacitor 7 vs 8)

```bash
xcodebuild -version
```
- **Xcode 26 or newer** → use **Capacitor 8** (simplest: no CocoaPods, uses Swift Package Manager).
- **Xcode 16–25** → use **Capacitor 7** (works great; may prompt to install CocoaPods — `sudo gem install cocoapods` if asked).

Also make sure you have Node 22+ (`node -v`; if not, install from nodejs.org or `brew install node`) and the command
line tools (`xcode-select --install`).

## Step 1 — Get the code

```bash
git clone https://github.com/binbas0901/abacus-practice.git
cd abacus-practice
git checkout practice-redesign
```
(If you already have it: `git checkout practice-redesign && git pull`.)

## Step 2 — Install Capacitor (pick the line for your Xcode)

```bash
npm install                          # sets up package.json scripts

# Xcode 26+ :
npm install @capacitor/core@8 @capacitor/ios@8
npm install -D @capacitor/cli@8

# — OR — Xcode 16–25 :
# npm install @capacitor/core@7 @capacitor/ios@7
# npm install -D @capacitor/cli@7
```

## Step 3 — Build the native project and open Xcode

```bash
npm run cap:prep        # copies the app's served files into cap-www/
npx cap add ios         # creates the native iOS project (first time only)
npx cap sync ios        # copies the web bundle in
npx cap open ios        # opens the project in Xcode
```
`capacitor.config.json` is already set: appId `com.bixabacus.app`, appName **Bix Abacus**, webDir `cap-www`.
Change the appId now if you want a different bundle id — **but never change it after you first ship** (storage is
scoped to it).

## Step 3.5 — Keep audio alive (native audio session) — REQUIRED, do once

This is why professional audio apps never lose sound on background/idle, and a browser does: the native app owns the
iOS **audio session**. Without this, Web Audio in the WebView gets suspended and the number voice disappears until a
restart. Do this once after `cap add ios`; it survives future `cap sync`/`cap copy`.

1. In Xcode's Project navigator, drag **`native/ios/AudioSessionManager.swift`** (from this repo) into the **App**
   group. Check **"Copy items if needed"** and the **App** target. (Or in Finder, copy it into `ios/App/App/`.)

2. Open **`ios/App/App/AppDelegate.swift`** and make three edits:

   At the top, with the other imports:
   ```swift
   import AVFoundation
   ```
   Inside `application(_:didFinishLaunchingWithOptions:)`, **before** `return true`:
   ```swift
   AudioSessionManager.shared.onShouldResume = { [weak self] in
       DispatchQueue.main.async {
           guard let vc = self?.window?.rootViewController as? CAPBridgeViewController else { return }
           vc.webView?.evaluateJavaScript("window.dispatchEvent(new Event('audioSessionResume'))",
                                          completionHandler: nil)
       }
   }
   AudioSessionManager.shared.configure()
   ```
   Add this method to the `AppDelegate` class (anywhere inside the class body):
   ```swift
   func applicationWillEnterForeground(_ application: UIApplication) {
       AudioSessionManager.shared.reactivate()
   }
   ```

That's it. The session is `.playback`/spoken-audio, so audio stays alive through backgrounding, idle, the silent
switch, calls and Siri; on return/interruption-end it re-activates and tells the web layer to resume. The web app
already listens for that `audioSessionResume` event (and self-heals on its own as a backstop), so no web change is
needed. Do **not** add the "audio" UIBackgroundMode — we don't play in the background, and it complicates review.

## Step 4 — Run it on the iPad (free, proves it works)

1. Plug the iPad into the Mac with USB (first time must be wired).
2. In Xcode: **Settings → Accounts**, add your Apple ID (a free "Personal Team" is created).
3. Select the **App** target → **Signing & Capabilities** → check **Automatically manage signing**, set **Team** to
   your Personal Team.
4. Pick the iPad as the run destination (top bar) → press **▶ Run**.
5. First launch is blocked as "untrusted developer." On the iPad: **Settings → General → VPN & Device Management →
   [your Apple ID] → Trust** (the iPad must be online).

> Free signing expires after **7 days** — the app stops opening until you re-run from Xcode. That's expected; this
> step is just to confirm it runs. For a lasting install, do Step 5.

## Step 5 — Lasting install (when ready): $99 Apple Developer Program

Enroll at developer.apple.com ($99/year). Then profiles last ~1 year and you can deploy without re-signing weekly.
Easiest for family + the other kids:

- **Internal TestFlight:** in Xcode, **Product → Archive → Distribute App → App Store Connect**; add the iPad's Apple
  ID as an internal tester in App Store Connect; the family installs from the free **TestFlight** app. Re-upload
  roughly every ~90 days. (Internal testers skip beta review.)
- Or **Ad-hoc**: register the iPad's UDID, **Archive → Distribute → Ad Hoc**, install the `.ipa` via Xcode/Apple
  Configurator. Good ~1 year.

The App Store submission later reuses this same account and archive flow.

---

## Updating the app after code changes

```bash
git pull                  # get the latest app code
npm run cap:copy          # re-prep + copy into the native project
# then in Xcode: ▶ Run (or Archive for TestFlight)
```

## Next step after it runs: make saved data bullet-proof

iOS can evict web storage (localStorage/IndexedDB) under disk pressure, and this app saves **progress, settings, and
recorded family voices**. Once the basic wrap runs, the follow-up is to mirror that data to native storage and add an
export/import. Ping me and I'll wire it up:

```bash
npm install @capacitor/preferences @capacitor/filesystem
```

## Things to verify on-device (no official docs guarantee these)
- Progress + recorded voices survive after installing a **new build** over the old one.
- Audio still plays after backgrounding/returning and after a long idle on the Listening screen (native audio session
  from Step 3.5 keeps it alive; the web layer resumes as a backstop). Also check: audio recovers after a phone call /
  Siri interruption, and after plugging/unplugging headphones.
