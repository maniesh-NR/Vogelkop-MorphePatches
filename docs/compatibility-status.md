# Opera compatibility and open issues

Updated 22 December 2026

**[v1.3.1](https://github.com/maniesh-NR/Vogelkop-MorphePatches/releases/tag/v1.3.1) is the latest published Morphe bundle.** The [published patch list](../patches-list.json) identifies target versions. A listed version can still fail during installation or launch. The custom v14 APK is a separate project track.

## Release and source verification

The [v1.3.1 release](https://github.com/maniesh-NR/Vogelkop-MorphePatches/releases/tag/v1.3.1) still contains the original five assets. The bundle, sources and Javadoc match the [tagged checksums](https://github.com/maniesh-NR/Vogelkop-MorphePatches/blob/v1.3.1/SHA256SUMS.txt).

[PR #5](https://github.com/maniesh-NR/Vogelkop-MorphePatches/pull/5) and [PR #6](https://github.com/maniesh-NR/Vogelkop-MorphePatches/pull/6) are now on main. The [integrated build](https://github.com/maniesh-NR/Vogelkop-MorphePatches/actions/runs/51020331364) reproduced the tracked catalog with a stale bundle present. The startup inheritance, DOM, register-type and updater reference checks passed. Updater checks covered six assertions. Two observations describe deferred changes.

## Startup reports

- [#1 · Force close](https://github.com/maniesh-NR/Vogelkop-MorphePatches/issues/1) needs the browser variant, version and Android version to narrow down the failure.
- [#4 · Broken startup](https://github.com/maniesh-NR/Vogelkop-MorphePatches/issues/4) was reproduced on Opera Stable 103.3.5234.91185 on Android 16. OperaApplication could not extend a final SignatureHookApp. With the corrected extension and nine applicable patches, the app stayed in the foreground at the welcome screen for 35 seconds. Post-onboarding behavior was outside that test.

If you encounter either problem, add the relevant version and patch details to the matching issue. A log is optional. Please do not upload a full logcat, a browser profile or a private download link.

## Experimental builds

[Draft PR #8](https://github.com/maniesh-NR/Vogelkop-MorphePatches/pull/8) tests selected patches on newer APKs. These results apply only to those builds on disposable ARM Android environments. The Android 16 startup test above used a different version.

| Variant and version | Android 12 | Android 15 |
|---|---|---|
| Stable 105.1.5290.92006 | Stock and patched builds crashed at the same native location | Launched and rendered an HTTPS page |
| Beta 105.1.5290.91889 | Native crash | Launched and rendered an HTTPS page |
| Mini 99.8.2254.3041 | Local browsing worked after restart. Live HTTPS failed | Local browsing worked after restart. Live HTTPS failed |
| GX 3.3.19 | Launched and rendered an HTTPS page | Launched and rendered an HTTPS page |

The network test allowed only example.org over HTTPS. Mini showed a connection error. A stock comparison on a network that supports Mini's usual transport is still needed. The Android 12 crashes also need a physical-device comparison.

In the [22 December Android 15 run](https://github.com/maniesh-NR/Vogelkop-MorphePatches/actions/runs/51021966995), all three pinned direct APKs passed their checksum, patch application and installation checks. Stable and GX executed a local page, stored a unique value, then returned the same value after a force-stop and relaunch. Mini showed the Android compatibility warning followed by onboarding. The test could not distinguish the license and optional data prompts reliably, so it stopped before navigation. This run did not retest the Beta split set. The earlier Mini results above are from a separate run.

All four browsers showed ad blocking enabled in successful test sessions. That check alone cannot establish which requests are blocked. On the corrected Mini build, all six optional data-sharing switches were off without manual changes after accepting the mandatory terms. Earlier experimental builds could enable sharing during that step. Avoid testing wallet-related options on any profile with funds or wallet access.

## External downloads

[Draft PR #10](https://github.com/maniesh-NR/Vogelkop-MorphePatches/pull/10) adds an optional per-site manager for public files. The [Android 16 run](https://github.com/maniesh-NR/Vogelkop-MorphePatches/actions/runs/50881600620) tested Stable 103 with nine existing patches plus external downloads and Stable 105 with external downloads alone. Both saved locally when ADM was absent, handed off two distinct ZIP links to a controlled receiver and restored Opera after reset.

1DM 21.0 declares both browser and downloader targets for shared text. The receiver tests do not establish which activity Android selects or whether a real client completes a transfer. Real ADM and 1DM transfers remain open. The published v1.3.1 bundle does not contain this feature.
