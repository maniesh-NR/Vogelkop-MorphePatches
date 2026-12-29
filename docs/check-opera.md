# Check an Opera APK before installation

Use Python 3.11 or newer from the root of the matching Vogelkop checkout. These commands read local files without installing the APK or contacting a server. They do not verify an APK signature or launch the browser.

## Check a Beta 104 or 105 export

Use the **single APK exported by Manager** for Beta 104.0.5262.91143 or 105.1.5290.91889. The original input to Manager must be the complete 47-APK archive. A split archive or an isolated base is unsuitable for this check.

```bash
python3 tools/check_opera.py export.apk --defaults
# For an export with the optional direct launch patch
python3 tools/check_opera.py export.apk --defaults --patch "Skip welcome screen"
```

For [Beta 104](beta-104-manager.md), leave the 105-only options off. On both Beta builds leave **Ignore browser boot failures** and **Hide broken installation dialog** off. The checker rejects an unsupported requested selection even when the candidate safely skips those edits. Use `--patch 'Startup diagnostics'` alone for a diagnostics-only run.

With the intended Android device connected, add its actual ABI and Android API level. Leave the second argument quoted even if it is empty.

```bash
python3 tools/check_opera.py export.apk --json --device \
  "$(adb shell getprop ro.product.cpu.abi)" \
  "$(adb shell getprop ro.product.cpu.abilist32)" \
  "$(adb shell getprop ro.build.version.sdk)"
```

The checker reads the manifest, checks the engine against its stock SHA-256, verifies uncompressed 16 KiB alignment and tests ZIP integrity. The APK is the artifact under inspection. APKM is the input format listed in the catalog.

| Finding | Next step |
| --- | --- |
| ARMv7 engine missing | Repatch the complete APKM with **Strip unused native libraries** off. ARM64 placeholders cannot run Opera. |
| ARM64-only phone | This build needs 32-bit ARM support. Changing the stripping setting cannot add it. |
| Missing splits, altered engine, unexpected flags or ZIP errors | Discard the export. Start with a clean complete input and check the new export before installation. |
| No device details | Device support remains untested. Verify Android 10 or later and native ARMv7 support. |
| Package checks passed | Check signing separately. On an isolated profile, compare stock and patched startup, page rendering and storage after a force-stop and relaunch. |

## Check a standalone input

```bash
python3 tools/check_opera.py stock.apk --defaults --json
python3 tools/check_opera.py stock.apk --patch 'External download manager'
```

For Stable, Mini and GX, use the original standalone APK. The checker compares stock markers and the file digest to the recorded snapshot for that browser. A different version can have exact patch targets and still require review because its digest differs. Only the Beta exports have a device ABI check.

The report separates exact defaults, optional patches and the selection you supply. Use `--defaults` to include defaults and repeat `--patch` for additional names. Omit both to leave the selection unspecified. The tool cannot recover which patches actually ran from an APK. Use the [Manager test](modal-beta-testing.md) for execution evidence.

Exit 0 means `static_checks_passed`. Exit 1 means `review` or `blocked`. Read the issues and actions before continuing. Launch remains untested in every offline report. Review any report before posting it publicly, especially text you entered as a patch name.
