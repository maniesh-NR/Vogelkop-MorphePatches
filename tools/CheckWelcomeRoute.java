import com.android.tools.smali.dexlib2.DexFileFactory;
import com.android.tools.smali.dexlib2.Opcode;
import com.android.tools.smali.dexlib2.Opcodes;
import com.android.tools.smali.dexlib2.iface.instruction.Instruction;
import com.android.tools.smali.dexlib2.iface.instruction.NarrowLiteralInstruction;
import com.android.tools.smali.dexlib2.iface.instruction.OneRegisterInstruction;
import com.android.tools.smali.dexlib2.iface.instruction.ReferenceInstruction;

import java.io.File;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Set;
import java.util.List;
import java.util.Map;
import com.android.tools.smali.dexlib2.iface.ClassDef;

/** Verify the actual startup code in a Manager export, including secondary DEX files. */
public class CheckWelcomeRoute {
    private static final String PREFIX = "Lcom/opera/android/";
    private static final String BROWSER = PREFIX + "BrowserActivity;";
    private static final String DISPATCHER = PREFIX + "IntentDispatcherActivity;";
    private static final String APP = PREFIX + "OperaApplication;";
    private static final String GATE = APP + "->a()Z";

    private static String ref(Instruction ins) {
        return ins instanceof ReferenceInstruction r ? r.getReference().toString() : "";
    }

    private static void verifyResult(List<Instruction> code, int index, boolean direct,
                                     Opcode stock, int value, String owner) {
        var ins = code.get(index);
        if (ins.getOpcode() != (direct ? Opcode.CONST_4 : stock) ||
                (direct && ((NarrowLiteralInstruction) ins).getNarrowLiteral() != value))
            throw new AssertionError("Incorrect route in " + owner);
    }

    private static List<Instruction> onCreate(ClassDef cls) {
        for (var m : cls.getMethods()) {
            if (m.toString().equals(cls.getType() + "->onCreate(Landroid/os/Bundle;)V")) {
                var code = new ArrayList<Instruction>();
                m.getImplementation().getInstructions().forEach(code::add);
                return code;
            }
        }
        throw new AssertionError("Missing onCreate " + cls.getType());
    }

    private static int unique(List<Instruction> code, String reference) {
        int found = -1;
        for (int i = 0; i < code.size(); i++) {
            if (!reference.equals(ref(code.get(i)))) continue;
            if (found >= 0) throw new AssertionError("Repeated " + reference);
            found = i;
        }
        if (found < 0) throw new AssertionError("Missing " + reference);
        return found;
    }

    private static void checkVariant(Map<String, ClassDef> classes, boolean direct) {
        String gx = "Lcom/opera/gx/MainActivity;";
        if (classes.containsKey(gx)) {
            var code = onCreate(classes.get(gx));
            int start = unique(code, "Lci8;->V:Lci8;");
            verifyResult(code, start + 4, direct, Opcode.MOVE_RESULT, 1, gx);
            if (code.get(start + 5).getOpcode() != Opcode.IF_NEZ ||
                    !ref(code.get(start + 7)).equals("Lcom/opera/gx/WelcomeActivity;"))
                throw new AssertionError("Missing GX welcome branch");
            return;
        }
        String mini = "Lcom/opera/mini/android/Browser;";
        var browser = classes.get(mini);
        if (browser == null) throw new AssertionError("Unknown browser family");
        String launcher = browser.getSuperclass();
        if (!Set.of("Lil10;", "Lqy10;").contains(launcher))
            throw new AssertionError("Unknown Mini layout");
        String content = launcher.equals("Lil10;") ? PREFIX + "c0;" : PREFIX + "d0;";
        var code = onCreate(classes.get(launcher));
        int start = unique(code, launcher + "->b0()Landroidx/fragment/app/Fragment;");
        verifyResult(code, start + 1, direct, Opcode.MOVE_RESULT_OBJECT, 0, launcher);
        if (code.get(start + 2).getOpcode() != Opcode.IF_NEZ ||
                !ref(code.get(start + 3)).equals(launcher + "->d0()V"))
            throw new AssertionError("Missing normal Mini intent delivery");
        code = onCreate(classes.get(content));
        start = unique(code, "eula_privacy_accepted");
        verifyResult(code, start + 2, direct, Opcode.MOVE_RESULT, 1, content);
        if (code.get(start + 3).getOpcode() != Opcode.IF_EQZ)
            throw new AssertionError("Missing Mini content route");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !Set.of("stock", "direct").contains(args[1])) {
            throw new IllegalArgumentException("Expected export.apk and stock or direct");
        }
        boolean direct = args[1].equals("direct");
        var remaining = new HashSet<>(Set.of(APP, BROWSER, DISPATCHER));
        var dex = DexFileFactory.loadDexContainer(new File(args[0]), Opcodes.getDefault());
        var classes = new java.util.HashMap<String, ClassDef>();
        var variantClasses = Set.of("Lcom/opera/gx/MainActivity;", "Lcom/opera/mini/android/Browser;",
                "Lil10;", "Lqy10;", PREFIX + "c0;", PREFIX + "d0;");
        for (String file : dex.getDexEntryNames()) {
            for (var cls : dex.getEntry(file).getDexFile().getClasses()) {
                String owner = cls.getType();
                if (variantClasses.contains(owner)) classes.put(owner, cls);
                if (!Set.of(APP, BROWSER, DISPATCHER).contains(owner)) continue;
                for (var m : cls.getMethods()) {
                    String name = owner.equals(APP) ? GATE : owner + "->onCreate(Landroid/os/Bundle;)V";
                    if (!m.toString().equals(name)) continue;
                    if (!remaining.remove(owner)) throw new AssertionError("Duplicate " + name);
                    var code = new ArrayList<Instruction>();
                    m.getImplementation().getInstructions().forEach(code::add);
                    if (owner.equals(APP)) {
                        // Do not globally force acceptance or replace the preferences check.
                        var keys = code.stream().map(CheckWelcomeRoute::ref).toList();
                        if (!keys.contains("eula_accepted.gdpr") || !keys.contains("pushed.sequence"))
                            throw new AssertionError("Missing original preferences check");
                        continue;
                    }
                    int matches = 0;
                    for (int i = 0; i < code.size(); i++) {
                        if (!GATE.equals(ref(code.get(i)))) continue;
                        matches++;
                        var result = code.get(i + 1);
                        var branch = code.get(i + (owner.equals(BROWSER) ? 4 : 2));
                        if (result.getOpcode() != (direct ? Opcode.CONST_4 : Opcode.MOVE_RESULT)
                                || (direct && ((NarrowLiteralInstruction) result).getNarrowLiteral() != 1)
                                || branch.getOpcode() != Opcode.IF_EQZ
                                || ((OneRegisterInstruction) result).getRegisterA() !=
                                   ((OneRegisterInstruction) branch).getRegisterA())
                            throw new AssertionError("Incorrect " + args[1] + " route in " + name);
                    }
                    if (matches != 1) throw new AssertionError("Expected one first-run branch in " + name);
                }
            }
        }
        if (remaining.size() == 3) checkVariant(classes, direct);
        else if (!remaining.isEmpty()) throw new AssertionError("Missing " + remaining);
        System.out.println("PASS " + args[1] + " launch and incoming links, original gate retained");
    }
}
