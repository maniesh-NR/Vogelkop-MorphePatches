package app.template.patches.opera.startup

import app.morphe.patcher.extensions.InstructionExtensions.replaceInstruction
import app.morphe.patcher.patch.AppTarget
import app.morphe.patcher.patch.PatchException
import app.morphe.patcher.patch.classDefForEach
import app.morphe.patcher.patch.mutableClassDefBy
import app.morphe.patcher.patch.packageMetadata
import app.morphe.patcher.patch.patch
import app.morphe.patcher.patch.ApkFileType
import app.morphe.patcher.patch.Compatibility
import app.template.patches.patchLog
import com.android.tools.smali.dexlib2.Opcode
import com.android.tools.smali.dexlib2.builder.instruction.BuilderInstruction11n
import com.android.tools.smali.dexlib2.iface.instruction.Instruction
import com.android.tools.smali.dexlib2.iface.instruction.OneRegisterInstruction
import com.android.tools.smali.dexlib2.iface.instruction.ReferenceInstruction
import com.android.tools.smali.dexlib2.iface.reference.MethodReference
import com.android.tools.smali.dexlib2.iface.reference.FieldReference
import com.android.tools.smali.dexlib2.iface.instruction.OffsetInstruction
import com.android.tools.smali.dexlib2.iface.reference.StringReference
import com.android.tools.smali.dexlib2.iface.reference.TypeReference

private const val APPLICATION = "Lcom/opera/android/OperaApplication;"
private const val BROWSER = "Lcom/opera/android/BrowserActivity;"
private const val DISPATCHER = "Lcom/opera/android/IntentDispatcherActivity;"
private const val WELCOME = "Lcom/opera/android/startup/WelcomeActivity;"

private val stable = listOf("103.3.5234.91185", "105.1.5290.92006")
private val beta = listOf("104.0.5262.91143", "105.1.5290.91889")
private const val GX = "Lcom/opera/gx/MainActivity;"
private const val GX_WELCOME = "Lcom/opera/gx/WelcomeActivity;"
private const val GX_VERSION = "3.3.19"
private val miniVersions = listOf("99.8.2254.3041", "99.9.2254.3456")
private const val MINI_BROWSER = "Lcom/opera/mini/android/Browser;"
private const val MINI_FRAGMENT = "Landroidx/fragment/app/Fragment;"
private fun Instruction.ref() = (this as? ReferenceInstruction)?.reference
private fun unexpected(owner: String): Nothing =
    throw PatchException("Skip welcome screen: unrecognized startup route in $owner")

/**
 * Select the same two UI branches as a returning user. Keep the original
 * preference reads, split-locale installation and engine callbacks. In
 * particular, never invoke an acceptance handler or write a consent value.
 */
@Suppress("unused")
val skipWelcomeScreen = patch(
    name = "Skip welcome screen",
    description = "Open the browser directly on normal launches and incoming links. " +
        "Skips first-run setup without granting privacy permissions. Engine errors remain visible with default patches.",
    default = false,
) {
    dependsOn(validateBetaEngine)
    compatibleWith(
        Compatibility("com.opera.browser", "Opera Browser", apkFileType = ApkFileType.APK,
            appIconColor = 0xFF1B36, targets = stable.map { AppTarget(version = it, isExperimental = true) }),
        Compatibility("com.opera.browser.beta", "Opera Browser Beta", apkFileType = ApkFileType.APKM,
            appIconColor = 0xC15746, targets = beta.map { AppTarget(version = it, isExperimental = true) }),
        Compatibility("com.opera.gx", "Opera GX", apkFileType = ApkFileType.APK,
            appIconColor = 0xF81C4C, targets = listOf(AppTarget(version = GX_VERSION, isExperimental = true))),
        Compatibility("com.opera.mini.native", "Opera Mini", apkFileType = ApkFileType.APK,
            appIconColor = 0xFF1B36, targets = miniVersions.map { AppTarget(version = it, isExperimental = true) }),
    )
    execute {
        val supported = when (packageMetadata.packageName) {
            "com.opera.browser" -> stable
            "com.opera.browser.beta" -> beta
            "com.opera.gx" -> listOf(GX_VERSION)
            "com.opera.mini.native" -> miniVersions
            else -> emptyList()
        }
        if (packageMetadata.versionName !in supported) {
            patchLog.warning("Skip welcome screen requires a supported Opera build. Keeping stock startup.")
            return@execute
        }

        if (packageMetadata.packageName == "com.opera.gx") {
            var edit: (() -> Unit)? = null
            classDefForEach { cls ->
                if (cls.type != GX) return@classDefForEach
                val method = mutableClassDefBy(cls).methods.singleOrNull {
                    it.name == "onCreate" && it.returnType == "V" &&
                        it.parameterTypes.map { type -> type.toString() } == listOf("Landroid/os/Bundle;")
                } ?: unexpected(GX)
                val code = method.implementation?.instructions?.toList() ?: unexpected(GX)
                val start = code.indices.singleOrNull { i ->
                    code[i].opcode == Opcode.SGET_OBJECT &&
                        (code[i].ref() as? FieldReference)?.toString() == "Lci8;->V:Lci8;"
                } ?: unexpected(GX)
                val gate = code.getOrNull(start + 3) ?: unexpected(GX)
                val result = code.getOrNull(start + 4) ?: unexpected(GX)
                val jump = code.getOrNull(start + 5) ?: unexpected(GX)
                val register = (result as? OneRegisterInstruction)?.registerA ?: unexpected(GX)
                if (code[start + 1].ref()?.toString() != "Lgi8;->n()Ljava/lang/Boolean;" ||
                    code[start + 2].opcode != Opcode.MOVE_RESULT_OBJECT ||
                    gate.ref()?.toString() != "Ljava/lang/Boolean;->booleanValue()Z" ||
                    result.opcode != Opcode.MOVE_RESULT || register !in 0..15 ||
                    jump.opcode != Opcode.IF_NEZ || (jump as OneRegisterInstruction).registerA != register ||
                    code.getOrNull(start + 7)?.ref()?.toString() != GX_WELCOME) unexpected(GX)
                val target = code.take(start + 5).sumOf { it.codeUnits } +
                    (jump as OffsetInstruction).codeOffset
                var address = 0
                val destination = code.firstOrNull {
                    val match = address == target
                    address += it.codeUnits
                    match
                } ?: unexpected(GX)
                if (destination.opcode != Opcode.CONST_4 || edit != null) unexpected(GX)
                // Keep the original incoming intent in MainActivity and do not touch the EULA preference.
                edit = { method.replaceInstruction(start + 4, BuilderInstruction11n(Opcode.CONST_4, register, 1)) }
            }
            (edit ?: unexpected(GX)).invoke()
            patchLog.info("Opera: selected the direct browser route for launch and incoming links.")
            return@execute
        }

        if (packageMetadata.packageName == "com.opera.mini.native") {
            val is98 = packageMetadata.versionName == miniVersions[0]
            val launcher = if (is98) "Lil10;" else "Lqy10;"
            val content = if (is98) "Lcom/opera/android/c0;" else "Lcom/opera/android/d0;"
            val preferences = if (is98) "Lcqz;->j(Ljava/lang/String;)Z" else "Lb600;->i(Ljava/lang/String;)Z"
            val routes = mutableMapOf<String, () -> Unit>()
            var verifiedBrowser = false
            classDefForEach { cls ->
                val owner = cls.type
                if (owner == MINI_BROWSER) {
                    if (cls.superclass != launcher || verifiedBrowser) unexpected(owner)
                    verifiedBrowser = true
                }
                if (owner != launcher && owner != content) return@classDefForEach
                val method = mutableClassDefBy(cls).methods.singleOrNull {
                    it.name == "onCreate" && it.returnType == "V" &&
                        it.parameterTypes.map { type -> type.toString() } == listOf("Landroid/os/Bundle;")
                } ?: unexpected(owner)
                val code = method.implementation?.instructions?.toList() ?: unexpected(owner)
                if (owner == launcher) {
                    // Select the existing no-fragment path; d0 delivers queued intents.
                    // Leave the acceptance handler and all other preference readers intact.
                    val call = code.indices.singleOrNull { i ->
                        code[i].ref()?.toString() == "$launcher->b0()$MINI_FRAGMENT"
                    } ?: unexpected(owner)
                    val result = code.getOrNull(call + 1) ?: unexpected(owner)
                    val register = (result as? OneRegisterInstruction)?.registerA ?: unexpected(owner)
                    val branch = code.getOrNull(call + 2) ?: unexpected(owner)
                    if (result.opcode != Opcode.MOVE_RESULT_OBJECT || register !in 0..15 ||
                        branch.opcode != Opcode.IF_NEZ || (branch as OneRegisterInstruction).registerA != register ||
                        code.getOrNull(call + 3)?.ref()?.toString() != "$launcher->d0()V" ||
                        code.getOrNull(call + 4)?.opcode != Opcode.RETURN_VOID) unexpected(owner)
                    routes[owner] = {
                        method.replaceInstruction(call + 1, BuilderInstruction11n(Opcode.CONST_4, register, 0))
                    }
                } else {
                    // Keep the real startup checks and follow the content-activity path.
                    val key = code.indices.singleOrNull { i ->
                        (code[i].ref() as? StringReference)?.string == "eula_privacy_accepted"
                    } ?: unexpected(owner)
                    val result = code.getOrNull(key + 2) ?: unexpected(owner)
                    val register = (result as? OneRegisterInstruction)?.registerA ?: unexpected(owner)
                    val branch = code.getOrNull(key + 3) ?: unexpected(owner)
                    if (code.getOrNull(key + 1)?.ref()?.toString() != preferences ||
                        result.opcode != Opcode.MOVE_RESULT || register !in 0..15 ||
                        branch.opcode != Opcode.IF_EQZ || (branch as OneRegisterInstruction).registerA != register ||
                        code.drop(key + 4).count { it.ref()?.toString() == "Created_Early" } != 1 ||
                        code.drop(key + 4).count { it.opcode == Opcode.CONST_CLASS && it.ref()?.toString() == MINI_BROWSER } != 1)
                        unexpected(owner)
                    routes[owner] = {
                        method.replaceInstruction(key + 2, BuilderInstruction11n(Opcode.CONST_4, register, 1))
                    }
                }
            }
            if (!verifiedBrowser || routes.keys != setOf(launcher, content)) unexpected(MINI_BROWSER)
            routes.values.forEach { it() }
            patchLog.info("Opera: selected the direct browser route for launch and incoming links.")
            return@execute
        }

        val routes = mutableMapOf<String, () -> Unit>()
        var verifiedGate = false
        classDefForEach { cls ->
            val owner = cls.type
            if (owner == APPLICATION) {
                val gate = cls.methods.singleOrNull {
                    it.name == "a" && it.returnType == "Z" && it.parameterTypes.isEmpty()
                } ?: unexpected(owner)
                val keys = gate.implementation?.instructions?.mapNotNull {
                    (it.ref() as? StringReference)?.string
                } ?: unexpected(owner)
                if (verifiedGate || "eula_accepted.gdpr" !in keys || "pushed.sequence" !in keys) unexpected(owner)
                verifiedGate = true
                return@classDefForEach
            }
            if (owner != BROWSER && owner != DISPATCHER) return@classDefForEach
            val method = mutableClassDefBy(cls).methods.singleOrNull {
                it.name == "onCreate" && it.returnType == "V" &&
                    it.parameterTypes.map { type -> type.toString() } == listOf("Landroid/os/Bundle;")
            } ?: unexpected(owner)
            val code = method.implementation?.instructions?.toList() ?: unexpected(owner)
            val gate = code.indices.singleOrNull { i ->
                val target = code[i].ref() as? MethodReference
                target?.definingClass == APPLICATION && target.name == "a" &&
                    target.parameterTypes.isEmpty() && target.returnType == "Z" &&
                    code[i].opcode in listOf(Opcode.INVOKE_VIRTUAL, Opcode.INVOKE_VIRTUAL_RANGE)
            } ?: unexpected(owner)
            val result = code.getOrNull(gate + 1) ?: unexpected(owner)
            val register = (result as? OneRegisterInstruction)?.registerA ?: unexpected(owner)
            if (result.opcode != Opcode.MOVE_RESULT || register !in 0..15) unexpected(owner)
            val branch = if (owner == BROWSER) {
                val localeCheck = code.getOrNull(gate + 2)?.ref() as? MethodReference
                if (localeCheck?.definingClass != "Lcom/opera/android/startup/InstallSplitLocaleActivity;" ||
                    localeCheck.returnType != "Z" || code.getOrNull(gate + 3)?.opcode != Opcode.MOVE_RESULT ||
                    (code[gate + 3] as OneRegisterInstruction).registerA == register) unexpected(owner)
                gate + 4
            } else gate + 2
            val jump = code.getOrNull(branch) ?: unexpected(owner)
            if (jump.opcode != Opcode.IF_EQZ || (jump as OneRegisterInstruction).registerA != register ||
                code.drop(branch + 1).count {
                    it.opcode == Opcode.CONST_CLASS && (it.ref() as? TypeReference)?.type == WELCOME
                } != 1 || owner in routes) unexpected(owner)

            // An unused invoke result is legal. Both instructions occupy one
            // code unit, so branch offsets and exception ranges stay intact.
            routes[owner] = {
                method.replaceInstruction(gate + 1, BuilderInstruction11n(Opcode.CONST_4, register, 1))
            }
        }
        if (!verifiedGate || routes.keys != setOf(BROWSER, DISPATCHER)) unexpected(APPLICATION)
        routes.values.forEach { it() }
        patchLog.info("Opera: selected the direct browser route for launch and incoming links.")
    }
}
