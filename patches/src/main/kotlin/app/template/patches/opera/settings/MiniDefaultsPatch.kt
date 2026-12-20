package app.template.patches.opera.settings

import app.morphe.patcher.extensions.InstructionExtensions.replaceInstruction
import app.morphe.patcher.extensions.InstructionExtensions.addInstructions
import com.android.tools.smali.dexlib2.builder.instruction.BuilderInstruction21c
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
            // v0 holds SharedPreferences. v2 and v3 are uninitialized here.
            // Seed only absent preferences, before the migration and onboarding code.
            val prefIndex = code.indexOfFirst {
                it.opcode == Opcode.IPUT_OBJECT && ((it as ReferenceInstruction).reference as? FieldReference)?.type ==
                    "Landroid/content/SharedPreferences;"
            }
            val store = code.getOrNull(prefIndex) as? TwoRegisterInstruction ?: reject()
            if (store.registerA != 0 || store.registerB != 1 || code[prefIndex+1].opcode != Opcode.MOVE_OBJECT_FROM16) reject()
            val choices = listOf("collect_general_interests",
                "collect_general_news_topics",
                "collect_precise_location",
                "personalized_news_feed",
                "personalized_ads",
                "user_profiling")
            m.addInstructions(prefIndex+1, choices.mapIndexed { index, key ->
                """
                const-string v2, "$key"
                invoke-interface {v0, v2}, Landroid/content/SharedPreferences;->contains(Ljava/lang/String;)Z
                move-result v3
                if-nez v3, :preserve$index
                invoke-interface {v0}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences${'$'}Editor;
                move-result-object v4
                const/4 v3, 0x0
                invoke-interface {v4, v2, v3}, Landroid/content/SharedPreferences${'$'}Editor;->putInt(Ljava/lang/String;I)Landroid/content/SharedPreferences${'$'}Editor;
                invoke-interface {v4}, Landroid/content/SharedPreferences${'$'}Editor;->apply()V
                :preserve$index
                nop
                """.trimIndent()
            }.joinToString("\n"))
            settings = true
        }
        if (!settings || !consent) throw PatchException("Missing Mini privacy settings")
    }
}

@Suppress("unused")
val miniSpeedDial = patch(
    name = "Mini Speed Dial only",
    description = "Default the start page to Speed Dial only instead of the news and entertainment tabs.",
    default = false,
) {
    compatibleWith(OPERA_MINI_DIRECT_COMPATIBILITY)
    execute {
        var matches = 0
        classDefForEach { cls ->
            if (cls.type != "Lcqz;") return@classDefForEach
            val m = mutableClassDefBy(cls).methods.single { it.name == "<init>" }
            val code = m.implementation!!.instructions.toList()
            for ((i, op) in code.withIndex()) {
                val key = ((op as? ReferenceInstruction)?.reference as? StringReference)?.string ?: continue
                if (key !in setOf("start_page_tabs","start_page_entertainment_channels")) continue
                val call = code[i+1] as Instruction35c
                val ref = call.reference as MethodReference
                if (ref.name != "putInt" || ref.definingClass != "Landroid/os/BaseBundle;" ||
                    call.registerC != 0 || call.registerD != 12 || call.registerE != if (key == "start_page_tabs") 3 else 8)
                    throw PatchException("Unknown Mini tab setup")
                m.replaceInstruction(i+1, BuilderInstruction35c(Opcode.INVOKE_VIRTUAL, 3, 0, 12,
                    if (key == "start_page_tabs") 8 else 3, 0, 0, ref))
                matches++
            }
        }
        if (matches != 2) throw PatchException("Expected two Mini start page defaults")
    }
}

@Suppress("unused")
val miniSports = patch(
    name = "Mini quiet sports defaults",
    description = "Start with football, odds, the scoreboard and sports navigation off. Server overrides may still apply.",
    default = false,
) {
    compatibleWith(OPERA_MINI_DIRECT_COMPATIBILITY)
    execute {
        var changed = false
        classDefForEach { cls ->
            if (cls.type != "Lpe10;") return@classDefForEach
            val m = mutableClassDefBy(cls).methods.single { it.name == "<clinit>" }
            val ops = m.implementation!!.instructions.toList()
            val bool = (ops[1] as ReferenceInstruction).reference as FieldReference
            val off = ops.mapNotNull { (it as? ReferenceInstruction)?.reference as? FieldReference }
                .first { it.name == "FALSE" && it.definingClass == "Ljava/lang/Boolean;" }
            val flags = ops.mapIndexedNotNull { i, op ->
                val call = op as? Instruction35c ?: return@mapIndexedNotNull null
                if (call.registerD != 1 || (call.reference as? MethodReference)?.definingClass != "Lu3x\$a;") return@mapIndexedNotNull null
                ((ops[i-1] as? ReferenceInstruction)?.reference as? StringReference)?.string
            }
            if (flags != listOf("football_available", "football_enabled", "football_odds_huid_extension_present",
                "sports_scoreboard_enabled", "sports_navigation_shortcut_enabled") ||
                bool.name != "TRUE" || bool.definingClass != off.definingClass || (ops[1] as OneRegisterInstruction).registerA != 1)
                throw PatchException("Unexpected sports keys: $flags")
            m.replaceInstruction(1, BuilderInstruction21c(Opcode.SGET_OBJECT, 1, off))
            changed = true
        }
        if (!changed) throw PatchException("Mini sports preferences missing")
    }
}
