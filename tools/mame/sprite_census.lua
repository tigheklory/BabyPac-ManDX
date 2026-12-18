-- Read-only sprite census for tools/graphics/sprite_map.py. Writes no memory.
-- For every frame after the power-on self-test it records which 16x16 sprite patterns are
-- displayed (in the sprite list before the $D0 terminator, color not transparent), the game
-- mode byte $602A at the time, whether any title/initials pattern ($D0-$E8, $FC) is on screen
-- together with a ghost pattern ($54/$58/$5C/$F4/$F8), and every write to the VRAM sprite
-- pattern table $3800-$3FFF (writer PC, and the frame and mode of each full-table copy).
-- Environment: CENSUS_OUT (output text file). Optional CENSUS_PLAYER: path of
-- tools/mame/bpdx0026_ghost_colors.lua to play games automatically (it needs BPDX_CAPTURE_DIR
-- and BPDX_FRAMES); without it MAME sits in attract mode. Mode $602A = $00 is attract mode
-- or pinball play; tell them apart by context.
local out = assert(os.getenv("CENSUS_OUT"))
local player = os.getenv("CENSUS_PLAYER")  -- path of the 0026 autonomous player, or nil for attract only
if player then dofile(player) end
local m = manager.machine
local ram = m.devices[":videocpu"].spaces["program"]
local cpu = m.devices[":videocpu"]
local vram = m.devices[":crtc"].spaces["vram"]
local seen, writes, frame = {}, {}, 0
local START = 600  -- the power-on self-test shows every slot before this
local copies = {}
_G.census_tap = vram:install_write_tap(0x3800, 0x3FFF, "pt", function(offset, data)
  local key = string.format("%04X", cpu.state["CURPC"].value)
  if offset == 0x3800 then copies[#copies + 1] = string.format("%d:%02X", frame, ram:read_u8(0x602A)) end
  local w = writes[key] or {count = 0, first = frame, last = frame}
  w.count = w.count + 1; w.last = frame; writes[key] = w
end)
local function mode()
  local v = ram:read_u8(0x602A)
  if v & 0x40 ~= 0 then return "maze" elseif v & 0xE3 == 0 then return "pinball" end
  return string.format("other-%02X", v)
end
_G.census_sub = emu.add_machine_frame_notifier(function()
  frame = frame + 1
  if frame < START then return end
  local md = mode()
  local names = {}
  for i = 0, 31 do
    local base = 0x1B00 + 4 * i
    local y = vram:read_u8(base)
    if y == 0xD0 then break end
    local name, color = vram:read_u8(base + 2) & 0xFC, vram:read_u8(base + 3) & 0x0F
    if color ~= 0 and (y < 0xC0 or y > 0xE0) then
      local key = string.format("%02X", name)
      local s = seen[key] or {frames = 0, first = frame, modes = {}, sprites = {}, colors = {}}
      s.frames = s.frames + 1; s.modes[md] = (s.modes[md] or 0) + 1
      s.sprites[i] = true; s.colors[string.format("%X", color)] = true
      seen[key] = s
      names[name] = true
    end
  end
  local ghost = names[0x54] or names[0x58] or names[0x5C] or names[0xF4] or names[0xF8]
  if ghost then
    for _, n in ipairs({0xD0, 0xD4, 0xD8, 0xDC, 0xE0, 0xE4, 0xE8, 0xFC}) do
      if names[n] then _G.cooccur = _G.cooccur or {}; local k = string.format("%02X", n); _G.cooccur[k] = (_G.cooccur[k] or 0) + 1 end
    end
  end
end)
_G.census_stop = emu.add_machine_stop_notifier(function()
  local f = assert(io.open(out, "w"))
  f:write("frames ", frame, "\n")
  for key, s in pairs(seen) do
    local modes, sprites, colors = {}, {}, {}
    for k, v in pairs(s.modes) do modes[#modes + 1] = k .. "=" .. v end
    for k in pairs(s.sprites) do sprites[#sprites + 1] = k end
    for k in pairs(s.colors) do colors[#colors + 1] = k end
    table.sort(modes); table.sort(sprites); table.sort(colors)
    f:write(string.format("seen %s frames=%d first=%d modes=%s sprites=%s colors=%s\n", key, s.frames, s.first,
      table.concat(modes, ","), table.concat(sprites, ","), table.concat(colors, ",")))
  end
  for key, w in pairs(writes) do
    f:write(string.format("ptwrite pc=%s count=%d first=%d last=%d\n", key, w.count, w.first, w.last))
  end
  for k, v in pairs(_G.cooccur or {}) do f:write("with_ghosts ", k, " ", v, "\n") end
  f:write("copies ", table.concat(copies, " "), "\n")
  f:close()
end)
