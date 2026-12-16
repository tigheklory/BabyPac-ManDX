-- Prompt 0030 coverage run: the 0026 automatic player, started on a chosen level.
-- BPDX_LEVEL sets the level and its maze pointer ($8028, $802A or $802C) in game RAM
-- before the first maze loads. This is emulator-only test setup. BPDX_TWO starts a
-- two-player game.
local level, two = tonumber(os.getenv("BPDX_LEVEL") or "0"), os.getenv("BPDX_TWO")
local attract = os.getenv("BPDX_ATTRACT")
local machine = manager.machine
local ram = machine.devices[":videocpu"].spaces["program"]
local tick = 0
if attract then
    local vram = machine.devices[":crtc"].spaces["vram"]
    local out = assert(io.open(os.getenv("BPDX_CAPTURE_DIR") .. "/states.bin", "wb"))
    emu.register_frame_done(function()
        tick = tick + 1
        local bytes = {}
        for offset = 0, 0x3FF do bytes[#bytes + 1] = string.char(ram:read_u8(0x6000 + offset)) end
        for offset = 0, 0x27 do bytes[#bytes + 1] = string.char(vram:read_u8(0x1B00 + offset)) end
        out:write(table.concat(bytes))
        if tick == tonumber(os.getenv("BPDX_FRAMES")) then out:close() machine:exit() end
    end, "frame")
    return
end
dofile(os.getenv("BPDX_PLAYER"))
local function field(name)
    for _, port in pairs(machine.ioport.ports) do
        if port.fields[name] then return port.fields[name] end
    end
end
_G.bpdx_sweep = emu.add_machine_frame_notifier(function()
    tick = tick + 1
    if level > 0 and tick == 1030 then
        local pointer = 0x8028 + 2 * ((level - 1) % 3)
        for _, base in ipairs({0x6068, 0x6090}) do
            ram:write_u16(base, pointer)
            ram:write_u8(base + 2, ram:read_u8(pointer + 0x24))
            ram:write_u8(base + 4, level)
        end
        ram:write_u16(0x603C, pointer)
        ram:write_u8(0x603E, ram:read_u8(pointer + 0x24))
        ram:write_u8(0x6039, level)
    end
    if two and tick == 985 then field("2 Players Start"):set_value(1) end
    if two and tick == 991 then field("2 Players Start"):clear_value() end
end)
