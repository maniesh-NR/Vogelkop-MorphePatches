# Episode: Beta 104 Manager selection and export checks (2026-12-28)

## Context

- Beta 104.0.5262.91143, repeated Manager patch failures followed by a separate launch failure.

## What happened

- Reproduced each of the four incompatible selections using the published v1.6.1 bundle and Manager 2.13.0 host.
- Added early package and version checks for the ten snapshot options. Verified matching DEX files and ABP manifest on Beta 104 and exercised supported 105 builds.
- Extended the offline checker to reject missing splits and a missing or altered Beta 104 ARMv7 engine.

## Outcome / handoff

- [Checks and limits](../../../docs/beta-104-manager.md). No device crash trace. No release, signing or Actions changes.
