# Opera Beta 104 patching and startup

These checks cover **104.0.5262.91143** (build 1910404306) and Morphe Manager 2.13.0. A failure inside Manager and a crash after the Opera splash screen require separate evidence.

## Trying v1.6.1

1. Preserve your existing browser data. Use a separate test device or isolated installation and confirm that the same stock build opens there first.
2. Start with the complete, unmodified APKM. Turn off **Strip unused native libraries** in Manager. The tested archive needs Android 10 or later and native 32-bit ARM support.
3. Clear the patch selection for this run and select **Startup diagnostics** alone. Leave **Ignore browser boot failures** and **Hide broken installation dialog** off so that Opera can report startup errors. Keep all 105-only options off.
4. Save the exported APK before installing. [Check the export](check-opera.md) using the checker on this branch. If it passes, test launch, page loading and a second launch after a force-stop.
5. If it closes, preserve the first exception or native crash signal before repeating. With diagnostics enabled, look for `Android/data/com.opera.browser.beta/files/vogelkop-diag.log` if accessible. With ADB, run `adb logcat -d -s VogelkopDiag AndroidRuntime libc DEBUG` after reproducing. Share only the relevant redacted lines for Opera Beta. A missing log is inconclusive.

### Verify a restart with ADB

On a dedicated ARM device, complete onboarding first. Connect the device and run the following command once for stock and again for each isolated test install. The script force-stops Opera Beta twice. It leaves the browser profile intact.

```bash
python3 tools/beta_browse.py DEVICE_SERIAL --version 104.0.5262.91143
```

The script checks the version name, build code, Android version and supported ABIs. A visible page writes a fresh marker to local storage. After a force-stop, a second page must read it back and report it to a loopback server. The second page receives a new URL and no copy of the expected marker. A stale request, missing marker or restarted foreground process fails the check. Omitting the version selects the Beta 105 test.

## What failed in Manager

On 28 December 2026 the Manager host ran the published v1.6.1 bundle against the complete 47-APK archive. All nine exact defaults applied. Each of the following additions failed individually. These options target Beta 105.1.5290.91889 and Stable 105.1.5290.92006. An override can still send them to the patcher on a different version.

| Addition | First failure on Beta 104 |
| --- | --- |
| Disable live scores by default | No matching configuration write for `live_scores_enabled` |
| Enable ad blocking on first use | No matching configuration write for `ad_blocking` |
| Hide VPN Pro banners | Unrecognized Pro banner layout |
| Local appearance without daily check-ins | Unrecognized appearance layout |

With all four selected, the live scores error occurred on both the full archive and the extracted base. The earlier v1.7.0 development build also failed on the full archive. This reproduces patch exceptions. A phone process termination could have other causes.

## What failed after export

The full archive contains a real 84,301,516-byte `lib/armeabi-v7a/libopera.so`. With ARM64 listed first, stripping left ARM64 placeholder libraries and removed the engine. Manager reported success. Separately, patching just the extracted base retained a required `base__density` split. The checker rejected both outputs. With stripping off, the merged diagnostics-only and default exports retained the original engine and its uncompressed 16 KiB alignment.

The original phone export and crash trace were unavailable. Neither packaging test establishes why a particular device closed at the splash screen. A separately distributed standalone APK may differ from the extracted base tested here.

## Candidate regression

The revised code checks the actual package and version before editing settings, banner hooks, appearance or Site Fixes. Manager logs a skip warning for each unsupported option. A skipped option makes no feature change. The catalog and release defaults are unchanged.

Run from the project root with Python 3.11+, Java 25, the official Manager 2.13.0 APK, the matching stock APKM and a freshly built candidate.

```bash
bash tools/test-beta104-manager.sh manager.apk stock.apkm candidate.mpp
```

The test compares defaults, defaults plus the four overrides, and defaults plus all ten 105-only overrides. It checks the terminal result, patch counts, skip warnings, 112 analytics rewrites, manifest flags, ZIP integrity, engine, DEX hashes and ad-blocking manifest. The stripping control must fail for a missing ARMv7 engine.

The local development bundle produced identical hashes for all ten DEX files and the ad-blocking manifest across those selections. The 2.13.0 host also completed all ten optional patches plus defaults on supported Beta 105 (17 selections) and Stable 105 (18 selections) without skip warnings. Host tests do not cover on-phone patching or Android launch. No candidate release was signed.
