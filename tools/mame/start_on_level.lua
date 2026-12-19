-- Emulator-only test helper: play a one-player game from a chosen level.
-- BPDX_LEVEL (1-16) picks the level. Insert a coin and press 1 Player Start
-- yourself. When the game sets $602B bit 7 (game in progress, set at $87F6),
-- the script waits 16 frames and then writes the level and maze records into
-- game RAM, the same values the Prompt 0030/0031 maze checks write. Runtime
-- observation (MAME): the game sets up level 1 on the frame bit 7 is set and
-- draws the maze about 180 frames later, so the maze is drawn from the new
-- records. This repeats for every new game. Nothing is written to any ROM.
local level = tonumber(os.getenv("BPDX_LEVEL") or "1")
assert(level and level >= 1 and level <= 16, "BPDX_LEVEL must be 1-16")
local machine = manager.machine
local ram = machine.devices[":videocpu"].spaces["program"]
local was_playing, countdown = false, nil

local function set_level()
    local pointer = 0x8028 + 2 * ((level - 1) % 3)
    for _, base in ipairs({0x6068, 0x6090}) do
        ram:write_u16(base, pointer)
        ram:write_u8(base + 2, ram:read_u8(pointer + 0x24))
        ram:write_u8(base + 4, level)
    end
    ram:write_u16(0x603C, pointer)
    ram:write_u8(0x603E, ram:read_u8(pointer + 0x24))
    ram:write_u8(0x6039, level)
    print(string.format("start_on_level: level %d set (maze record $%04X)", level, pointer))
end

_G.bpdx_start_on_level = emu.add_machine_frame_notifier(function()
    local playing = ram:read_u8(0x602B) & 0x80 ~= 0
    if playing and not was_playing then countdown = 16 end
    was_playing = playing
    if countdown then
        countdown = countdown - 1
        if countdown == 0 then
            countdown = nil
            if playing then set_level() end
        end
    end
end)
print(string.format("start_on_level: level %d will be set when you start a game", level))
