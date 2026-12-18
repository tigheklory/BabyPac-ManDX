-- Read-only trace for directional ghost eyes, step 1 (docs/design/DIRECTIONAL_GHOST_EYES.md).
-- Environment: W_OUT (output file); optional CENSUS_PLAYER (tools/mame/bpdx0026_ghost_colors.lua with
-- BPDX_CAPTURE_DIR and BPDX_FRAMES) to play automatically, otherwise MAME stays in attract mode.
local out = assert(os.getenv("W_OUT"))
local player = os.getenv("CENSUS_PLAYER")
if player then dofile(player) end
local m = manager.machine
local cpu = m.devices[":videocpu"]
local ram = cpu.spaces["program"]
local vram = m.devices[":crtc"].spaces["vram"]
local frame, periods, cur = 0, {}, nil
_G.p_clr = ram:install_read_tap(0x90AC, 0x90AC, "clr", function()
  if cpu.state["CURPC"].value ~= 0x90AC or frame < 600 then return end
  local b = {}
  for a = 0x6000, 0x63FF do b[#b + 1] = string.format("%02X", ram:read_u8(a)) end
  cur = {frame = frame, ram = table.concat(b), title = 0, ghost = 0, tf = -1, tl = -1, gf = -1, gl = -1}
  periods[#periods + 1] = cur
end)
_G.p_sub = emu.add_machine_frame_notifier(function()
  frame = frame + 1
  if not cur then return end
  for i = 0, 31 do
    local y = vram:read_u8(0x1B00 + 4 * i)
    if y == 0xD0 then break end
    local n, c = vram:read_u8(0x1B02 + 4 * i) & 0xFC, vram:read_u8(0x1B03 + 4 * i) & 0x0F
    if c ~= 0 and (y < 0xC0 or y > 0xE0) then
      if n >= 0xD0 and n <= 0xE8 then cur.title = cur.title + 1; if cur.tf < 0 then cur.tf = frame end; cur.tl = frame end
      if n == 0x54 or n == 0x58 or n == 0x5C or n == 0xF4 or n == 0xF8 then cur.ghost = cur.ghost + 1; if cur.gf < 0 then cur.gf = frame end; cur.gl = frame end
    end
  end
end)
_G.p_stop = emu.add_machine_stop_notifier(function()
  local f = assert(io.open(out, "w"))
  for _, p in ipairs(periods) do f:write(p.frame, " ", p.title, " ", p.ghost, " ", p.tf, " ", p.tl, " ", p.gf, " ", p.gl, " ", p.ram, "\n") end
  f:close()
end)
