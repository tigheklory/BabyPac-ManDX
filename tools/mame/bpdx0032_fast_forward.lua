-- Prompt 0032 emulator-only test setup: while the maze is played, move the scatter/chase
-- frame counter ($600D) to 60 frames before the current phase's limit, so every phase
-- change happens within seconds. Limits are those of specs/ai/0032_namco_ai.asm.
local ram = manager.machine.devices[":videocpu"].spaces["program"]
local limits = {[1] = {7, 27, 34, 54, 59, 79, 84}, [2] = {7, 27, 34, 54, 59}, [5] = {5, 25, 30, 50, 55}}
_G.bpdx_forward = emu.add_machine_frame_notifier(function()
    if ram:read_u8(0x602A) & 0x40 == 0 or ram:read_u8(0x6008) & 0x0F ~= 0 then return end
    local level = ram:read_u8(0x6039)
    local table_ = level <= 1 and limits[1] or level <= 4 and limits[2] or limits[5]
    local phase = ram:read_u8(0x6027)
    local seconds = table_[phase + 1]
    if not seconds then return end
    local count = ram:read_u8(0x600D) * 256 + ram:read_u8(0x600E)
    if count > 60 and count < seconds * 60 - 60 then
        ram:write_u8(0x600D, (seconds * 60 - 60) >> 8)
        ram:write_u8(0x600E, (seconds * 60 - 60) & 0xFF)
    end
end)
