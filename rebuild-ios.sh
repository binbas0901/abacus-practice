#!/usr/bin/env bash
# One step to put today's work into the NATIVE iPad app (the App Store / TestFlight build).
# It pulls the latest code, bundles it into the native project, and opens Xcode.
# Then in Xcode:  press Run (to your iPad)  —or—  Product > Archive (for TestFlight).
#
# First time only: run `git pull` once to get this file, then use ./rebuild-ios.sh from then on.
set -euo pipefail
cd "$(dirname "$0")"

echo "==> Getting today's code (practice-redesign)…"
git checkout practice-redesign
# npm/Capacitor can normalize package.json and the lockfile locally, which would block the
# fast-forward pull. These are regenerated from the repo, so drop any stray local edits first.
git checkout -- package.json package-lock.json 2>/dev/null || true
git pull --ff-only origin practice-redesign

# Build tools (fast when already installed; only runs the first time)
if [ ! -d node_modules ]; then
  echo "==> Installing dependencies (first run only)…"
  npm install
fi

echo "==> Bundling the web app into the native project and opening Xcode…"
npm run cap:ios

ver=$(grep -o "APP_VERSION='[0-9.]*'" app.js | grep -o "[0-9][0-9.]*" | head -1)
echo
echo "==> Done. This is v${ver}."
echo "    In Xcode:  Run (play button) to install on your iPad,"
echo "               or Product > Archive to push a new TestFlight build."
echo "    On the iPad, the corner should read v${ver} — that's how you know it took."
