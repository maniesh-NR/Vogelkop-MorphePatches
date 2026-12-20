package app.template.patches.opera.settings

import app.morphe.patcher.extensions.InstructionExtensions.replaceInstruction
import app.morphe.patcher.patch.PatchException
import app.morphe.patcher.patch.classDefForEach
import app.morphe.patcher.patch.mutableClassDefBy
import app.morphe.patcher.patch.patch
import app.template.patches.opera.OPERA_MINI_DIRECT_COMPATIBILITY
import com.android.tools.smali.dexlib2.Opcode
import com.android.tools.smali.dexlib2.builder.instruction.BuilderInstruction11n
import com.android.tools.smali.dexlib2.iface.instruction.*
import com.android.tools.smali.dexlib2.iface.instruction.formats.Instruction35c
import com.android.tools.smali.dexlib2.iface.reference.*

import com.android.tools.smali.dexlib2.builder.instruction.BuilderInstruction35c
import com.android.tools.smali.dexlib2.iface.instruction.formats.Instruction3rc

@Suppress("unused")
val miniPrivateDefaults = patch(
    name = "Mini private defaults",
    description = "Start with six optional data choices and usage reports off and ad blocking on. Keep the consent screen and manual controls.",
    default = false,
) {
    compatibleWith(OPERA_MINI_DIRECT_COMPATIBILITY)
    execute {
        var consent = false
        var settings = false
        classDefForEach { cls ->
            fun reject(): Nothing = throw PatchException("Unexpected Mini 99.8 settings layout in ${cls.type}")
            if (cls.type == "Lfxa\$b;") {
                val m = mutableClassDefBy(cls).methods.singleOrNull {
                    it.name == "<init>" && it.parameterTypes.map { t -> t.toString() } == listOf("I")
                } ?: reject()
                val code = m.implementation?.instructions?.toList() ?: reject()
                if (code.size != 9 || code[6].opcode != Opcode.MOVE_OBJECT || code.last().opcode != Opcode.RETURN_VOID) reject()
                val call = code[7] as? Instruction3rc ?: reject()
                val ctor = call.reference as? MethodReference ?: reject()
                if (call.opcode != Opcode.INVOKE_DIRECT_RANGE || call.startRegister != 0 || call.registerCount != 7 ||
                    ctor.definingClass != cls.type || ctor.name != "<init>" ||
                    ctor.parameterTypes.map { it.toString() } != List(6) { "Z" }) reject()
                for ((i, reg) in listOf(5, 6, 1, 2, 3, 4).withIndex()) {
                    val op = code[i]
                    if (op.opcode != Opcode.CONST_4 || (op as OneRegisterInstruction).registerA != reg ||
                        (op as NarrowLiteralInstruction).narrowLiteral != 1) reject()
                    m.replaceInstruction(i, BuilderInstruction11n(Opcode.CONST_4, reg, 0))
                }
                consent = true
            }
            if (cls.type != "Lcqz;") return@classDefForEach
            val m = mutableClassDefBy(cls).methods.singleOrNull { it.name == "<init>" } ?: reject()
            val code = m.implementation?.instructions?.toList() ?: reject()
            val keys = setOf("ga_usage_statistics", "default_ad_blocking", "default_news_notifications",
                "shake_win_notifications", "mobile_missions_notifications", "mobile_missions_enabled")
            val seen = mutableSetOf<String>()
            for ((i, op) in code.withIndex()) {
                val key = ((op as? ReferenceInstruction)?.reference as? StringReference)?.string ?: continue
                if (key !in keys) continue
                val on = key == "default_ad_blocking"
                val call = code.getOrNull(i + 1) as? Instruction35c ?: reject()
                val ref = call.reference as? MethodReference ?: reject()
                if (!seen.add(key) || call.opcode != Opcode.INVOKE_VIRTUAL || call.registerCount != 3 ||
                    call.registerC != 0 || call.registerD != (op as OneRegisterInstruction).registerA ||
                    call.registerE != (if (on) 3 else 8) || ref.definingClass != "Landroid/os/BaseBundle;" ||
                    ref.name != "putInt" || ref.parameterTypes.map { it.toString() } != listOf("Ljava/lang/String;", "I")) reject()
                for (reg in listOf(3, 8)) {
                    val literal = code.take(i).lastOrNull { it.opcode.setsRegister() && (it as? OneRegisterInstruction)?.registerA == reg } ?: reject()
                    if (literal.opcode != Opcode.CONST_4 || (literal as NarrowLiteralInstruction).narrowLiteral != (if (reg == 8) 1 else 0)) reject()
                }
                m.replaceInstruction(i + 1, BuilderInstruction35c(Opcode.INVOKE_VIRTUAL, 3, 0, call.registerD,
                    if (on) 8 else 3, 0, 0, call.reference))
            }
            if (seen != keys) reject()
            settings = true
        }
        if (!settings || !consent) throw PatchException("Missing Mini privacy settings")
    }
}
