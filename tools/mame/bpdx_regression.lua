-- Reusable ROM-comparison capture. Observation is read-only: only named cabinet
-- inputs are driven. Records are complete, not filtered or reduced to a hash.
-- Environment: BPDX_CAPTURE_DIR, BPDX_SCENARIO=maze|extended, and
-- BPDX_WATCH_FIRST/BPDX_WATCH_LAST (hex) for opcode/operand/table read coverage.

local directory = assert(os.getenv("BPDX_CAPTURE_DIR"))
local scenario = assert(os.getenv("BPDX_SCENARIO"))
local video = assert(manager.machine.devices[":videocpu"]).spaces["program"]
local sound = assert(manager.machine.devices[":cheap_squeak:cpu"]).spaces["program"]
local vram = assert(manager.machine.devices[":crtc"]).spaces["vram"]
local screen = assert(manager.machine.screens[":screen"])
local frame = 0

local function open(name) return assert(io.open(directory .. "/" .. name, "wb")) end
local ram_file, vram_file = open("ram.bin"), open("vram.bin")
local pixel_file, pia_file, dac_file = open("pixels.bin"), open("pia.bin"), open("dac.bin")
local files = {ram_file, vram_file, pixel_file, pia_file, dac_file}

-- Tap handles must stay referenced or Lua garbage-collects them (Prompt 0021).
_G.bpdx_taps = {
    -- Every U7 PIA write: frame (u32), register (u8), value (u8).
    video:install_write_tap(0x2000, 0x2003, "u7", function(offset, data)
        pia_file:write(string.pack(">I4BB", frame, offset & 3, data & 0xFF))
    end),
    -- Every MC6803 port 1 (DAC) write: frame (u32), value (u8).
    sound:install_write_tap(0x0002, 0x0002, "dac", function(_, data)
        dac_file:write(string.pack(">I4B", frame, data & 0xFF))
    end),
}

-- Reads of the moved window; the boot checksum loop's reads are excluded.
local watched, cpu = {}, manager.machine.devices[":videocpu"]
_G.bpdx_taps[#_G.bpdx_taps + 1] = video:install_read_tap(
    tonumber(assert(os.getenv("BPDX_WATCH_FIRST")), 16),
    tonumber(assert(os.getenv("BPDX_WATCH_LAST")), 16), "watch", function(offset)
        local pc = cpu.state["CURPC"].value
        if pc ~= 0xE040 then watched[offset] = (watched[offset] or 0) + 1 end
    end)

local actions = {}
local function pulse(at, duration, port, name)
    local field = assert(assert(manager.machine.ioport.ports[port]).fields[name])
    actions[at] = actions[at] or {}
    actions[at + duration] = actions[at + duration] or {}
    table.insert(actions[at], function() field:set_value(1) end)
    table.insert(actions[at + duration], function() field:clear_value() end)
end

local last_frame
pulse(4800, 4, ":X1", "Coin 1")
pulse(4860, 4, ":X0", "1 Player Start")
if scenario == "maze" then          -- Prompt 0019 inputs
    last_frame = 6200
    pulse(4920, 100, ":JOY", "P1 Right")
    pulse(5020, 100, ":JOY", "P1 Up")
    pulse(5120, 100, ":JOY", "P1 Left")
    pulse(5220, 100, ":JOY", "P1 Down")
elseif scenario == "extended" then  -- Prompt 0021 suite B inputs
    last_frame = 6400
    pulse(4920, 120, ":JOY", "P1 Left")
    pulse(5040, 60, ":JOY", "P1 Up")
    pulse(5100, 120, ":JOY", "P1 Right")
    pulse(5280, 6, ":X0", "Rebounds")
    pulse(5360, 6, ":X2", "L. Inside Outlane")
    pulse(5440, 6, ":X2", "R. Inside Outlane")
    pulse(5600, 6, ":cheap_squeak:SW1", "Sound Test")
else
    error("unknown BPDX_SCENARIO: " .. scenario)
end

local function dump(space, first, last)
    local bytes = {}
    for address = first, last do bytes[#bytes + 1] = string.char(space:read_u8(address)) end
    return table.concat(bytes)
end

emu.register_frame_done(function()
    frame = frame + 1
    for _, action in ipairs(actions[frame] or {}) do action() end
    ram_file:write(dump(video, 0x6000, 0x63FF))
    if frame % 30 == 0 then
        vram_file:write(dump(vram, 0x0000, 0x3FFF))
        pixel_file:write((screen:pixels()))
    end
    if frame == last_frame then manager.machine:exit() end
end, "frame")

-- The subscription is also garbage-collected, and silently cancelled, if dropped.
_G.bpdx_stop = emu.add_machine_stop_notifier(function()
    local coverage, addresses = open("coverage.txt"), {}
    for address in pairs(watched) do addresses[#addresses + 1] = address end
    table.sort(addresses)
    for _, address in ipairs(addresses) do
        coverage:write(string.format("%04X %d\n", address, watched[address]))
    end
    coverage:close()
    for _, file in ipairs(files) do file:close() end
end)
