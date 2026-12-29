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

    public static void main(String[] args) throws Exception {
        if (args.length != 2 || !Set.of("stock", "direct").contains(args[1])) {
            throw new IllegalArgumentException("Expected export.apk and stock or direct");
        }
        boolean direct = args[1].equals("direct");
        var remaining = new HashSet<>(Set.of(APP, BROWSER, DISPATCHER));
        var dex = DexFileFactory.loadDexContainer(new File(args[0]), Opcodes.getDefault());
        for (String file : dex.getDexEntryNames()) {
            for (var cls : dex.getEntry(file).getDexFile().getClasses()) {
                String owner = cls.getType();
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
        if (!remaining.isEmpty()) throw new AssertionError("Missing " + remaining);
        System.out.println("PASS " + args[1] + " launch and incoming links, original gate retained");
    }
}
