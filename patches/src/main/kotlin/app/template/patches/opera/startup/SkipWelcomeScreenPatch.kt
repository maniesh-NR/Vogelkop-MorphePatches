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
import com.android.tools.smali.dexlib2.iface.reference.StringReference
import com.android.tools.smali.dexlib2.iface.reference.TypeReference

private const val APPLICATION = "Lcom/opera/android/OperaApplication;"
private const val BROWSER = "Lcom/opera/android/BrowserActivity;"
private const val DISPATCHER = "Lcom/opera/android/IntentDispatcherActivity;"
private const val WELCOME = "Lcom/opera/android/startup/WelcomeActivity;"

private val stable = listOf("103.3.5234.91185", "105.1.5290.92006")
private val beta = listOf("104.0.5262.91143", "105.1.5290.91889")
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
    compatibleWith(
        Compatibility("com.opera.browser", "Opera Browser", apkFileType = ApkFileType.APK,
            appIconColor = 0xFF1B36, targets = stable.map { AppTarget(version = it, isExperimental = true) }),
        Compatibility("com.opera.browser.beta", "Opera Browser Beta", apkFileType = ApkFileType.APKM,
            appIconColor = 0xC15746, targets = beta.map { AppTarget(version = it, isExperimental = true) }),
    )
    execute {
        val supported = when (packageMetadata.packageName) {
            "com.opera.browser" -> stable
            "com.opera.browser.beta" -> beta
            else -> emptyList()
        }
        if (packageMetadata.versionName !in supported) {
            patchLog.warning("Skip welcome screen requires a supported Opera build. Keeping stock startup.")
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
