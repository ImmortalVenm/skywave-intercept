#!/usr/bin/env bash
# Build dist/RadioDeck-<version>-Setup.exe with NSIS (sudo apt install nsis, or NSIS on Windows).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION="$(cat VERSION)"
mkdir -p dist
makensis -V2 -DVERSION="$VERSION" packaging/windows/radiodeck.nsi
ls -l "dist/RadioDeck-$VERSION-Setup.exe"
