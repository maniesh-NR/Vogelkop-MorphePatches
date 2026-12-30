package app.template.patches.opera.startup

import app.morphe.patcher.patch.packageMetadata

// Manager's "Proceed anyway" can include patches for other versions.
// Check the actual input before looking up fingerprints or changing any code.
internal fun supportsStartupRewrite(hideDialog: Boolean): Boolean = when (packageMetadata.packageName) {
    // Beta 104 calls JNI immediately on success. A failed library load
    // must stay a failure, including for restored and forced selections.
    "com.opera.browser.beta" -> false
    "com.opera.browser" -> hideDialog || packageMetadata.versionName == "103.3.5234.91185"
    else -> false
}
