# Opera Beta 105.1.5290.91889 and Morphe Manager 2.12.0

## Packaging checks on Modal

The network-isolated Java 25 sandbox used the original 47-APK archive, the host JAR extracted from Manager and the Android frameworks packaged in the same Manager APK. The SHA-256 pins for the archive, host and engine are in the test scripts. The simulated device listed ARM64 first and ARMv7 second. These checks end at the unsigned output.

| Selection | v1.5.0 | v1.6.0 | v1.6.1 |
| --- | --- | --- | --- |
| Each reported option separately | 4 passed | 4 passed | 4 passed |
| Four together | 4/4 | 4/4 | 4/4 |
| Thirteen without the four | 13/13 | 13/13 | 13/13 |
| All seventeen | 17/17 | 17/17 | 17/17 |
| Four with stripping enabled | Engine missing | Engine missing | Engine missing |

With stripping off, all 21 positive runs retained the stock ARMv7 engine and passed ZIP CRC validation. The three negative controls each produced a successful Manager event and an unusable output. The ARM64 folder contains placeholder libraries. Keep **Strip unused native libraries** off. This setting is off by default in Manager 2.12.0.

Manager reports standard output as warnings. All four selected patches completed. The four warnings came from two live score messages, one VPN Pro message and one local appearance message. Ad blocking emitted none. With the two recompiled JVM classes in a development bundle, the same four messages appeared at INFO level and the four-option run had no warnings. This change preserves patch exceptions. The development bundle is for host tests only.

## Release defaults matter

The 17-patch comparison deliberately holds patch names constant. It excludes two old startup hooks. A separate local replay with the same Manager host, stripping off and the default names from each tagged catalog gave different results.

| Bundle | Its own defaults | Defaults plus the four | Startup hooks selected by default |
| --- | --- | --- | --- |
| v1.5.0 | Failed (9 requested) | Failed (13 requested) | Hide broken installation dialog and Ignore browser boot failures |
| v1.6.0 | 8 passed | 12 passed | Hide broken installation dialog |
| v1.6.1 | 7 passed | 11 passed | Neither |

On v1.5.0, Ignore browser boot failures expected two failure announcements in MainLibraryBoot and found three. The failure reproduced without selecting any of the four optional features. This could explain a patching failure with defaults enabled. It does not identify the cause on a phone without its logs. The Beta 105 exclusion in v1.6.0 avoids this incompatible rewrite. v1.6.1 also preserves the stock installation warning. A boot error must remain visible.

## Check a Manager export before installing

Run with Python 3.11+ from the repository root. The optional device arguments are read from the intended test device.

    python3 tools/check_beta_startup.py /path/to/export.apk --device \
        "$(adb shell getprop ro.product.cpu.abi)" \
        "$(adb shell getprop ro.product.cpu.abilist32)" \
        "$(adb shell getprop ro.build.version.sdk)"

This checks the package, version code, stock manifest flags, engine digest, compression and 16 KiB ZIP alignment. A passing result cannot establish signature validity, successful engine loading or working browsing.

For the host regression with Java 25, run the following once per release.

    bash tools/test-beta-manager.sh /path/to/manager.apk /path/to/stock.apkm /path/to/bundle.mpp /path/to/patches-list.json

Use the catalog from the matching release tag. Without the fourth argument the script runs only common selections and the stripping control. A historical v1.5.0 run with its catalog must report the two failures above and return nonzero.

## Android validation

On Android 10 x86_64 in Modal, the official Manager application imported v1.5.0 and recognized the original APKM as build 1910506306. Simple mode recommended Beta 104. Expert mode displayed separate architecture and experimental version warnings. The progress report confirmed that libraries were kept. With only Disable live scores by default, Enable ad blocking on first use, Hide VPN Pro banners and Local appearance without daily check-ins selected, Manager reported 4/4 and signed a 157,055,604-byte APK in 3 minutes 33 seconds. The Android report listed four warnings. A copy exported through the system file picker inside the sandbox passed engine SHA-256, ZIP integrity, 16 KiB alignment and stock manifest checks. No browser startup pass is implied.

The stock app requests 32-bit ARM. The 18 checked Android 10 through 16 default and Google APIs ARM64 emulator images had empty 32-bit ABI lists. Modal did not offer nested virtualization for the workspace. Do not report a successful browser launch from an x86 emulator or from a foreground process alone.

On compatible hardware, use an isolated test profile. Launch stock first, finish onboarding, render a known page, force-stop the app, reopen and render another page. Repeat with the Manager export. Keep diagnostic logs private. If the splash persists, compare the first engine error, the installed ABI and the startup diagnostics before changing browser boot behavior.
