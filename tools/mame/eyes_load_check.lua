-- Read-only check for directional ghost eyes step 1 (docs/design/DIRECTIONAL_GHOST_EYES.md).
-- Environment: EYES_OUT (report file), EYES_SLOTS (hex pattern names, comma separated),
-- EYES_ART (hex: 32 bytes per slot, same order), optional EYES_SHOTS (frames for screenshots,
-- comma separated, saved as EYES_OUT.<frame>.png), optional CENSUS_PLAYER (the 0026 automatic
-- player, with BPDX_CAPTURE_DIR and BPDX_FRAMES), optional EYES_FRAMES (stop after this frame).
local out = assert(os.getenv("EYES_OUT"))
local player = os.getenv("CENSUS_PLAYER")
if player then dofile(player) end
local m = manager.machine
local cpu = m.devices[":videocpu"]
local ram = cpu.spaces["program"]
local vram = m.devices[":crtc"].spaces["vram"]
local slots, art, isslot = {}, {}, {}
for name in os.getenv("EYES_SLOTS"):gmatch("[^,]+") do slots[#slots + 1] = tonumber(name, 16); isslot[tonumber(name, 16)] = #slots end
local hex = os.getenv("EYES_ART")
for i = 1, #slots do
  art[i] = {}
  for k = 0, 31 do art[i][k] = tonumber(hex:sub((i - 1) * 64 + k * 2 + 1, (i - 1) * 64 + k * 2 + 2), 16) end
end
local shots = {}
for f in (os.getenv("EYES_SHOTS") or ""):gmatch("%d+") do shots[tonumber(f)] = true end
local stop = tonumber(os.getenv("EYES_FRAMES") or "0")
local rom = {}
for a = 0, 2047 do rom[a] = ram:read_u8(0xF4C2 + a) end

local r = {frames = 0, game_frames = 0, game_loaded = 0, game_not_loaded = 0, attract_frames = 0,
           attract_slots_original = 0, title_shown_with_eyes = 0, slot_displayed_in_game = 0,
           table_checks = 0, table_mismatch = 0, not_loaded_ranges = {}, game_patterns = {}, first = {}}
local frame, run_start = 0, nil
local function note(key) if not r.first[key] then r.first[key] = frame end end

local function state(i)
  local base, orig, eyes = 0x3800 + slots[i] * 8, true, true
  for k = 0, 31 do
    local v = vram:read_u8(base + k)
    if v ~= rom[slots[i] * 8 + k] then orig = false end
    if v ~= art[i][k] then eyes = false end
  end
  return orig and "original" or eyes and "eyes" or "other"
end

_G.e_sub = emu.add_machine_frame_notifier(function()
  frame = frame + 1
  if shots[frame] then m.screens[":screen"]:snapshot(string.format("%s.%d.png", out, frame)) end
  if stop > 0 and frame >= stop then m:exit() end
  if frame < 700 then return end
  r.frames = r.frames + 1
  local game = ram:read_u8(0x602B) & 0x80 ~= 0
  local states, all_eyes, all_orig = {}, true, true
  for i = 1, #slots do
    states[i] = state(i)
    if states[i] ~= "eyes" then all_eyes = false end
    if states[i] ~= "original" then all_orig = false end
  end
  for i = 0, 31 do
    local y = vram:read_u8(0x1B00 + 4 * i)
    if y == 0xD0 then break end
    local p, c = vram:read_u8(0x1B02 + 4 * i) & 0xFC, vram:read_u8(0x1B03 + 4 * i) & 0x0F
    if c ~= 0 and (y < 0xC0 or y > 0xE0) then
      if isslot[p] and states[isslot[p]] ~= "original" then r.title_shown_with_eyes = r.title_shown_with_eyes + 1; note("title_shown_with_eyes") end
      if game and isslot[p] then r.slot_displayed_in_game = r.slot_displayed_in_game + 1; note("slot_displayed_in_game") end
      if game and i < 4 then r.game_patterns[string.format("%02X", p)] = true end
    end
  end
  if game then
    r.game_frames = r.game_frames + 1
    if all_eyes then
      r.game_loaded = r.game_loaded + 1
      if run_start then r.not_loaded_ranges[#r.not_loaded_ranges + 1] = run_start .. "-" .. (frame - 1); run_start = nil end
    else
      r.game_not_loaded = r.game_not_loaded + 1
      run_start = run_start or frame
    end
  else
    if run_start then r.not_loaded_ranges[#r.not_loaded_ranges + 1] = run_start .. "-" .. (frame - 1) .. "(game ended)"; run_start = nil end
    r.attract_frames = r.attract_frames + 1
    if all_orig then r.attract_slots_original = r.attract_slots_original + 1 end
  end
  if frame % 30 == 0 then
    r.table_checks = r.table_checks + 1
    for a = 0, 2047 do  -- every pattern byte outside the borrowed slots equals the ROM table
      if not isslot[(a // 32) * 4] and vram:read_u8(0x3800 + a) ~= rom[a] then
        r.table_mismatch = r.table_mismatch + 1; note("table_mismatch"); break
      end
    end
  end
end)

_G.e_stop = emu.add_machine_stop_notifier(function()
  local f = assert(io.open(out, "w"))
  local pats = {}
  for k in pairs(r.game_patterns) do pats[#pats + 1] = k end
  table.sort(pats)
  f:write(string.format(
    '{"frames":%d,"game_frames":%d,"game_loaded":%d,"game_not_loaded":%d,"attract_frames":%d,' ..
    '"attract_slots_original":%d,"title_shown_with_eyes":%d,"slot_displayed_in_game":%d,"table_checks":%d,' ..
    '"table_mismatch":%d,"not_loaded_ranges":["%s"],"ghost_patterns_in_game":["%s"],"first":{%s}}\n',
    r.frames, r.game_frames, r.game_loaded, r.game_not_loaded, r.attract_frames, r.attract_slots_original,
    r.title_shown_with_eyes, r.slot_displayed_in_game, r.table_checks, r.table_mismatch,
    table.concat(r.not_loaded_ranges, '","'), table.concat(pats, '","'),
    (function() local t = {} for k, v in pairs(r.first) do t[#t + 1] = string.format('"%s":%d', k, v) end return table.concat(t, ",") end)()))
  f:close()
end)
