-- Read-only trace for directional ghost eyes, step 1 (docs/design/DIRECTIONAL_GHOST_EYES.md).
-- Environment: W_OUT (output file); optional CENSUS_PLAYER (tools/mame/bpdx0026_ghost_colors.lua with
-- BPDX_CAPTURE_DIR and BPDX_FRAMES) to play automatically, otherwise MAME stays in attract mode.
-- Read-only: every write of a title pattern number into the SAT pattern bytes, with writer and caller.
local out = assert(os.getenv("W_OUT"))
local player = os.getenv("CENSUS_PLAYER")
if player then dofile(player) end
local m = manager.machine
local cpu = m.devices[":videocpu"]
local ram = cpu.spaces["program"]
local vram = m.devices[":crtc"].spaces["vram"]
local frame, rec, copies = 0, {}, {}
local want = {[0xD0]=1,[0xD4]=1,[0xD8]=1,[0xDC]=1,[0xE0]=1,[0xE4]=1,[0xE8]=1,[0xEC]=1,[0xF0]=1,[0xFC]=1}
_G.w_tap = vram:install_write_tap(0x1B00, 0x1B7F, "satw", function(offset, data)
  if offset & 3 ~= 2 or frame < 600 then return end
  local v = data & 0xFC
  if not want[v] then return end
  local pc = cpu.state["CURPC"].value
  local sp = cpu.state["S"].value
  local key = string.format("%02X pc=%04X ret=%04X ret2=%04X mode=%02X", v, pc, ram:read_u16(sp), ram:read_u16(sp + 2), ram:read_u8(0x602A))
  local r = rec[key] or {n = 0, first = frame}; r.n = r.n + 1; rec[key] = r
end)
-- caller of the screen clear $90A5 (copy at $90AC): return address on entry
_G.w_clr = ram:install_read_tap(0x90AC, 0x90AC, "clr", function(offset, data)
  if cpu.state["CURPC"].value ~= 0x90AC then return end
  local sp = cpu.state["S"].value
  copies[#copies + 1] = string.format("%d:%02X:%04X:%04X", frame, ram:read_u8(0x602A), ram:read_u16(sp), ram:read_u16(sp + 2))
end)
_G.w_sub = emu.add_machine_frame_notifier(function() frame = frame + 1 end)
_G.w_stop = emu.add_machine_stop_notifier(function()
  local f = assert(io.open(out, "w"))
  for k, r in pairs(rec) do f:write(string.format("write %s n=%d first=%d\n", k, r.n, r.first)) end
  f:write("copies ", table.concat(copies, " "), "\n")
  f:close()
end)
