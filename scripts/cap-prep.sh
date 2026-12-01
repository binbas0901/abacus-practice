#!/usr/bin/env bash
# cap-prep.sh — assemble a clean web bundle for Capacitor.
#
# The app is served from the repo ROOT on GitHub Pages, but Capacitor needs a folder that holds ONLY the files the
# app actually serves (no tests, tooling, node_modules, native project, docs). This copies the served files into
# cap-www/ (the webDir in capacitor.config.json), which Capacitor then bundles into the iOS app.
#
# Run it any time the app code changes, before `npx cap sync` / `npx cap copy`:  npm run cap:prep
set -euo pipefail
cd "$(dirname "$0")/.."

OUT="cap-www"
rm -rf "$OUT"
mkdir -p "$OUT"

# Copy everything at the repo root EXCEPT dev/build/native/docs, preserving subfolders (look/, audio/, ...).
# tar is available on macOS (bsdtar) and Linux; its --exclude keeps this dependency-free.
tar -cf - \
  --exclude='./.git' \
  --exclude='./node_modules' \
  --exclude='./ios' \
  --exclude='./android' \
  --exclude="./$OUT" \
  --exclude='./scripts' \
  --exclude='./tests' \
  --exclude='./tools' \
  --exclude='./lessonvoice' \
  --exclude='./preview' \
  --exclude='./research_notes' \
  --exclude='./reports' \
  --exclude='./package.json' \
  --exclude='./package-lock.json' \
  --exclude='./capacitor.config.json' \
  --exclude='./.gitignore' \
  --exclude='*.md' \
  . | tar -xf - -C "$OUT"

echo "cap-prep: web bundle ready in $OUT/ ($(find "$OUT" -type f | wc -l | tr -d ' ') files)"
[ -f "$OUT/index.html" ] || { echo "ERROR: $OUT/index.html missing — check the repo root"; exit 1; }
