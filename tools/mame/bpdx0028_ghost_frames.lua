-- Prompt 0028 ghost-frame observer for Baby Pac-Man. Memory is only read; the
-- recorded 0026 cabinet inputs are replayed when BPDX_INPUTS is set.
-- Environment: BPDX_CAPTURE_DIR, BPDX_FRAMES, BPDX_SHOT_EVERY, optional BPDX_INPUTS.
-- frames.csv: frame, slot, y, x, pattern, color, $6008, $6012 (one row per change)
-- shots.csv:  frame plus the 40 SAT bytes shown in NNNNN.png

local directory = assert(os.getenv("BPDX_CAPTURE_DIR"))
local last = tonumber(assert(os.getenv("BPDX_FRAMES")))
local every = tonumber(assert(os.getenv("BPDX_SHOT_EVERY")))
local machine = manager.machine
local cpu = assert(machine.devices[":videocpu"])
local ram = cpu.spaces["program"]
local vram = assert(machine.devices[":crtc"]).spaces["vram"]
local screen = assert(machine.screens[":screen"])
local rom_table = 0xF4C2
local frame, previous = 0, {}

local function open(name) return assert(io.open(directory .. "/" .. name, "w")) end
local frames, shots, notes = open("frames.csv"), open("shots.csv"), open("notes.txt")

local names = {coin = {":X1", "Coin 1"}, start = {":X0", "1 Player Start"},
    R = {":JOY", "P1 Right"}, L = {":JOY", "P1 Left"}, D = {":JOY", "P1 Down"}, U = {":JOY", "P1 Up"},
    d1 = {":X3", "#1 Drop Target (L.)"}, d2 = {":X3", "#2 Drop Target"},
    d3 = {":X3", "#3 Drop Target"}, d4 = {":X3", "#4 Drop Target"},
    d5 = {":X3", "#5 Drop Target (R.)"}, ltop = {":X2", "L. Top Loop Lane"},
    rtop = {":X2", "R. Top Loop Lane"}, lin = {":X2", "L. Inside Outlane"},
    rin = {":X2", "R. Inside Outlane"}, rebound = {":X0", "Rebounds"},
    outhole = {":X3", "Outhole"}, flip = {":X0", "Right Flipper EOS"}}
local script = {}
if os.getenv("BPDX_INPUTS") then
    for line in io.lines(os.getenv("BPDX_INPUTS")) do
        local at, name, down = line:match("(%d+) (%w+) (%d)")
        at = tonumber(at)
        script[at] = script[at] or {}
        table.insert(script[at], {assert(names[name], name), down == "1"})
    end
end

local writers = {}
_G.bpdx_tap = vram:install_write_tap(0x3800, 0x3FFF, "patterns", function()
    local pc = cpu.state["CURPC"].value
    if not writers[pc] then
        writers[pc] = true
        notes:write(string.format("%d pattern table writer %04X\n", frame, pc))
    end
end)

local compared, different = 0, 0
-- Same hook as the 0026 recorder; another hook shifts the inputs and changes the game.
emu.register_frame_done(function()
    frame = frame + 1
    for _, item in ipairs(script[frame] or {}) do
        local field = machine.ioport.ports[item[1][1]].fields[item[1][2]]
        if item[2] then field:set_value(1) else field:clear_value() end
    end
    if frame > 600 then
        for slot = 0, 3 do
            local base = 0x1B00 + slot * 4
            local row = string.format("%02X,%02X,%02X,%02X", vram:read_u8(base + 2),
                vram:read_u8(base + 3), ram:read_u8(0x6008), ram:read_u8(0x6012))
            if row ~= previous[slot] then
                previous[slot] = row
                frames:write(string.format("%d,%d,%02X,%02X,%s\n", frame, slot,
                    vram:read_u8(base), vram:read_u8(base + 1), row))
            end
        end
        if frame % 500 == 0 then
            compared = compared + 1
            for offset = 0, 0x7FF do
                if vram:read_u8(0x3800 + offset) ~= ram:read_u8(rom_table + offset) then
                    different = different + 1
                    break
                end
            end
        end
        if frame % every == 0 then
            local sat = {}
            for offset = 0, 39 do sat[#sat + 1] = string.format("%02X", vram:read_u8(0x1B00 + offset)) end
            shots:write(frame .. "," .. table.concat(sat) .. "\n")
            screen:snapshot(string.format("%05d.png", frame))
        end
    end
    if frame == last then
        notes:write(string.format("pattern table compared %d times, different %d\n", compared, different))
        for _, file in ipairs({frames, shots, notes}) do file:close() end
        machine:exit()
    end
end, "frame")
