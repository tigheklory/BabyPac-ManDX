-- Prompt 0031 evidence: dump VDP registers and complete VRAM while a maze is shown.
-- BPDX_LEVEL starts play on that level by setting the level and maze records in game
-- RAM before the first maze loads (emulator-only test setup, as in Prompt 0030).
-- BPDX_CLOSED=1 also forces the escape routes ($602C bits 0-1) and side tunnels ($603B)
-- closed, and BPDX_EARNED=1 marks all four energizers ($6042 bits 4-7) as earned.
-- Output in BPDX_CAPTURE_DIR: level-NN.vram, level-NN.txt and level-NN.png.
local directory, level = assert(os.getenv("BPDX_CAPTURE_DIR")), tonumber(os.getenv("BPDX_LEVEL"))
local machine = manager.machine
local ram = machine.devices[":videocpu"].spaces["program"]
local crtc = machine.devices[":crtc"]
local vram, screen = crtc.spaces["vram"], machine.screens[":screen"]
local ports = machine.ioport.ports
local coin, start = ports[":X1"].fields["Coin 1"], ports[":X0"].fields["1 Player Start"]
local closed, earned = os.getenv("BPDX_CLOSED"), os.getenv("BPDX_EARNED")
local tick, shown = 0, 0
local name = string.format("%s/level-%02d%s%s", directory, level,
    closed and "-closed" or "", earned and "-earned" or "")

local writers, note = {}, assert(io.open(name .. ".txt", "w"))
_G.bpdx_tap = vram:install_write_tap(0x0000, 0x37FF, "maze", function(offset)
    if tick < 1040 then return end
    local key = string.format("%04X %s", machine.devices[":videocpu"].state["CURPC"].value,
                              offset < 0x1800 and "color" or offset < 0x2000 and "name" or "pattern")
    if not writers[key] then
        writers[key] = true
        note:write("writer ", tick, " ", key, "\n")
    end
end)

emu.register_frame_done(function()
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
    end
    if tick >= 1030 and shown == 0 then
        if closed then
            ram:write_u8(0x602C, ram:read_u8(0x602C) & 0xFC)
            for _, address in ipairs({0x603B, 0x606D, 0x6095}) do ram:write_u8(address, 0) end
        end
        if earned then ram:write_u8(0x6042, 0xF0) end
    end
    -- The power-on RAM test also sets this bit, so wait until the game has started.
    if tick > 1100 and ram:read_u8(0x602A) & 0x40 ~= 0 then shown = shown + 1 end
    if shown == (earned and 40 or 1) then
        local bytes, regs, state = {}, {}, {}
        for address = 0, 0x3FFF do bytes[#bytes + 1] = string.char(vram:read_u8(address)) end
        for index = 0, 7 do
            regs[#regs + 1] = string.format("%02X", emu.item(crtc.items["0/m_Regs[" .. index .. "]"]):read(0))
        end
        for address = 0x6000, 0x6069 do state[#state + 1] = string.format("%02X", ram:read_u8(address)) end
        local out = assert(io.open(name .. ".vram", "wb"))
        out:write(table.concat(bytes))
        out:close()
        note:write("registers ", table.concat(regs, " "), "\nram ", table.concat(state, " "), "\n")
        note:close()
        screen:snapshot(name .. ".png")
        machine:exit()
    end
end, "frame")
