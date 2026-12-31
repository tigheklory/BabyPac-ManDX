// Pre-script for a TI-99/4A cartridge bank (research; docs/design/TI99_PACMAN_GHOST_EYES.md).
// Adds the console memory map as uninitialized blocks, I/O labels, the inline data words after
// calls and the function entries from tools/analysis/ti99_seeds.py. Deterministic.
// @category BabyPacManDX
import java.nio.file.Files;
import java.nio.file.Path;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.mem.Memory;
import ghidra.program.model.symbol.SourceType;

public class SeedTI99 extends GhidraScript {
    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 1) throw new IllegalArgumentException("SeedTI99 <seeds.tsv>");
        if (!currentProgram.getLanguageID().getIdAsString().equals("TMS9900:BE:16:default"))
            throw new IllegalStateException("wrong language");
        Memory mem = currentProgram.getMemory();
        block(mem, "console_rom", 0x0000, 0x2000);
        block(mem, "low_ram", 0x2000, 0x2000);
        block(mem, "pad_and_io", 0x8000, 0x2000);
        block(mem, "high_ram", 0xA000, 0x6000);
        String[][] io = { {"8400","SOUND"}, {"8800","VDP_READ"}, {"8802","VDP_STATUS"}, {"8C00","VDP_WRITE"},
            {"8C02","VDP_ADDRESS"}, {"9000","SPEECH_READ"}, {"9400","SPEECH_WRITE"}, {"9800","GROM_READ"},
            {"9C00","GROM_WRITE"}, {"9C02","GROM_ADDRESS"}, {"8300","SCRATCHPAD"} };
        for (String[] l : io) createLabel(toAddr(Long.parseLong(l[0], 16)), l[1], true, SourceType.IMPORTED);
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            if (line.startsWith("#") || line.isBlank()) continue;
            String[] f = line.split("\t");
            Address at = toAddr(Long.parseLong(f[1], 16));
            switch (f[0]) {
                case "entry" -> {
                    createLabel(at, f[2], true, SourceType.IMPORTED);
                    disassemble(at);
                    if (getFunctionAt(at) == null) createFunction(at, f[2]);
                }
                case "inline" -> {
                    int n = Integer.parseInt(f[2]);
                    for (int i = 0; i < n; i += 2) createWord(at.add(4 + i));
                    setEOLComment(at, "inline data: " + n + " bytes (ti99_seeds.py)");
                }
                case "farcall" -> {
                    createWord(at.add(4));
                    setEOLComment(at, "far call to >" + f[2] + " in the other bank");
                }
                default -> { }
            }
        }
    }

    private void block(Memory mem, String name, long start, long size) throws Exception {
        Address a = toAddr(start);
        if (mem.getBlock(a) == null) mem.createUninitializedBlock(name, a, size, false);
    }
}
