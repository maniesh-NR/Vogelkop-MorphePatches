package app.template.patches.opera.settings

import app.morphe.patcher.extensions.InstructionExtensions.getInstruction
import app.morphe.patcher.string
import app.morphe.patcher.util.matchAllMethodIndicesForEach
import com.android.tools.smali.dexlib2.builder.instruction.BuilderInstruction10x
import com.android.tools.smali.dexlib2.iface.instruction.formats.Instruction22b
import app.morphe.patcher.extensions.InstructionExtensions.replaceInstruction
import app.morphe.patcher.patch.PatchException
import app.morphe.patcher.patch.classDefForEach
import app.morphe.patcher.patch.mutableClassDefBy
import app.morphe.patcher.patch.patch
import app.template.patches.opera.OPERA_BETA_COMPATIBILITY
import app.template.patches.opera.OPERA_DIRECT_COMPATIBILITY
import com.android.tools.smali.dexlib2.Opcode
import com.android.tools.smali.dexlib2.builder.instruction.BuilderInstruction35c
import com.android.tools.smali.dexlib2.iface.instruction.*
import com.android.tools.smali.dexlib2.iface.instruction.formats.Instruction35c
import com.android.tools.smali.dexlib2.iface.reference.MethodReference
import com.android.tools.smali.dexlib2.iface.reference.StringReference

// Use an existing literal register. Reject ambiguous layouts instead of
// allocating a scratch register or shifting the constructor's parameters.
private fun literalAt(code: List<Instruction>, end: Int, reg: Int, value: Int): Boolean {
    for (i in end - 1 downTo 0) {
        val ins = code[i]
        if (!ins.opcode.setsRegister()) continue
        val dst = (ins as? OneRegisterInstruction)?.registerA ?: return false
        if (ins.opcode.setsWideRegister() && dst + 1 == reg) return false
        if (dst != reg) continue
        if (ins.opcode != Opcode.CONST_4 || (ins as NarrowLiteralInstruction).narrowLiteral != value) return false
        // Every direct jump into the interval must originate inside it.
        val starts = code.runningFold(0) { pos, op -> pos + op.codeUnits }
        return code.indices.none { index ->
            val branch = code[index] as? OffsetInstruction ?: return@none false
            val target = starts[index] + branch.codeOffset
            (index < i || index > end) && target > starts[i] && target <= starts[end]
        }
    }
    return false
}

@Suppress("unused")
val operaQuietDefaultsPatch = defaultsPatch(
    name = "Quiet suggestions and notification defaults",
    description = "Defaults trending searches, Rewards alerts and eSIM alerts to off. Keeps configuration from resetting the trending choice.",
    keys = setOf("enable_trending_searches", "rewards_notifications", "esim_notifications"),
)

@Suppress("unused")
val operaPromotionalDefaultsPatch = defaultsPatch(
    name = "Quiet promotional defaults",
    description = "Defaults in-app offers, wallpaper prompts, feedback requests, feature tips and product suggestions to off.",
    keys = setOf(
        "vpn_pro_in_app_notification",
        "wallpaper_in_app_notification",
        "feedback_in_app_notification",
        "product_and_service_in_app_notification",
        "feature_tips_notification",
        "enable_product_suggestion",
    ),
)

@Suppress("unused")
val operaPrivacyDefaultsPatch = defaultsPatch(
    name = "Private usage and suggestion defaults",
    description = "Defaults usage statistics, clipboard suggestions, search recommendations " +
        "and suggested Speed Dials to off. Does not change saved preferences or consent.",
    keys = setOf(
        "ga_usage_statistics",
        "enable_suggestion_provider_clipboard",
        "enable_suggestion_provider_recommendations",
        "enable_suggested_speed_dials",
    ),
)

private fun defaultsPatch(name: String, description: String, keys: Set<String>) = patch(
    name = name,
    description = description,
    default = false,
) {
    compatibleWith(OPERA_DIRECT_COMPATIBILITY, OPERA_BETA_COMPATIBILITY)
    execute {
        var changed = false
        classDefForEach { cls ->
            if (cls.type != "Lcom/opera/android/settings/SettingsManager;") return@classDefForEach
            for (method in mutableClassDefBy(cls).methods) {
                if (method.name != "<init>") continue
                val impl = method.implementation ?: continue
                val code = impl.instructions.toList()
                val edits = mutableMapOf<String, Pair<Int, Instruction35c>>()
                for (i in 0 until code.lastIndex) {
                    val literal = code[i]
                    val key = ((literal as? ReferenceInstruction)?.reference as? StringReference)?.string ?: continue
                    if (key !in keys) continue
                    val call = code[i + 1] as? Instruction35c ?: continue
                    val ref = call.reference as? MethodReference ?: continue
                    if (call.opcode != Opcode.INVOKE_VIRTUAL || call.registerCount != 3 ||
                        ref.definingClass != "Landroid/os/BaseBundle;" || ref.name != "putInt" ||
                        ref.parameterTypes.map { it.toString() } != listOf("Ljava/lang/String;", "I") ||
                        ref.returnType != "V" || call.registerD != (literal as OneRegisterInstruction).registerA) continue
                    if (edits.put(key, i + 1 to call) != null) throw PatchException("Duplicate default for $key")
                }
                if (edits.isEmpty()) continue
                if (changed || edits.keys != keys || impl.tryBlocks.isNotEmpty() ||
                    code.any { it.opcode == Opcode.PACKED_SWITCH || it.opcode == Opcode.SPARSE_SWITCH }) {
                    throw PatchException("Unsupported settings constructor: ${edits.keys}")
                }
                val zero = (0..minOf(15, impl.registerCount - 1)).firstOrNull { reg ->
                    edits.values.all { (index, _) -> literalAt(code, index, reg, 0) }
                } ?: throw PatchException("No shared verified zero register")
                for ((key, pair) in edits) {
                    val (index, call) = pair
                    if (!literalAt(code, index, call.registerE, 1)) throw PatchException("Unexpected default: $key")
                    method.replaceInstruction(index, BuilderInstruction35c(
                        Opcode.INVOKE_VIRTUAL, 3, call.registerC, call.registerD, zero, 0, 0, call.reference,
                    ))
                    println("Quiet default $key: v${call.registerE} -> v$zero")
                }
                changed = true
            }
        }
        if (!changed) throw PatchException("No exact Opera default settings group found")
        if ("enable_trending_searches" in keys) {
            // A configuration update writes the inverse of a feature flag after
            // initialization. Keep its evaluation, skip only that void setter.
            // The interactive preference setter and the recent-search flag stay intact.
            var writes = 0
            string("enable_trending_searches").matchAllMethodIndicesForEach(requireMatches = false) { i ->
                if (i < 3 || i + 1 >= (implementation?.instructions?.size ?: 0)) return@matchAllMethodIndicesForEach
                val call = getInstruction<Instruction>(i + 1) as? Instruction35c ?: return@matchAllMethodIndicesForEach
                val setter = call.reference as? MethodReference ?: return@matchAllMethodIndicesForEach
                val key = getInstruction<Instruction>(i) as? OneRegisterInstruction ?: return@matchAllMethodIndicesForEach
                val inv = getInstruction<Instruction>(i - 1) as? Instruction22b ?: return@matchAllMethodIndicesForEach
                val result = getInstruction<Instruction>(i - 2) as? OneRegisterInstruction ?: return@matchAllMethodIndicesForEach
                val test = getInstruction<Instruction>(i - 3) as? Instruction35c ?: return@matchAllMethodIndicesForEach
                val flag = test.reference as? MethodReference ?: return@matchAllMethodIndicesForEach
                if (call.opcode != Opcode.INVOKE_VIRTUAL || call.registerCount != 3 ||
                    setter.definingClass != "Lcom/opera/android/settings/SettingsManager;" ||
                    setter.parameterTypes.map { it.toString() } != listOf("I", "Ljava/lang/String;") ||
                    setter.returnType != "V" || key.registerA != call.registerE ||
                    inv.opcode != Opcode.XOR_INT_LIT8 || inv.narrowLiteral != 1 ||
                    inv.registerA != call.registerD || inv.registerB != result.registerA ||
                    result.opcode != Opcode.MOVE_RESULT || test.opcode != Opcode.INVOKE_VIRTUAL ||
                    flag.returnType != "Z" || flag.parameterTypes.map { it.toString() } != listOf("I")
                ) return@matchAllMethodIndicesForEach
                replaceInstruction(i + 1, BuilderInstruction10x(Opcode.NOP))
                writes++
            }
            if (writes != 1) throw PatchException("Expected one trending configuration write, found $writes")
            println("Retained trending preference during configuration")
        }
    }
}
