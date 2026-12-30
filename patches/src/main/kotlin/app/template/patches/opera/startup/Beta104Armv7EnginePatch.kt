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
import app.morphe.patcher.patch.filePathOption
import java.util.zip.ZipFile
import java.util.zip.ZipInputStream
import java.io.File
import java.security.MessageDigest

private const val VERSION = "104.0.5262.91143"
private const val VERSION_CODE = "1910404306"
private const val ENGINE = "lib/armeabi-v7a/libopera.so"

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

private const val STOCK_104 = "bdc02299e88ac7c106f4d28b6125d79108736c4cbeee58c220c4ca2f19b86326"
private const val ENGINE_104 = "c5a0a0053a99a6ae3d8b92fb882563d40134c85bc2d44541d9e4a04062d8da79"
private const val ARM = "lib/armeabi-v7a/"

// Stream only the native entries from the two known modules. Never extract ZIP paths directly.
private fun restoreLibraries(source: File, entries: Set<String>, output: (String) -> File) {
    if (!source.isFile || digest(source) != STOCK_104) {
        throw PatchException("Recovery requires the original Beta 104.0.5262.91143 APKM (SHA-256 $STOCK_104).")
    }
    val restored = mutableSetOf<String>()
    ZipFile(source).use { archive ->
        for (module in listOf("base.apk", "split_pangle_ads.apk")) {
            ZipInputStream(archive.getInputStream(archive.getEntry(module)).buffered()).use { zip ->
                while (true) {
                    val name = zip.nextEntry?.name ?: break
                    if (!name.startsWith(ARM) || !name.endsWith(".so") || name in entries) continue
                    if (!name.removePrefix(ARM).matches(Regex("[a-zA-Z0-9_.-]+")) || !restored.add(name)) {
                        throw PatchException("Invalid Beta 104 recovery library path.")
                    }
                    output(name).outputStream().buffered().use { zip.copyTo(it, 65536) }
                }
            }
        }
    }
    if (ENGINE !in restored || digest(output(ENGINE)) != ENGINE_104 || digest(source) != STOCK_104) {
        throw PatchException("Beta 104 recovery verification failed. No APK exported.")
    }
    patchLog.info("Restored ${restored.size} missing ARMv7 libraries from verified Beta 104 stock.")
}

internal val validateBetaEngine = rawResourcePatch(
    name = "Recover Beta 104 engine",
    description = "Optional recovery for a reduced Beta 104 input. Select the complete original 104.0.5262.91143 APKM in this patch's options. Leave architecture optimization off.",
    default = false,
) {
    compatibleWith(Compatibility(
        name = "Opera Browser Beta", packageName = "com.opera.browser.beta",
        apkFileType = ApkFileType.APKM, appIconColor = 0xC15746,
        targets = listOf(AppTarget(version = VERSION, isExperimental = true)),
    ))
    val stock by filePathOption(
        key = "stockApkm", title = "Original Beta 104 APKM",
        description = "Complete unmodified 104.0.5262.91143 archive. Used only if the engine is absent.",
        allowedExtensions = listOf("apkm"),
    )
    execute {
        if (packageMetadata.packageName != "com.opera.browser.beta") return@execute
        val target = packageMetadata.versionName to packageMetadata.versionCode
        if (target != (VERSION to VERSION_CODE) && target != ("105.1.5290.91889" to "1910506306")) return@execute
        val libs = listApkEntries("lib/").filter { it.endsWith(".so") }
        val engines = libs.filter { it.endsWith("/libopera.so") }
        val summary = "Beta ${target.first}: ${libs.count { it.startsWith(ARM) }} ARMv7 and " +
            "${libs.count { it.startsWith("lib/arm64-v8a/") }} ARM64 libraries."
        when {
            engines == listOf(ENGINE) -> patchLog.info("$summary ARMv7 engine present.")
            engines.isNotEmpty() -> throw PatchException(
                "$summary Expected only $ENGINE, found ${engines.size}: ${engines.take(4).joinToString().take(300)}."
            )
            target.first == VERSION && !stock.isNullOrBlank() ->
                restoreLibraries(File(stock!!), libs.toSet()) { resourceFile(it, copy = false) }
            else -> throw PatchException(
                "$summary Missing $ENGINE in patch input. Turn off Optimize for device architecture and " +
                    "select a fresh complete APKM from storage." +
                    if (target.first == VERSION) " Or select Recover Beta 104 engine and supply the original APKM." else ""
            )
        }
    }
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
        "32-bit ARM support and Optimize for device architecture off. Keeps actual startup errors visible.",
    default = false,
) {
    dependsOn(validateBetaEngine)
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
        val unexpected = entries.filter { !it.startsWith("lib/armeabi-v7a/") && it !in stubs }
        if (unexpected.isNotEmpty()) {
            throw PatchException("Beta 104 native library layout differs from the verified snapshot; no libraries removed.")
        }

        // Hash only the files being removed. The export tests hash the untouched engine.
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
