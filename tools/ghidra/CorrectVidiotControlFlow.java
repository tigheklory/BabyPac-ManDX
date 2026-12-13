// Apply narrowly verified MC6809 flow corrections to the original set-1 Vidiot ROM.
// @category BabyPacManDX

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.program.model.listing.FlowOverride;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.symbol.RefType;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceManager;

public class CorrectVidiotControlFlow extends GhidraScript {
    private static final String CORRECTION_VERSION = "1";
    private static final long ROM_START = 0x8000;
    private static final long ROM_END = 0xffff;

    private record Rule(long address, String kind, byte[] expectedBytes, String evidence) {}
    private record Result(long address, String instruction, String correction,
            String before, String after, boolean changed, String evidence) {}

    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "CorrectVidiotControlFlow requires <rules.tsv> <output-dir>");
        }
        if (!"6809:BE:16:default".equals(currentProgram.getLanguageID().getIdAsString())) {
            throw new IllegalStateException("control-flow rules require MC6809");
        }

        Path output = Path.of(args[1]);
        Files.createDirectories(output);
        List<Result> results = new ArrayList<>();
        int returnRules = 0;
        int branchRules = 0;
        int mutations = 0;

        for (Rule rule : readRules(Path.of(args[0]))) {
            Instruction instruction = requireInstruction(rule);
            FlowOverride desired;
            if ("return".equals(rule.kind())) {
                desired = FlowOverride.RETURN;
                returnRules++;
            }
            else if ("branch".equals(rule.kind())) {
                desired = FlowOverride.BRANCH;
                branchRules++;
            }
            else {
                throw new IllegalArgumentException("unknown correction kind: " + rule.kind());
            }
            FlowOverride before = instruction.getFlowOverride();
            boolean changed = before != desired;
            if (changed) {
                instruction.setFlowOverride(desired);
                mutations++;
            }
            results.add(new Result(rule.address(), instruction.toString(),
                "flow-override-" + rule.kind(), before.name(), desired.name(), changed,
                rule.evidence()));
        }

        ReferenceManager references = currentProgram.getReferenceManager();
        int directCallReferences = 0;
        int directJumpReferences = 0;
        InstructionIterator instructions = currentProgram.getListing().getInstructions(
            new AddressSet(toAddr(ROM_START), toAddr(ROM_END)), true);
        while (instructions.hasNext()) {
            Instruction instruction = instructions.next();
            byte[] bytes = instruction.getBytes();
            if (bytes.length == 0) {
                continue;
            }
            int opcode = Byte.toUnsignedInt(bytes[0]);
            RefType desired = null;
            String correction = null;
            if (opcode == 0xbd && "JSR".equals(instruction.getMnemonicString())) {
                desired = RefType.UNCONDITIONAL_CALL;
                correction = "extended-jsr-direct-call";
            }
            else if (opcode == 0x7e && "JMP".equals(instruction.getMnemonicString())) {
                desired = RefType.UNCONDITIONAL_JUMP;
                correction = "extended-jmp-direct-jump";
            }
            if (desired == null) {
                continue;
            }

            for (Reference reference : instruction.getReferencesFrom()) {
                if (!reference.getReferenceType().isFlow()) {
                    continue;
                }
                RefType before = reference.getReferenceType();
                boolean changed = before != desired;
                if (changed) {
                    references.updateRefType(reference, desired);
                    mutations++;
                }
                if (desired == RefType.UNCONDITIONAL_CALL) {
                    directCallReferences++;
                }
                else {
                    directJumpReferences++;
                }
                results.add(new Result(instruction.getAddress().getOffset(),
                    instruction.toString(), correction, before.getName(), desired.getName(),
                    changed, "The extended operand encodes a fixed 16-bit destination."));
            }
        }

        Instruction resetJump = currentProgram.getListing().getInstructionAt(toAddr(0x8786));
        for (Reference reference : resetJump.getReferencesFrom()) {
            if (reference.getReferenceType().isCall()) {
                RefType before = reference.getReferenceType();
                references.updateRefType(reference, RefType.COMPUTED_JUMP);
                mutations++;
                results.add(new Result(0x8786, resetJump.toString(),
                    "reset-vector-indirect-jump", before.getName(),
                    RefType.COMPUTED_JUMP.getName(), true,
                    "Opcode $6E is JMP; the target is read indirectly from $FFFE."));
            }
        }

        writeResults(output.resolve("control_flow_corrections.tsv"), results);
        writeStats(output.resolve("control_flow_correction_stats.json"), returnRules,
            branchRules, directCallReferences, directJumpReferences, mutations);
        Files.writeString(output.resolve("control_flow_version.txt"),
            CORRECTION_VERSION + "\n", StandardCharsets.UTF_8);
        println(String.format(
            "BPDX flow corrections: returns=%d branches=%d direct_calls=%d direct_jumps=%d mutations=%d",
            returnRules, branchRules, directCallReferences, directJumpReferences, mutations));
    }

    private List<Rule> readRules(Path path) throws Exception {
        List<Rule> rules = new ArrayList<>();
        try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isBlank() || line.startsWith("#")) {
                    continue;
                }
                String[] fields = line.split("\\t", 4);
                if (fields.length != 4) {
                    throw new IllegalArgumentException("invalid control-flow rule: " + line);
                }
                rules.add(new Rule(Long.parseLong(fields[0], 16), fields[1],
                    parseHex(fields[2]), fields[3]));
            }
        }
        return rules;
    }

    private Instruction requireInstruction(Rule rule) throws Exception {
        Address address = toAddr(rule.address());
        Instruction instruction = currentProgram.getListing().getInstructionAt(address);
        if (instruction == null) {
            throw new IllegalStateException(String.format(
                "required instruction missing at $%04X", rule.address()));
        }
        byte[] actual = instruction.getBytes();
        byte[] expected = rule.expectedBytes();
        if (actual.length < expected.length) {
            throw new IllegalStateException("short instruction at " + address);
        }
        for (int i = 0; i < expected.length; i++) {
            if (actual[i] != expected[i]) {
                throw new IllegalStateException(String.format(
                    "byte mismatch at $%04X; refusing flow override", rule.address()));
            }
        }
        return instruction;
    }

    private byte[] parseHex(String value) {
        if ((value.length() & 1) != 0) {
            throw new IllegalArgumentException("odd expected byte string: " + value);
        }
        byte[] result = new byte[value.length() / 2];
        for (int i = 0; i < result.length; i++) {
            result[i] = (byte) Integer.parseInt(value.substring(i * 2, i * 2 + 2), 16);
        }
        return result;
    }

    private void writeResults(Path path, List<Result> results) throws Exception {
        try (BufferedWriter writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
            writer.write("address\tinstruction\tcorrection\tbefore\tafter\tchanged\tevidence\n");
            for (Result result : results) {
                writer.write(String.format("%04X\t%s\t%s\t%s\t%s\t%s\t%s\n",
                    result.address() & 0xffff, tsv(result.instruction()), result.correction(),
                    result.before(), result.after(), result.changed(), tsv(result.evidence())));
            }
        }
    }

    private void writeStats(Path path, int returns, int branches, int directCalls,
            int directJumps, int mutations) throws Exception {
        String json = "{\n" +
            "  \"correction_version\": \"" + CORRECTION_VERSION + "\",\n" +
            "  \"verified_return_overrides\": " + returns + ",\n" +
            "  \"verified_branch_overrides\": " + branches + ",\n" +
            "  \"extended_jsr_references\": " + directCalls + ",\n" +
            "  \"extended_jmp_references\": " + directJumps + ",\n" +
            "  \"mutations_this_pass\": " + mutations + "\n" +
            "}\n";
        Files.writeString(path, json, StandardCharsets.UTF_8);
    }

    private String tsv(String value) {
        return value.replace("\t", " ").replace("\r", " ").replace("\n", " ");
    }
}
