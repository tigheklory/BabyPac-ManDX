// Post-script: control flow the disassembler cannot know (tools/analysis/ti99_seeds.py):
// calls followed by inline data fall through after the data; B @>6036 returns. Then the
// changed code is analyzed again. Deterministic.
// @category BabyPacManDX
import java.nio.file.Files;
import java.nio.file.Path;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.FlowOverride;
import ghidra.program.model.listing.Instruction;

public class FixTI99Flow extends GhidraScript {
    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        int fixed = 0;
        for (int pass = 0; pass < 3; pass++) {
            for (String line : Files.readAllLines(Path.of(args[0]))) {
                if (line.startsWith("#") || line.isBlank()) continue;
                String[] f = line.split("\t");
                Address at = toAddr(Long.parseLong(f[1], 16));
                Instruction ins = getInstructionAt(at);
                if (ins == null) continue;
                if (f[0].equals("inline") || f[0].equals("farcall")) {
                    int n = f[0].equals("farcall") ? 2 : Integer.parseInt(f[2]);
                    Address next = at.add(4 + n);
                    if (!next.equals(ins.getFallThrough())) { ins.setFallThrough(next); fixed++; }
                    if (getInstructionAt(next) == null) disassemble(next);
                } else if (f[0].equals("return") && ins.getFlowOverride() != FlowOverride.RETURN) {
                    ins.setFlowOverride(FlowOverride.RETURN);
                    fixed++;
                }
            }
            analyzeChanges(currentProgram);
        }
        println("FixTI99Flow: " + fixed + " flow fixes");
    }
}
