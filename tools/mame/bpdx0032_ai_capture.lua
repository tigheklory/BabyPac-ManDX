-- Prompt 0032 capture: game RAM at every ghost decision commit, and every frame.
-- Read-only apart from the emulator-only level setup of the sweep script it loads.
-- decisions.bin: frame u32, ghost u8, node u8, previous direction u8, pc u16, RAM $6000-$604F
-- frames.bin: RAM $6000-$604F once per frame.
-- plans.bin (look-ahead builds, directional-eyes step 3): at every write of a plan key
-- ($6238-$623B, after the power-on RAM test): frame u32, decision count u32, ghost u8, key u8,
-- planned node u8, planned direction u8, RAM $6000-$604F. Other builds never write there.
local directory = assert(os.getenv("BPDX_CAPTURE_DIR"))
local machine = manager.machine
local cpu = machine.devices[":videocpu"]
local ram = cpu.spaces["program"]
local decisions = assert(io.open(directory .. "/decisions.bin", "wb"))
local plans = assert(io.open(directory .. "/plans.bin", "wb"))
local written = 0
local frames = assert(io.open(directory .. "/frames.bin", "wb"))
local tick, previous = 0, {0, 0, 0, 0}
local function snapshot()
    local t = {}
    for a = 0x6000, 0x604F do t[#t + 1] = string.char(ram:read_u8(a)) end
    return table.concat(t)
end
_G.bpdx_ai = ram:install_write_tap(0x6015, 0x6024, "ai", function(offset, data)
    local g, field = (offset - 0x6015) // 4, (offset - 0x6015) % 4
    if field == 0 then
        previous[g + 1] = ram:read_u8(offset)      -- the value before this write
    elseif field == 1 then
        decisions:write(string.pack("<I4BBBH", tick, g, data & 0xFF, previous[g + 1], cpu.state["CURPC"].value) .. snapshot())
        written = written + 1
    end
end)
_G.bpdx_plan = ram:install_write_tap(0x6238, 0x623B, "plan", function(offset, data)
    if tick < 650 then return end
    local g = offset - 0x6238
    plans:write(string.pack("<I4I4BBBB", tick, written, g, data & 0xFF, ram:read_u8(0x6234 + g), ram:read_u8(0x6230 + g)) .. snapshot())
end)
emu.register_frame_done(function()
    tick = tick + 1
    frames:write(snapshot())
end, "frame")
if os.getenv("BPDX_FAST") then dofile(os.getenv("BPDX_FAST")) end
dofile(os.getenv("BPDX_SWEEP"))
