# Episode: Beta 104 Manager selection and export checks (2026-12-28)

## Context

- Beta 104.0.5262.91143, repeated Manager patch failures followed by a separate launch failure.

## What happened

- Reproduced each of the four incompatible selections using the published v1.6.1 bundle and Manager 2.13.0 host.
- Added early package and version checks for the ten snapshot options. Verified matching DEX files and ABP manifest on Beta 104 and exercised supported 105 builds.
- Extended the offline checker to reject missing splits and a missing or altered Beta 104 ARMv7 engine.

## Outcome / handoff

- Reproduced a failed boot followed by an invalid JNI call on a 64-bit-only Android 14 emulator. Preserved Beta failure callbacks and the warning. Removed Kotlin runtime member dependencies from the diagnostics DEX.
- [Checks and limits](../../../docs/beta-104-manager.md). No Galaxy A50 trace or verified native ARM launch. No release, signing or Actions changes.

## 29 December follow-up

- Added **Skip welcome screen** for both launcher and incoming-link startup. Validated the two branches on eight Manager exports. The optional patch adds no acceptance writes. Stable now leaves both startup overrides off by default.
- [Unsigned Android build and device comparisons](../../../docs/v1.7.0-testing.md#pr-17-verification). The purple screen disappeared with the option on in Beta 104 and Stable 103 and 105. Engine errors remained visible. Patched GX completed both loopback page checks on Android 17.
- Still need Stable browsing and persistent storage on compatible hardware, followed by Manager trust and release verification. Keep the A50 report open.

## 29 December public web test

- Extended direct launch to seven exact snapshots across four browser families. The three additional variants passed both default and direct export checks; the four existing direct exports matched the earlier signed test files.
- GX 3.3.19 passed first-run navigation to Google and force-stop/relaunch. Stable 103/105 could not open the page on translated Android 14. Mini ARMv7-only exports need a compatible device.
- Keep all results in the [test report](../../../docs/v1.7.0-testing.md#direct-launch-and-public-web-test). No release signing change.
