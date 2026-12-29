# Opera Beta 104 patching and startup

These checks cover **104.0.5262.91143** (build 1910404306) and Morphe Manager 2.13.0. A failure inside Manager and a crash after the Opera splash screen require separate evidence.

## Testing v1.7.2-rc.1

Reset saved patch selections. Start with the six defaults and **Skip welcome screen**.
Leave **Force ARMv7 engine on Beta 104**, native library stripping, signature spoofing
and the two startup overrides off. Test a fresh profile without deleting existing
browser data. Open google.com and try a second launch after a force-stop.

The two optional settings patches now recognize build 1910404306. The patched
constructor sets ad blocking on and live scores and odds off when selected.
The Beta 104 refresh handler is `Lxnh;->u(Lwnh;)V`. Only the corresponding
default writes are skipped. Check that changing the options in the browser still
persists after relaunch. VPN Pro and local appearance remain limited to 105.

The Manager 2.13.0 host exported defaults plus both settings and Skip welcome screen.
The output retained all 49,622 input classes once, the original Application hierarchy
and all 18 native libraries byte for byte. A test-signed APK passed signature and
16 KiB alignment checks. Physical startup, page loads and preferences remain unverified.

## Skip welcome screen

In the preview, select **Skip welcome screen** in Manager before patching. Keep **Ignore browser boot failures** and **Hide broken installation dialog** off, including in saved selections. On Beta, use the complete APKM and turn off **Strip unused native libraries**.

| Input | Exact versions |
| --- | --- |
| Opera Stable standalone APK | 103.3.5234.91185 and 105.1.5290.92006 |
| Opera Beta APKM | 104.0.5262.91143 and 105.1.5290.91889 |
| Opera GX standalone APK | 3.3.19 |
| Opera Mini standalone APK | 99.8.2254.3041 and 99.9.2254.3456 |

Other versions, including GX 3.3.18, retain their original startup flow. The exact targets are intentional because initial setup and content activity layouts can change between releases.

The option selects the browser's existing direct startup route. Stable and Beta bypass the welcome activity in the launcher and link dispatcher. GX stays in MainActivity with the original incoming intent. Mini selects the existing no-onboarding-fragment and content-activity paths. Mini still needs native device validation because its startup also coordinates background engine initialization. The patch adds no acceptance or data-sharing writes. It leaves language installation, engine startup and failure reporting intact. Users who want to review setup choices should leave it off. The operating system can still briefly display a launch icon.

In the Android 14 comparison on Beta 104, the default export showed the purple welcome screen behind the installation warning. Enabling the option removed the purple screen and terms text. The warning remained because the test device lacked a compatible engine ABI. [See the candidate results](v1.7.0-testing.md#pr-17-verification).

On Android 14, a clean patched GX 3.3.19 install opened its start page without setup, loaded `https://www.google.com/` in its own address bar and restored the Google page after force-stop and relaunch. See the [new verification results](v1.7.0-testing.md#direct-launch-and-public-web-test).

On a compatible device, try a clean profile, then open a link from another app. Confirm that the start page and link load without the welcome flow. Verify page storage after a force-stop. If an engine error appears, check the APK and supported ABIs. Skipping the welcome flow cannot make a missing native library load.

## Trying v1.6.1

1. Preserve your existing browser data. Use a separate test device or isolated installation and confirm that the same stock build opens there first.
2. Start with the complete, unmodified APKM. Turn off **Strip unused native libraries** in Manager. The tested archive needs Android 10 or later and native 32-bit ARM support.
3. Clear the patch selection for this run and select **Startup diagnostics** alone. Leave **Ignore browser boot failures** and **Hide broken installation dialog** off so that Opera can report startup errors. Keep all 105-only options off.
4. Save the exported APK before installing. [Check the export](check-opera.md) using the checker on this branch. If it passes, test launch, page loading and a second launch after a force-stop.
5. If it closes, preserve the first exception or native crash signal before repeating. With diagnostics enabled, look for `Android/data/com.opera.browser.beta/files/vogelkop-diag.log` if accessible. With ADB, run `adb logcat -d -s VogelkopDiag AndroidRuntime libc DEBUG` after reproducing. Share only the relevant redacted lines for Opera Beta. A missing log is inconclusive.

### Verify a restart with ADB

On a dedicated ARM device, complete onboarding if it appears. With **Skip welcome screen** selected, confirm the browser opens directly. Connect the device and run the following command once for stock and again for each isolated test install. The script force-stops Opera Beta twice. It leaves the browser profile intact.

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

## Startup comparison on Revyl

The first device was an Android 14 x86_64 emulator with ARM64 translation and no 32-bit ABI. The pinned Beta engine needs ARMv7. This comparison deliberately exercises a failed engine start.

| Test install | Observed outcome |
| --- | --- |
| Manager merge without patches, re-signed for testing | Opera showed its broken-installation warning. This control differs from the vendor-signed split install. |
| Nine defaults before the startup change | Closed at launch with a main-thread `UnsatisfiedLinkError` in `J.N.MyVr3B5e`. The stack passed through `djf.onSuccess` from the boot coordinator. The v1.6.1 and earlier PR exports matched byte for byte under the same test certificate. |
| Same build with both startup overrides off | Opera showed the warning again. |
| Seven defaults with the revised startup and diagnostics code | Clean start and relaunch both showed the warning. No repeat of that JNI error or the logger exceptions in the captured logs. |

The old failure override told the browser to call native code after the engine failed to start. Beta now keeps the original failure callbacks and dialog. Manager filters both retired patches when it sees a Beta package. A second package check protects callers that execute patches directly.

The old diagnostic extension failed to initialize on `kotlin.Unit.INSTANCE` and could fail again writing the log through `kotlin.io.CloseableKt`. The revised extension uses Java locking and file APIs. The DEX check rejects Kotlin method and field owners. A runtime breadcrumb records process bitness and the available 32-bit ABIs. These logger failures were separate from the fatal JNI exception.

**The Galaxy A50 cause remains unconfirmed.** The emulator cannot load the required engine. A visible warning on this device establishes the failure behavior only. Confirm stock and patched startup, browsing and restart on a compatible phone before claiming a device fix.

## Candidate regression

The revised code checks the actual package and version before editing settings, banner hooks, appearance or Site Fixes. Manager logs a skip warning for each unsupported option. A skipped option makes no feature change. The two startup overrides no longer target Beta. This leaves six defaults on 104 after making signature spoofing and Force ARMv7 optional. The Beta 104 signature guard also applies to forced selections. Both overrides are also off by default on Stable. **Skip welcome screen** is a separate opt-in entry.

Run from the project root with Python 3.11+, Java 25, the official Manager 2.13.0 APK, the matching stock APKM and a freshly built candidate.

```bash
bash tools/test-beta104-manager.sh manager.apk stock.apkm candidate.mpp
```

The test compares defaults, the two supported settings, all four reported options, all ten snapshot options, and a restored selection requesting both retired startup patches alongside the four reported options. It checks the terminal result, patch counts, skip warnings, 112 analytics rewrites, manifest flags, ZIP integrity, engine, DEX hashes and ad-blocking manifest. A separate export with **Skip welcome screen** must take the direct route in both startup activities and retain the original preference check. The stripping control must fail for a missing ARMv7 engine.

An earlier development bundle produced identical hashes for all ten DEX files and the ad-blocking manifest across those selections. The 2.13.0 host also completed all ten optional patches plus defaults on supported Beta 105 (17 selections) and Stable 105 (18 selections) without skip warnings. The current [Android bundle results](v1.7.0-testing.md) cover the new optional route separately. Host tests do not cover on-phone patching or Android launch. The current matrix also checks unmodified native libraries by default, the separate ARMv7 opt-in and forced signature selection.
