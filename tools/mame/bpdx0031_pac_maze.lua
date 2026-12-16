-- Prompt 0031 reference capture: tile codes and colors of a Pac-Man or Ms. Pac-Man maze.
-- For a later BPDX_LEVEL (counted from 0) the level number is set and the game's own
-- level-complete sequence ($4E04 = $0C) is started once. Emulator only.
-- Output: BPDX_OUT.tiles ($4000-$47FF), BPDX_OUT.sprites and BPDX_OUT.png.
local output, level = assert(os.getenv("BPDX_OUT")), tonumber(os.getenv("BPDX_LEVEL"))
local machine = manager.machine
local ram = machine.devices[":maincpu"].spaces["program"]
local tick = 0
local coordinates = {}
for index = 0, 15 do coordinates[index] = 0 end
_G.bpdx_tap = ram:install_write_tap(0x5060, 0x506F, "sprites", function(offset, data)
    coordinates[offset - 0x5060] = data
end)
local function field(name)
    for _, port in pairs(machine.ioport.ports) do
        if port.fields[name] then return port.fields[name] end
    end
    error(name)
end
local coin, start = field("Coin 1"), field("1 Player Start")
local function energizers_lit()
    for address = 0x4040, 0x43BF do
        if ram:read_u8(address) == 0x14 and ram:read_u8(address + 0x400) & 0x1F == 0 then return false end
    end
    return true
end
emu.register_frame_done(function()
    tick = tick + 1
    if tick == 600 then coin:set_value(1) elseif tick == 610 then coin:clear_value() end
    if tick == 660 then start:set_value(1) elseif tick == 670 then start:clear_value() end
    local playing = ram:read_u8(0x4E00) == 3
    if tick > 700 and playing and ram:read_u8(0x4E04) == 3 and energizers_lit() then
        if ram:read_u8(0x4E13) ~= level then
            ram:write_u8(0x4E13, level - 1)
            ram:write_u8(0x4E04, 0x0C)
            return
        end
        local tiles, sprites = {}, {}
        for address = 0x4000, 0x47FF do tiles[#tiles + 1] = string.char(ram:read_u8(address)) end
        for address = 0x4FF0, 0x4FFF do sprites[#sprites + 1] = string.char(ram:read_u8(address)) end
        for index = 0, 15 do sprites[#sprites + 1] = string.char(coordinates[index]) end
        local file = assert(io.open(output .. ".tiles", "wb")) file:write(table.concat(tiles)) file:close()
        file = assert(io.open(output .. ".sprites", "wb")) file:write(table.concat(sprites)) file:close()
        machine.screens[":screen"]:snapshot(output .. ".png")
        machine:exit()
    end
end, "frame")
