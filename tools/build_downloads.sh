#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bt=$(ls -d "${ANDROID_HOME:?}"/build-tools/* | sort -V | tail -1)
sdk=$(ls -d "$ANDROID_HOME"/platforms/android-*/android.jar |sort -V |tail -1)
src=extensions/downloads/src/app/template/extension/downloads
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
javac --release 8 -d "$tmp/test" "$src/DownloadPolicy.java" tools/DownloadPolicyTest.java
java -cp "$tmp/test" app.template.extension.downloads.DownloadPolicyTest
javac --release 8 -cp "$sdk" -d "$tmp/classes" "$src"/*.java
"$bt/d8" --lib "$sdk" --min-api 26 --output "$tmp" "$tmp"/classes/app/template/extension/downloads/*.class
cp "$tmp/classes.dex" patches/src/main/resources/extensions/downloads.mpe
