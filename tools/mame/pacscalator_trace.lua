-- Pacscalator trace, for a game played by hand in MAME. Reads only; writes nothing to the game.
--
--   BPDX_TRACE_DIR=/some/folder mame babypac -rompath BUILD/mame-roms -window -skip_gameinfo \
--       -snapshot_directory /some/folder -autoboot_script tools/mame/pacscalator_trace.lua
--
-- Each time the Pacscalator routine ($96A4, called from $90F3 when $602C bit 4 is set) starts,
-- it records the game state, then for 4 seconds: a screenshot every 6 frames, the VDP sprite
-- table (sprites 0-13), the eyes-display shadow ($6262, 56 bytes) and every write to the
-- sprite table with the instruction that made it. Everything goes to pacscalator_trace.txt.

local directory = assert(os.getenv("BPDX_TRACE_DIR"), "set BPDX_TRACE_DIR")
local machine = manager.machine
local cpu = assert(machine.devices[":videocpu"])
local ram = cpu.spaces["program"]
local vram = assert(machine.devices[":crtc"]).spaces["vram"]
local log = assert(io.open(directory .. "/pacscalator_trace.txt", "w"))
local frame, since, runs = 0, nil, 0
log:write("Pacscalator trace running; each Pacscalator below is one run of $96A4.\n")
log:flush()
local SPAN = 240

local function u8(a) return ram:read_u8(a) end
local function hex(read, base, count)
    local t = {}
    for i = 0, count - 1 do t[#t + 1] = string.format("%02X", read(base + i)) end
    return table.concat(t)
end
local function sprites()
    local t = {}
    for i = 0, 13 do t[#t + 1] = hex(function(a) return vram:read_u8(a) end, 0x1B00 + i * 4, 4) end
    return table.concat(t, " ")
end

_G.bpdx_scal_entry = ram:install_read_tap(0x96A4, 0x96A4, "scal", function()
    if cpu.state["CURPC"].value ~= 0x96A4 then return end
    runs, since = runs + 1, 0
    log:write(string.format(
        "\nframe %d: Pacscalator #%d  602A=%02X 602B=%02X 602C=%02X 6008=%02X 600C=%02X 6012=%02X 6042=%02X"
        .. "  eyes: MODE 62D2=%02X FLAG 6260=%02X ORDER 62D4=%02X LOADED 6261=%02X\n",
        frame, runs, u8(0x602A), u8(0x602B), u8(0x602C), u8(0x6008), u8(0x600C), u8(0x6012), u8(0x6042),
        u8(0x62D2), u8(0x6260), u8(0x62D4), u8(0x6261)))
    log:write("  sat    " .. sprites() .. "\n")
    log:write("  shadow " .. hex(u8, 0x6262, 56) .. "\n")
    machine.video:snapshot()
end)

-- Sprite-table writes during the 4 seconds, with the writer (the caller, for the shared
-- accessor $BC66 and the eyes code that replaces it).
_G.bpdx_scal_sat = vram:install_write_tap(0x1B00, 0x1B37, "sat", function(offset, data)
    if not since then return end
    local pc = cpu.state["CURPC"].value
    local caller = (ram:read_u16(cpu.state["S"].value) - 3) & 0xFFFF
    log:write(string.format("  +%d write %04X=%02X pc=%04X caller?=%04X\n", since, offset, data, pc, caller))
end)

emu.register_frame_done(function()
    frame = frame + 1
    if not since then return end
    since = since + 1
    if since % 6 == 0 then
        machine.video:snapshot()
        log:write(string.format("  +%d sat    %s\n", since, sprites()))
        log:write(string.format("  +%d shadow %s  MODE=%02X FLAG=%02X\n", since, hex(u8, 0x6262, 56), u8(0x62D2), u8(0x6260)))
    end
    if since >= SPAN then since = nil; log:flush() end
end, "frame")

_G.bpdx_scal_stop = emu.add_machine_stop_notifier(function() log:close() end)
