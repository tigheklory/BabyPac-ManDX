// Seed the original Baby Pac-Man set-1 Vidiot memory map, vectors, and verified labels.
// @category BabyPacManDX

import java.io.BufferedReader;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.data.Pointer16DataType;
import ghidra.program.model.listing.CommentType;
import ghidra.program.model.listing.Data;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.RefType;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.symbol.Symbol;
import ghidra.program.model.symbol.SymbolTable;

public class SeedVidiot extends GhidraScript {
    private record Seed(long address, String kind, String name, String comment) {}

    private static final long[][] VECTOR_LAYOUT = {
        { 0xfff0, 0x8010 },
        { 0xfff2, 0x8013 },
        { 0xfff4, 0x8016 },
        { 0xfff6, 0x8019 },
        { 0xfff8, 0x801c },
        { 0xfffa, 0x801f },
        { 0xfffc, 0xe17c },
        { 0xfffe, 0xe016 },
    };

    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "SeedVidiot requires <symbols.tsv> <analysis-timer-file>");
        }

        String language = currentProgram.getLanguageID().getIdAsString();
        if (!"6809:BE:16:default".equals(language)) {
            throw new IllegalStateException("wrong processor language: " + language);
        }

        seedMemoryMap();
        seedVectors();
        for (Seed seed : readSeeds(Path.of(args[0]))) {
            applySeed(seed);
        }

        Path timer = Path.of(args[1]);
        Files.createDirectories(timer.getParent());
        Files.writeString(timer, Long.toString(System.nanoTime()), StandardCharsets.UTF_8);
        println("BPDX seed complete; analysis timer started");
    }

    private void seedMemoryMap() throws Exception {
        ensureBlock("MPU_LATCH_WINDOW", 0x0000, 0x2000, true, true, false, true);
        ensureBlock("PIA_U7_WINDOW", 0x2000, 0x1000, true, true, false, true);
        ensureBlock("TMS9928A_WINDOW", 0x4000, 0x1000, true, true, false, true);
        ensureRamMirrors();

        MemoryBlock rom = currentProgram.getMemory().getBlock(toAddr(0x8000));
        if (rom == null || !rom.contains(toAddr(0xffff))) {
            throw new IllegalStateException("expected 32 KiB ROM block at $8000-$FFFF");
        }
        rom.setName("VIDIOT_ROM");
        rom.setRead(true);
        rom.setWrite(false);
        rom.setExecute(true);
    }

    private void ensureRamMirrors() throws Exception {
        Memory memory = currentProgram.getMemory();
        MemoryBlock physical = memory.getBlock(toAddr(0x6000));
        if (physical == null) {
            physical = memory.createUninitializedBlock(
                "VIDIOT_RAM_PHYSICAL", toAddr(0x6000), 0x400, false);
        }
        if (physical.getStart().getOffset() != 0x6000 || physical.getSize() != 0x400 ||
                physical.isMapped()) {
            throw new IllegalStateException(
                "existing $6000 RAM block is not the required 1 KiB physical block; " +
                "use a new BPDX_GHIDRA_PROJECT_NAME to preserve the older project");
        }
        physical.setName("VIDIOT_RAM_PHYSICAL");
        physical.setRead(true);
        physical.setWrite(true);
        physical.setExecute(false);

        for (long start = 0x6400; start <= 0x7c00; start += 0x400) {
            MemoryBlock mirror = memory.getBlock(toAddr(start));
            if (mirror == null) {
                mirror = memory.createByteMappedBlock(
                    String.format("VIDIOT_RAM_MIRROR_%04X", start), toAddr(start),
                    toAddr(0x6000), 0x400, false);
            }
            if (mirror.getStart().getOffset() != start || mirror.getSize() != 0x400 ||
                    !mirror.isMapped()) {
                throw new IllegalStateException(String.format(
                    "existing $%04X RAM mirror has the wrong mapping", start));
            }
            mirror.setRead(true);
            mirror.setWrite(true);
            mirror.setExecute(false);
        }
    }

    private void ensureBlock(String name, long start, long length, boolean read,
            boolean write, boolean execute, boolean isVolatile) throws Exception {
        Memory memory = currentProgram.getMemory();
        Address address = toAddr(start);
        MemoryBlock block = memory.getBlock(address);
        if (block == null) {
            block = memory.createUninitializedBlock(name, address, length, false);
        }
        block.setRead(read);
        block.setWrite(write);
        block.setExecute(execute);
        block.setVolatile(isVolatile);
    }

    private void seedVectors() throws Exception {
        Listing listing = currentProgram.getListing();
        for (long[] vector : VECTOR_LAYOUT) {
            Address vectorAddress = toAddr(vector[0]);
            Address targetAddress = toAddr(vector[1]);
            Data data = listing.getDefinedDataAt(vectorAddress);
            if (data == null) {
                data = createData(vectorAddress, new Pointer16DataType());
            }
            if (data.getReferencesFrom().length == 0) {
                createMemoryReference(data, targetAddress, RefType.DATA);
            }
            addEntryPoint(targetAddress);
            disassemble(targetAddress);
            if (getFunctionContaining(targetAddress) == null) {
                createFunction(targetAddress, null);
            }
        }
    }

    private List<Seed> readSeeds(Path path) throws Exception {
        List<Seed> seeds = new ArrayList<>();
        try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isBlank() || line.startsWith("#")) {
                    continue;
                }
                String[] fields = line.split("\\t", 4);
                if (fields.length != 4) {
                    throw new IllegalArgumentException("invalid seed row: " + line);
                }
                seeds.add(new Seed(Long.parseLong(fields[0], 16), fields[1], fields[2],
                    fields[3]));
            }
        }
        return seeds;
    }

    private void applySeed(Seed seed) throws Exception {
        Address address = toAddr(seed.address());
        Function function = getFunctionContaining(address);
        if ("function".equals(seed.kind())) {
            disassemble(address);
            function = getFunctionContaining(address);
            if (function == null) {
                function = createFunction(address, seed.name());
            }
            else if (function.getEntryPoint().equals(address) &&
                    function.getSymbol().getSource() != SourceType.USER_DEFINED) {
                function.setName(seed.name(), SourceType.USER_DEFINED);
            }
        }

        SymbolTable symbols = currentProgram.getSymbolTable();
        boolean found = false;
        for (Symbol symbol : symbols.getSymbols(address)) {
            if (symbol.getName().equals(seed.name())) {
                found = true;
                break;
            }
        }
        if (!found) {
            Symbol primary = symbols.getPrimarySymbol(address);
            boolean makePrimary = primary == null || primary.isDynamic() ||
                primary.getSource() != SourceType.USER_DEFINED;
            createLabel(address, seed.name(), makePrimary, SourceType.USER_DEFINED);
        }

        Listing listing = currentProgram.getListing();
        String existing = listing.getComment(CommentType.PLATE, address);
        if (existing == null || existing.isBlank()) {
            listing.setComment(address, CommentType.PLATE, seed.comment());
        }
    }
}
