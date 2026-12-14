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
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.SourceType;
import ghidra.program.model.symbol.Symbol;
import ghidra.program.model.symbol.SymbolTable;

public class SeedVidiot extends GhidraScript {
    private record Seed(long address, String kind, String name, String comment,
            Long target, String priorName, String priorComment) {}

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
                String[] fields = line.split("\\t", -1);
                if (fields.length < 4 || fields.length > 7) {
                    throw new IllegalArgumentException("invalid seed row: " + line);
                }
                Long target = fields.length >= 5 && !fields[4].isBlank()
                    ? Long.parseLong(fields[4], 16) : null;
                String priorName = fields.length >= 6 && !fields[5].isBlank()
                    ? fields[5] : null;
                String priorComment = fields.length == 7 && !fields[6].isBlank()
                    ? fields[6] : null;
                seeds.add(new Seed(Long.parseLong(fields[0], 16), fields[1], fields[2],
                    fields[3], target, priorName, priorComment));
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
        else if ("pointer16".equals(seed.kind())) {
            applyPointerSeed(seed, address);
        }
        else if (!"label".equals(seed.kind())) {
            throw new IllegalArgumentException("unknown seed kind: " + seed.kind());
        }

        SymbolTable symbols = currentProgram.getSymbolTable();
        boolean migrated = false;
        if (seed.priorName() != null) {
            for (Symbol symbol : symbols.getSymbols(address)) {
                if (symbol.getName().equals(seed.priorName()) &&
                        symbol.getSource() == SourceType.USER_DEFINED) {
                    symbol.setName(seed.name(), SourceType.USER_DEFINED);
                    migrated = true;
                }
            }
        }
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
        boolean priorCommentMatches = seed.priorComment() != null &&
            seed.priorComment().equals(existing);
        if (migrated || priorCommentMatches || existing == null || existing.isBlank()) {
            listing.setComment(address, CommentType.PLATE, seed.comment());
        }
    }

    private void applyPointerSeed(Seed seed, Address address) throws Exception {
        if (seed.target() == null) {
            throw new IllegalArgumentException("pointer16 seed requires a target");
        }
        int encoded = getShort(address) & 0xffff;
        if (encoded != seed.target()) {
            throw new IllegalStateException(String.format(
                "pointer mismatch at $%04X: expected $%04X, found $%04X",
                seed.address(), seed.target(), encoded));
        }

        Listing listing = currentProgram.getListing();
        if (listing.getInstructionContaining(address) != null ||
                listing.getInstructionContaining(address.add(1)) != null) {
            throw new IllegalStateException(String.format(
                "verified pointer at $%04X overlaps an instruction", seed.address()));
        }

        Data data = listing.getDefinedDataAt(address);
        Pointer16DataType pointerType = new Pointer16DataType();
        if (data == null || !data.getDataType().isEquivalent(pointerType)) {
            if (data != null) {
                removeDataAt(address);
            }
            data = createData(address, pointerType);
        }

        Address target = toAddr(seed.target());
        boolean found = false;
        for (Reference reference : data.getReferencesFrom()) {
            if (reference.getToAddress().equals(target)) {
                found = true;
                break;
            }
        }
        if (!found) {
            createMemoryReference(data, target, RefType.DATA);
        }
    }
}
