// Export documentation-only C pseudocode, inventories, xrefs, failures, and coverage.
// @category BabyPacManDX

import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import ghidra.app.decompiler.DecompileResults;
import ghidra.app.decompiler.DecompiledFunction;
import ghidra.app.decompiler.parallel.DecompilerCallback;
import ghidra.app.decompiler.parallel.ParallelDecompiler;
import ghidra.app.script.GhidraScript;
import ghidra.framework.Application;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Data;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.Symbol;
import ghidra.program.model.symbol.SymbolTable;
import ghidra.util.task.TaskMonitor;

public class ExportVidiot extends GhidraScript {
    private static final long ROM_START = 0x8000;
    private static final long ROM_END = 0xffff;
    private static final long[] SPOT_ADDRESSES = {
        0x8091, 0x8123, 0x8502, 0x8a3a, 0x8a52, 0xa01f, 0xa120
    };

    private record ExportResult(Function function, boolean success, boolean timedOut,
            String cText, String message) {}

    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 4) {
            throw new IllegalArgumentException(
                "ExportVidiot requires <output-dir> <analysis-timer-file> <mode> <workers>");
        }

        Path output = Path.of(args[0]);
        Path functionsDirectory = output.resolve("functions");
        Files.createDirectories(functionsDirectory);
        deleteMatching(functionsDirectory, ".c");

        long analysisStarted = Long.parseLong(
            Files.readString(Path.of(args[1]), StandardCharsets.UTF_8).trim());
        double analysisSeconds = (System.nanoTime() - analysisStarted) / 1_000_000_000.0;
        long exportStarted = System.nanoTime();

        List<Function> functions = collectRomFunctions();
        List<ExportResult> results = decompile(functions);
        results.sort(Comparator.comparingLong(
            result -> result.function().getEntryPoint().getOffset()));

        Map<Long, ExportResult> resultsByEntry = new HashMap<>();
        for (ExportResult result : results) {
            resultsByEntry.put(result.function().getEntryPoint().getOffset(), result);
            if (result.success()) {
                writeC(functionsDirectory, result);
            }
        }

        writeInventory(output.resolve("functions.csv"), results);
        writeFailures(output.resolve("failures.tsv"), results);
        writeCrossReferences(output.resolve("xrefs.tsv"), functions);
        writeSpotChecks(output.resolve("spot_checks.tsv"), resultsByEntry);

        long[] coverage = calculateCoverage();
        long successCount = results.stream().filter(ExportResult::success).count();
        long failureCount = results.size() - successCount;
        double exportSeconds = (System.nanoTime() - exportStarted) / 1_000_000_000.0;
        writeStats(output.resolve("stats.json"), args[2], Integer.parseInt(args[3]),
            functions.size(), successCount, failureCount, coverage, analysisSeconds,
            exportSeconds);

        println(String.format(
            "BPDX export complete: functions=%d success=%d failed=%d code=%d data=%d unclassified=%d",
            functions.size(), successCount, failureCount, coverage[0], coverage[1], coverage[2]));
    }

    private List<Function> collectRomFunctions() {
        List<Function> functions = new ArrayList<>();
        FunctionIterator iterator = currentProgram.getFunctionManager().getFunctions(true);
        while (iterator.hasNext()) {
            Function function = iterator.next();
            long entry = function.getEntryPoint().getOffset();
            if (entry >= ROM_START && entry <= ROM_END) {
                functions.add(function);
            }
        }
        return functions;
    }

    private List<ExportResult> decompile(List<Function> functions) throws Exception {
        DecompilerCallback<ExportResult> callback = new DecompilerCallback<>(currentProgram,
            decompiler -> {
                decompiler.toggleCCode(true);
                decompiler.toggleSyntaxTree(true);
                decompiler.setSimplificationStyle("decompile");
            }) {
                @Override
                public ExportResult process(DecompileResults results, TaskMonitor taskMonitor) {
                    Function function = results.getFunction();
                    DecompiledFunction decompiled = results.getDecompiledFunction();
                    boolean success = results.decompileCompleted() && decompiled != null;
                    String cText = success ? decompiled.getC() : "";
                    String message = results.getErrorMessage();
                    if (message == null) {
                        message = "";
                    }
                    return new ExportResult(function, success, results.isTimedOut(), cText,
                        message);
                }
            };
        callback.setTimeout(60);
        try {
            return ParallelDecompiler.decompileFunctions(callback, functions, monitor);
        }
        finally {
            callback.dispose();
        }
    }

    private void writeC(Path directory, ExportResult result) throws Exception {
        Function function = result.function();
        String fileName = address(function.getEntryPoint()) + "_" +
            safeName(function.getName()) + ".c";
        String header = "/* Documentation-only Ghidra pseudocode.\n" +
            " * Original set-1 Vidiot ROM; do not use as production source.\n" +
            " * Function: " + function.getName() + " at $" +
            address(function.getEntryPoint()) + "\n" +
            " */\n\n";
        Files.writeString(directory.resolve(fileName), header + result.cText(),
            StandardCharsets.UTF_8);
    }

    private void writeInventory(Path path, List<ExportResult> results) throws Exception {
        Listing listing = currentProgram.getListing();
        Map<Long, Set<Long>> callers = new HashMap<>();
        Map<Long, Set<Long>> callees = new HashMap<>();
        collectCallGraph(results, callers, callees);
        try (BufferedWriter writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
            writer.write("entry,name,body_bytes,instruction_bytes,callers,callees,status,c_file,message\n");
            for (ExportResult result : results) {
                Function function = result.function();
                long entry = function.getEntryPoint().getOffset();
                long instructionBytes = 0;
                InstructionIterator instructions = listing.getInstructions(function.getBody(), true);
                while (instructions.hasNext()) {
                    instructionBytes += instructions.next().getLength();
                }
                String cFile = result.success() ? "functions/" + address(function.getEntryPoint()) +
                    "_" + safeName(function.getName()) + ".c" : "";
                writer.write(csv(address(function.getEntryPoint())) + "," +
                    csv(function.getName()) + "," + function.getBody().getNumAddresses() + "," +
                    instructionBytes + "," + callers.getOrDefault(entry, Set.of()).size() + "," +
                    callees.getOrDefault(entry, Set.of()).size() + "," +
                    (result.success() ? "success" : "failed") + "," + csv(cFile) + "," +
                    csv(result.message()) + "\n");
            }
        }
    }

    private void collectCallGraph(List<ExportResult> results, Map<Long, Set<Long>> callers,
            Map<Long, Set<Long>> callees) {
        Listing listing = currentProgram.getListing();
        for (ExportResult result : results) {
            Function source = result.function();
            long sourceEntry = source.getEntryPoint().getOffset();
            InstructionIterator instructions = listing.getInstructions(source.getBody(), true);
            while (instructions.hasNext()) {
                for (Reference reference : instructions.next().getReferencesFrom()) {
                    if (!reference.getReferenceType().isCall()) {
                        continue;
                    }
                    Function target = getFunctionAt(reference.getToAddress());
                    if (target == null) {
                        continue;
                    }
                    long targetEntry = target.getEntryPoint().getOffset();
                    callees.computeIfAbsent(sourceEntry, ignored -> new HashSet<>()).add(targetEntry);
                    callers.computeIfAbsent(targetEntry, ignored -> new HashSet<>()).add(sourceEntry);
                }
            }
        }
    }

    private void writeFailures(Path path, List<ExportResult> results) throws Exception {
        try (BufferedWriter writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
            writer.write("entry\tname\ttimed_out\tmessage\n");
            for (ExportResult result : results) {
                if (!result.success()) {
                    writer.write(address(result.function().getEntryPoint()) + "\t" +
                        tsv(result.function().getName()) + "\t" + result.timedOut() + "\t" +
                        tsv(result.message()) + "\n");
                }
            }
        }
    }

    private void writeCrossReferences(Path path, List<Function> functions) throws Exception {
        Listing listing = currentProgram.getListing();
        SymbolTable symbols = currentProgram.getSymbolTable();
        try (BufferedWriter writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
            writer.write("source_function\tfrom\ttype\tto\ttarget_function\ttarget_symbol\n");
            for (Function function : functions) {
                InstructionIterator instructions = listing.getInstructions(function.getBody(), true);
                while (instructions.hasNext()) {
                    Instruction instruction = instructions.next();
                    for (Reference reference : instruction.getReferencesFrom()) {
                        Function targetFunction = getFunctionContaining(reference.getToAddress());
                        Symbol symbol = symbols.getPrimarySymbol(reference.getToAddress());
                        writer.write(address(function.getEntryPoint()) + "\t" +
                            address(reference.getFromAddress()) + "\t" +
                            tsv(reference.getReferenceType().getName()) + "\t" +
                            address(reference.getToAddress()) + "\t" +
                            (targetFunction == null ? "" : address(targetFunction.getEntryPoint())) +
                            "\t" + (symbol == null ? "" : tsv(symbol.getName(true))) + "\n");
                    }
                }
            }
        }
    }

    private void writeSpotChecks(Path path, Map<Long, ExportResult> resultsByEntry)
            throws Exception {
        Listing listing = currentProgram.getListing();
        try (BufferedWriter writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
            writer.write("address\tinstruction\tcontaining_function\tfunction_name\tc_file\n");
            for (long offset : SPOT_ADDRESSES) {
                Address spot = toAddr(offset);
                Instruction instruction = listing.getInstructionAt(spot);
                Function function = getFunctionContaining(spot);
                ExportResult result = function == null ? null :
                    resultsByEntry.get(function.getEntryPoint().getOffset());
                String cFile = result != null && result.success() ? "functions/" +
                    address(function.getEntryPoint()) + "_" + safeName(function.getName()) +
                    ".c" : "";
                writer.write(address(spot) + "\t" +
                    (instruction == null ? "MISSING" : tsv(instruction.toString())) + "\t" +
                    (function == null ? "" : address(function.getEntryPoint())) + "\t" +
                    (function == null ? "" : tsv(function.getName())) + "\t" + cFile + "\n");
            }
        }
    }

    private long[] calculateCoverage() {
        Listing listing = currentProgram.getListing();
        long code = 0;
        long data = 0;
        long unclassified = 0;
        for (long offset = ROM_START; offset <= ROM_END; offset++) {
            Address address = toAddr(offset);
            Instruction instruction = listing.getInstructionContaining(address);
            if (instruction != null) {
                code++;
                continue;
            }
            Data definedData = listing.getDefinedDataContaining(address);
            if (definedData != null) {
                data++;
            }
            else {
                unclassified++;
            }
        }
        return new long[] { code, data, unclassified };
    }

    private void writeStats(Path path, String mode, int workers, int discovered,
            long succeeded, long failed, long[] coverage, double analysisSeconds,
            double exportSeconds) throws Exception {
        String json = "{\n" +
            "  \"generated_at\": \"" + json(Instant.now().toString()) + "\",\n" +
            "  \"mode\": \"" + json(mode) + "\",\n" +
            "  \"ghidra_version\": \"" + json(Application.getApplicationVersion()) + "\",\n" +
            "  \"language\": \"" + json(currentProgram.getLanguageID().getIdAsString()) + "\",\n" +
            "  \"compiler_spec\": \"" +
                json(currentProgram.getCompilerSpec().getCompilerSpecID().getIdAsString()) + "\",\n" +
            "  \"input_sha256\": \"" + json(currentProgram.getExecutableSHA256()) + "\",\n" +
            "  \"workers\": " + workers + ",\n" +
            "  \"functions_discovered\": " + discovered + ",\n" +
            "  \"decompiled_successfully\": " + succeeded + ",\n" +
            "  \"decompilation_failures\": " + failed + ",\n" +
            "  \"rom_bytes\": 32768,\n" +
            "  \"executable_bytes\": " + coverage[0] + ",\n" +
            "  \"data_bytes\": " + coverage[1] + ",\n" +
            "  \"unclassified_bytes\": " + coverage[2] + ",\n" +
            String.format("  \"analysis_seconds\": %.6f,\n", analysisSeconds) +
            String.format("  \"export_seconds\": %.6f\n", exportSeconds) +
            "}\n";
        Files.writeString(path, json, StandardCharsets.UTF_8);
    }

    private void deleteMatching(Path directory, String suffix) throws Exception {
        if (!Files.isDirectory(directory)) {
            return;
        }
        try (var paths = Files.list(directory)) {
            for (Path path : paths.filter(p -> p.getFileName().toString().endsWith(suffix)).toList()) {
                Files.delete(path);
            }
        }
    }

    private String address(Address address) {
        return String.format("%04X", address.getOffset() & 0xffff);
    }

    private String safeName(String value) {
        return value.replaceAll("[^A-Za-z0-9_.-]", "_");
    }

    private String csv(String value) {
        return "\"" + value.replace("\"", "\"\"").replace("\r", " ").replace("\n", " ") + "\"";
    }

    private String tsv(String value) {
        return value.replace("\t", " ").replace("\r", " ").replace("\n", " ");
    }

    private String json(String value) {
        return value.replace("\\", "\\\\").replace("\"", "\\\"")
            .replace("\r", "\\r").replace("\n", "\\n");
    }
}
