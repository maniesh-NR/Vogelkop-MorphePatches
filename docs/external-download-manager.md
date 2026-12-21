# External download manager for Opera Stable

This experimental patch is off by default. It targets the official ARM64 APKs for Opera Stable 103.3.5234.91185 and 105.1.5290.92006. The published v1.3.0 bundle predates this feature.

## Using the download sheet

1. Install ADM or 1DM from a trusted source and select **External download manager** when patching Opera.
2. Leave Opera's download confirmation enabled. Open a direct public file, such as a PDF or ZIP.
3. On the save sheet, tap **Download with Opera** and select the manager. Check the site name and tap **Remember** only for public downloads.
4. Confirm the download as usual. Future eligible downloads from that same scheme and host go to the saved app on confirmation. A different host or scheme keeps its own choice.
5. Select **Opera** to restore the built-in downloader for that site or **Reset all sites** to clear all saved choices.

The control is in the download sheet. There is no global Settings page. Silent transfers that skip this sheet are outside the patch.

## Data and compatibility

The handoff uses a package-targeted Android `ACTION_SEND` with a plain text URL and an optional filename as the title. The receiver controls whether it starts a transfer or prompts again. Android accepting the intent does not prove the manager downloaded the file.

Only use this for public files. The patch cannot tell whether a simple-looking URL needs a login or carries private data in its path. It never reads or forwards cookies, referrers or authorization headers. Links with credentials, query strings, fragments, encoded paths or explicit ports stay in Opera. Private and unidentified browser profiles are excluded. If Android reports no receiving activity, Opera handles the download.

## Development checks

Run `bash tools/build_downloads.sh` with an Android SDK and JDK installed. This runs the URL policy tests and rebuilds the embedded DEX. The Kotlin patch checks the expected class, signatures, register counts and URL read before adding its hooks.

The Android fixture is for a clean emulator with neither manager installed. It captures both targeted intents locally and checks the real missing-activity path, default behavior, repeated handoff, private profiles and reset. It does not use a real account or contact an external server.

```sh
bash tools/build_download_smoke.sh "$PWD/smoke.apk"
adb install smoke.apk
adb shell am start -W -n app.template.extension.downloads/.DownloadSmoke
adb logcat -d -s VogelkopTest AndroidRuntime
adb uninstall app.template.extension.downloads
```
