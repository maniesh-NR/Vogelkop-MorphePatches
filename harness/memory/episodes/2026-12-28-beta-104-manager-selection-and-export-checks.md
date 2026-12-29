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
