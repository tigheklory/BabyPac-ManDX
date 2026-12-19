-- Emulator-only test helper: start a one-player game on a chosen level.
-- BPDX_LEVEL (1-16) picks the level. The script inserts a coin and presses
-- 1 Player Start itself, then writes the level and maze records into game RAM
-- before the first maze loads, exactly as the Prompt 0030/0031 maze checks do.
-- Nothing is written to any ROM; after the setup frame you play normally.
local level = tonumber(os.getenv("BPDX_LEVEL") or "1")
assert(level and level >= 1 and level <= 16, "BPDX_LEVEL must be 1-16")
local machine = manager.machine
local ram = machine.devices[":videocpu"].spaces["program"]
local ports = machine.ioport.ports
local coin, start = ports[":X1"].fields["Coin 1"], ports[":X0"].fields["1 Player Start"]
local tick = 0

_G.bpdx_start_on_level = emu.add_machine_frame_notifier(function()
    tick = tick + 1
    if tick == 900 then coin:set_value(1) elseif tick == 905 then coin:clear_value() end
    if tick == 1000 then start:set_value(1) elseif tick == 1005 then start:clear_value() end
    if tick == 1030 then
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
end)
