package app.template.patches.opera

import app.morphe.patcher.patch.ApkFileType
import app.morphe.patcher.patch.AppTarget
import app.morphe.patcher.patch.Compatibility
import app.morphe.patcher.patch.packageMetadata
import app.template.patches.patchLog

private const val STABLE_105 = "105.1.5290.92006"
internal const val BETA_104 = "104.0.5262.91143"
private const val BETA_105 = "105.1.5290.91889"

/**
 * Compatibility targets for the Opera browser family.
 *
 * One [Compatibility] is declared per distribution file type:
 *
 *  - `APKM`: Google Play split bundles of Opera / Opera Beta / Opera GX. Play
 *    builds may require additional splits even when the engine is in
 *    `base.apk`. Supply the complete archive to Manager.
 *  - `APK`: the single full "generic" APK from get.opera.com
 *    (`Opera_103_3_5234_91185_Generic_Opera_arm8_LZMA.apk`) — the recommended
 *    input for Opera stable.
 *
 * Opera GX 3.x is a standalone WebView-based app, not a Chromium build, and has
 * its own ad-blocker configuration (see `gx/GxRemoveSponsoredTilesPatch.kt`).
 *
 * Direct-download snapshot targets are kept separate from Play split targets.
 * Experimental targets indicate static reconnaissance only, not patch-apply
 * success or device validation. Do not promote them without both.
 */
private val OPERA_TARGETS = listOf(
    // Version confirmed working (recon + string verification in evidence/ANALYSIS.md).
    AppTarget(version = "103.3.5234.91185"),
    // Future versions: string fingerprints are expected to survive, but untested.
    AppTarget(version = null, isExperimental = true),
)

private val OPERA_DIRECT_TARGETS = listOf(
    AppTarget(version = "103.3.5234.91185"),
    // Official arm64 APK, build 1910508408; static reconnaissance only.
    AppTarget(version = STABLE_105, isExperimental = true),
    AppTarget(version = null, isExperimental = true),
)

private val OPERA_BETA_TARGETS = listOf(
    AppTarget(version = BETA_104),
    // User-provided APKM. The pangle_ads split also declares AD_ID.
    AppTarget(version = BETA_105, isExperimental = true),
    AppTarget(version = null, isExperimental = true),
)

private val OPERA_GX_TARGETS = listOf(
    AppTarget(version = "3.3.18"),
    AppTarget(version = null, isExperimental = true),
)

/** Opera Browser — Play split bundle (.apkm on APKMirror). */
val OPERA_COMPATIBILITY = Compatibility(
    name = "Opera Browser",
    packageName = "com.opera.browser",
    apkFileType = ApkFileType.APKM,
    appIconColor = 0xFF1B36,
    targets = OPERA_TARGETS,
)

/** Opera Browser — direct-download full APK from get.opera.com. */
val OPERA_DIRECT_COMPATIBILITY = Compatibility(
    name = "Opera Browser",
    packageName = "com.opera.browser",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xFF1B36,
    targets = OPERA_DIRECT_TARGETS,
)

/** Opera Browser Beta — Play split bundle (.apkm on APKMirror). */
val OPERA_BETA_COMPATIBILITY = Compatibility(
    name = "Opera Browser Beta",
    packageName = "com.opera.browser.beta",
    apkFileType = ApkFileType.APKM,
    appIconColor = 0xC15746,
    targets = OPERA_BETA_TARGETS,
)

/** Opera GX — Play split bundle (.apkm on APKMirror). */
val OPERA_GX_COMPATIBILITY = Compatibility(
    name = "Opera GX",
    packageName = "com.opera.gx",
    apkFileType = ApkFileType.APKM,
    appIconColor = 0xF81C4C,
    targets = OPERA_GX_TARGETS,
)

/** Opera GX — official standalone APK, statically inspected only. */
val OPERA_GX_DIRECT_COMPATIBILITY = Compatibility(
    name = "Opera GX",
    packageName = "com.opera.gx",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xF81C4C,
    targets = listOf(AppTarget(version = "3.3.19", isExperimental = true)),
)

/** Mini settings are pinned to the measured 99.8 layout. */
val OPERA_MINI_DIRECT_COMPATIBILITY = Compatibility(
    name = "Opera Mini",
    packageName = "com.opera.mini.native",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xFF1B36,
    targets = listOf(AppTarget(version = "99.8.2254.3041", isExperimental = true)),
)

// An Expert override can include a patch despite its catalog restriction.
// Check before the first edit, including edits that precede a later layout check.
internal fun supportsSnapshotPatch(name: String): Boolean {
    val supported = when (packageMetadata.packageName) {
        "com.opera.browser" -> packageMetadata.versionName == STABLE_105
        "com.opera.browser.beta" -> packageMetadata.versionName == BETA_105
        else -> false
    }
    if (!supported) {
        patchLog.warning("Skipped $name on ${packageMetadata.packageName} ${packageMetadata.versionName}. " +
            "Requires Opera $STABLE_105 or Opera Beta $BETA_105.")
    }
    return supported
}

// These optional changes depend on the exact class layouts or asset catalogs
// measured on the 105.1 snapshot. Do not inherit the generic wildcard.
internal val SNAPSHOT_STABLE = Compatibility(
    name = "Opera Browser",
    packageName = "com.opera.browser",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xFF1B36,
    targets = listOf(AppTarget(version = STABLE_105, isExperimental = true)),
)

internal val SNAPSHOT_BETA = Compatibility(
    name = "Opera Browser Beta",
    packageName = "com.opera.browser.beta",
    apkFileType = ApkFileType.APKM,
    appIconColor = 0xC15746,
    targets = listOf(AppTarget(version = BETA_105, isExperimental = true)),
)

// Only the two verified settings groups have a Beta 104 refresh fingerprint.
internal val SETTINGS_BETA = Compatibility(
    name = "Opera Browser Beta",
    packageName = "com.opera.browser.beta",
    apkFileType = ApkFileType.APKM,
    appIconColor = 0xC15746,
    targets = listOf(
        AppTarget(version = BETA_104, isExperimental = true),
        AppTarget(version = BETA_105, isExperimental = true),
    ),
)

// Stable and Beta 105.1 have three boot failure calls. The patch expects two.
// Keep all distributions on explicit previously measured versions.
internal val BOOT_STABLE_APK = Compatibility(
    name = "Opera Browser",
    packageName = "com.opera.browser",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xFF1B36,
    targets = listOf(AppTarget(version = "103.3.5234.91185")),
)

internal val BOOT_STABLE_APKM = Compatibility(
    name = "Opera Browser",
    packageName = "com.opera.browser",
    apkFileType = ApkFileType.APKM,
    appIconColor = 0xFF1B36,
    targets = listOf(AppTarget(version = "103.3.5234.91185")),
)

// Only these two Mini patches passed application on both snapshots.
internal val MINI_PERMISSIONS_AND_MEASUREMENT = Compatibility(
    name = "Opera Mini",
    packageName = "com.opera.mini.native",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xFF1B36,
    targets = listOf(
        AppTarget(version = "99.8.2254.3041", isExperimental = true),
        AppTarget(version = "99.9.2254.3456", isExperimental = true),
    ),
)

// Only the two measured first-use settings are available on Stable 103.
internal val SETTINGS_STABLE = Compatibility(
    name = "Opera Browser",
    packageName = "com.opera.browser",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xFF1B36,
    targets = listOf(
        AppTarget(version = "103.3.5234.91185", isExperimental = true),
        AppTarget(version = STABLE_105, isExperimental = true),
    ),
)

internal val MINI99_SETTINGS = Compatibility(
    name = "Opera Mini",
    packageName = "com.opera.mini.native",
    apkFileType = ApkFileType.APK,
    appIconColor = 0xFF1B36,
    targets = listOf(AppTarget(version = "99.9.2254.3456", isExperimental = true)),
)
