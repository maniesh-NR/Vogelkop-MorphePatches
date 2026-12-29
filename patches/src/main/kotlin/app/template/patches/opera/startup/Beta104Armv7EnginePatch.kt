package app.template.patches.opera.startup

import app.morphe.patcher.patch.ApkFileType
import app.morphe.patcher.patch.AppTarget
import app.morphe.patcher.patch.Compatibility
import app.morphe.patcher.patch.PatchException
import app.morphe.patcher.patch.deleteResource
import app.morphe.patcher.patch.listApkEntries
import app.morphe.patcher.patch.packageMetadata
import app.morphe.patcher.patch.rawResourcePatch
import app.morphe.patcher.patch.resourceFile
import app.template.patches.patchLog
import java.io.File
import java.security.MessageDigest

private const val VERSION = "104.0.5262.91143"
private const val VERSION_CODE = "1910404306"
private const val ENGINE = "lib/armeabi-v7a/libopera.so"
private const val ENGINE_SHA = "c5a0a0053a99a6ae3d8b92fb882563d40134c85bc2d44541d9e4a04062d8da79"
private const val STUB_SHA = "568866fd9e840e960f510a9e869a4d2ff7e14e28c393f1c353dd7b19ab9d7564"
private val stubs = setOf("lib/arm64-v8a/libdummy.so", "lib/arm64-v8a/libdummy_pangle.so")

private fun digest(file: File): String {
    val sha = MessageDigest.getInstance("SHA-256")
    file.inputStream().use { input ->
        val buffer = ByteArray(65536)
        while (true) {
            val read = input.read(buffer)
            if (read < 0) break
            sha.update(buffer, 0, read)
        }
    }
    return sha.digest().joinToString("") { "%02x".format(it) }
}

/**
 * The inspected 104 APKM ships a real 32-bit engine and two identical,
 * 3848-byte ARM64 placeholders. A merged APK may advertise ARM64 even
 * though that ABI cannot load the browser. Remove only the known placeholders,
 * not any actual 64-bit engine or any 32-bit library. Leave boot callbacks
 * and the stock manifest unchanged. This is an experimental packaging fix,
 * not proof that the native engine will initialize on a given device.
 */
@Suppress("unused")
val beta104Armv7EnginePatch = rawResourcePatch(
    name = "Force ARMv7 engine on Beta 104",
    description = "Experimental: removes only the verified ARM64 placeholder libraries from the " +
        "Beta 104 export so Android selects its real ARMv7 engine. Requires the complete APKM, " +
        "32-bit ARM support and native library stripping disabled. Keeps actual startup errors visible.",
    default = false,
) {
    compatibleWith(Compatibility(
        name = "Opera Browser Beta",
        packageName = "com.opera.browser.beta",
        apkFileType = ApkFileType.APKM,
        appIconColor = 0xC15746,
        targets = listOf(AppTarget(version = VERSION, isExperimental = true)),
    ))

    execute {
        if (packageMetadata.packageName != "com.opera.browser.beta" ||
            packageMetadata.versionName != VERSION || packageMetadata.versionCode != VERSION_CODE) {
            patchLog.warning("Skipped ARMv7 engine fix: requires exact Opera Beta $VERSION ($VERSION_CODE).")
            return@execute
        }

        val entries = listApkEntries("lib/").filter { it.endsWith(".so") }
        if (ENGINE !in entries) {
            throw PatchException("Beta 104 ARMv7 engine missing. Use the full APKM and turn off Strip unused native libraries.")
        }
        val unexpected = entries.filter { !it.startsWith("lib/armeabi-v7a/") && it !in stubs }
        if (unexpected.isNotEmpty()) {
            throw PatchException("Beta 104 native library layout differs from the verified snapshot; no libraries removed.")
        }

        // Validate all bytes before deleting any entry. Never reconstruct a missing engine.
        if (digest(resourceFile(ENGINE)) != ENGINE_SHA) {
            throw PatchException("Beta 104 ARMv7 engine differs from the verified stock snapshot.")
        }
        val present = entries.filter { it in stubs }.distinct()
        for (path in present) {
            val file = resourceFile(path)
            if (file.length() != 3848L || digest(file) != STUB_SHA) {
                throw PatchException("Beta 104 ARM64 placeholder differs from the verified stock snapshot; no libraries removed.")
            }
        }
        present.forEach { deleteResource(it) }
        patchLog.info("Beta 104: preserved stock ARMv7 engine and removed ${present.size} verified ARM64 placeholder(s).")
    }
}
