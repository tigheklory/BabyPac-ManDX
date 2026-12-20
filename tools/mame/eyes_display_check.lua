-- Read-only check for directional ghost eyes step 2 (docs/design/DIRECTIONAL_GHOST_EYES.md).
-- Environment: EYES_OUT (report file), EYES_SLOTS / EYES_ART (as eyes_load_check.lua),
-- optional EYES_SAT_LOG (write one line per frame from 700 on: the 128-byte sprite table
-- as hex, for frame-by-frame comparison between builds), optional EYES_SHOTS (frames for
-- screenshots, saved as EYES_OUT.<frame>.png), optional CENSUS_PLAYER (the 0026 automatic
-- player, with BPDX_CAPTURE_DIR and BPDX_FRAMES), optional EYES_FRAMES (stop after this frame).
local out = assert(os.getenv("EYES_OUT"))
local player = os.getenv("CENSUS_PLAYER")
if player then dofile(player) end
local m = manager.machine
local ram = m.devices[":videocpu"].spaces["program"]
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
-- EYES_LOOKAHEAD=1 (step 3): a ghost holding a plan for its corridor ($6238 + ghost, node in
-- bits 0-6) should show the planned direction ($6230 + ghost) instead of its current one.
local lookahead = os.getenv("EYES_LOOKAHEAD") == "1"
-- EYES_PLAN_HIT (hex): the arrival check's "use the plan" instruction. Every use must be of
-- a nonzero key that names the ghost's node and corridor end.
local plan_hit = os.getenv("EYES_PLAN_HIT") and tonumber(os.getenv("EYES_PLAN_HIT"), 16)
local satlog = os.getenv("EYES_SAT_LOG") and assert(io.open(os.getenv("EYES_SAT_LOG"), "w"))
-- optional EYES_RUN_LOG: one line per mismatch run of 4+ frames, with the state at its start.
local runlog = os.getenv("EYES_RUN_LOG") and assert(io.open(os.getenv("EYES_RUN_LOG"), "w"))
local runstate = {}

-- Body groups by pattern; expected group by direction ($20 left, $10 right, $40 down, $80 up).
local group = {[0x54] = "left", [0x58] = "left", [0xD0] = "right", [0xD4] = "right",
               [0xD8] = "down", [0xDC] = "down", [0xE0] = "up", [0xE4] = "up",
               [0xF4] = "frightened", [0xF8] = "frightened"}
local expect = {[0x20] = "left", [0x10] = "right", [0x40] = "down", [0x80] = "up"}
-- EYES_RETURNING=1 (step 4): returning eyes have a pattern per direction too, and are checked
-- against the ghost's current direction (they have no plan).
local returning = os.getenv("EYES_RETURNING") == "1"
if returning then
  group[0x5C], group[0xE8], group[0xEC], group[0xF0] = "eyes left", "eyes right", "eyes down", "eyes up"
end

local r = {frames = 0, game_frames = 0, ghost_body_frames = 0, body_matches_direction = 0,
           body_mismatch = 0, mismatch_by_direction = {}, mismatch_runs = {}, longest_mismatch = 0,
           moving_mismatch_runs = {}, still_mismatch_runs = {}, longest_moving_mismatch = 0,
           frightened_frames = 0, frightened_with_body = 0, showing_plan_ahead = 0,
           plan_uses = 0, plan_uses_bad = 0, eyes_frames = 0, eyes_match_direction = 0, patterns = {}, by_group = {},
           slot_shown_without_art = 0, ghost_slot_in_attract = 0, first = {}}
-- Within a run of frames whose art disagrees with the direction, "moving" counts only the
-- frames in which the ghost moved (one or two pixels since the previous frame): the lag a
-- player can see. Frames without movement are the game holding the ghosts still (READY,
-- death). A run with no movement is "still".
local frame, runs, moved, where = 0, {0, 0, 0, 0}, {false, false, false, false}, {}
local function note(key) if not r.first[key] then r.first[key] = frame end end
local function bump(t, k) t[k] = (t[k] or 0) + 1 end

if plan_hit then
  local cpu = m.devices[":videocpu"]
  _G.d_hit = ram:install_read_tap(plan_hit, plan_hit, "planhit", function()
    if cpu.state["CURPC"].value ~= plan_hit then return end
    local g = cpu.state["A"].value
    local key = ram:read_u8(0x6238 + g)
    local want = ram:read_u8(0x6016 + 4 * g) | (ram:read_u8(0x600F) ~= 0 and 0x80 or 0)
    r.plan_uses = r.plan_uses + 1
    if key == 0 or key ~= want then r.plan_uses_bad = r.plan_uses_bad + 1; r.first.plan_use_bad = r.first.plan_use_bad or frame end
  end)
end

local function slot_has_art(p)
  local i = isslot[p]
  local base = 0x3800 + p * 8
  for k = 0, 31 do if vram:read_u8(base + k) ~= art[i][k] then return false end end
  return true
end

-- EYES_FLICKER (hex, step 5): the end of the display step (FEOUT). The table is sampled
-- there, once per interrupt: MAME's frame end falls inside the step, in the vertical blank
-- after the frame was drawn. A ghost whose logical pattern (the shadow, $6242 + 4 * ghost) is
-- a body must show, on the frame the interrupt starts (counter $6002 + 1), the body without
-- eyes ($D0 frames 0-3, $D4 frames 4-7 of 8) in its own color on even frames and the eyes for
-- its direction in white on odd frames, once LOADED ($6261) is set; any other ghost its logical
-- pattern and color. The
-- direction checks below then use the logical pattern. Out of a game the table is sampled at
-- MAME's frame end, as without EYES_FLICKER, so attract logs compare frame for frame.
local flicker = os.getenv("EYES_FLICKER") and tonumber(os.getenv("EYES_FLICKER"), 16)
local feyes = {[0x54] = 0x5C, [0x58] = 0x5C, [0xD0] = 0xE8, [0xD4] = 0xE8,
               [0xD8] = 0xEC, [0xDC] = 0xEC, [0xE0] = 0xF0, [0xE4] = 0xF0}
if flicker then
  r.flicker_body_frames, r.flicker_eyes_frames, r.flicker_wrong, r.plain_wrong, r.flicker_samples = 0, 0, 0, 0, 0
end
-- EYES_SPRITES (hex, step 6): the end of the display step (FEOUT) of the eyes-sprite build.
-- While its shadow is in use ($6260), the table's sprites 0-13 must be exactly what the rules
-- give from the shadow ($6262, 56 bytes) and the mode ($62D2), as eyes_sprites.asm states them.
-- Also counted: eyes sprites shown, and those losing lines to four sprites before them on a
-- line (box lines, as the chip counts; invisible sprites count too).
local sprites = os.getenv("EYES_SPRITES") and tonumber(os.getenv("EYES_SPRITES"), 16)
local ftab = {[0x54] = {0x5C, 0xD0}, [0x58] = {0x5C, 0xD4}, [0xD0] = {0xE8, 0xD0}, [0xD4] = {0xE8, 0xD4},
              [0xD8] = {0xEC, 0xD0}, [0xDC] = {0xEC, 0xD4}, [0xE0] = {0xF0, 0xD0}, [0xE4] = {0xF0, 0xD4}}
local stab = {[0xD0] = 0x54, [0xD8] = 0x54, [0xE0] = 0x54, [0xD4] = 0x58, [0xDC] = 0x58, [0xE4] = 0x58,
              [0xE8] = 0x5C, [0xEC] = 0x5C, [0xF0] = 0x5C}
if sprites then
  r.sprites_samples, r.sprites_wrong, r.eyes_sprites_shown, r.eyes_sprites_cut, r.eyes_lines_cut = 0, 0, 0, 0, 0
  r.sprites_wrong_bytes = {}
  r.eyes_cut_run_max = 0
  r.flicker_samples = 0
  flicker = sprites  -- sampled at the display step's end, like step 5
end
local function compose()
  local shad, last = {}, {}
  for k = 0, 55 do shad[k] = ram:read_u8(0x6262 + k); last[k] = shad[k] end
  local mode = ram:read_u8(0x62D2)
  if mode == 0 then return last, shad end
  for k = 0, 8 do
    if shad[4 * k] == 0xD0 then for j = k, 8 do last[4 * j] = 0xC0 end; break end
  end
  for j = 4, 8 do if shad[4 * j + 3] & 0x0F == 0 then last[4 * j] = 0xC0 end end
  for g = 0, 3 do
    local o, lp = 4 * g, shad[4 * g + 2]
    if mode & 0x80 ~= 0 then
      if ftab[lp] and shad[o + 3] & 0x0F ~= 0 then
        last[o + 2] = ftab[lp][2]
        last[0x24 + o], last[0x25 + o], last[0x26 + o], last[0x27 + o] = last[o], last[o + 1], ftab[lp][1], 0x0F
      else last[0x24 + o] = 0xC0 end
    else
      if stab[lp] then last[o + 2] = stab[lp] end
      last[0x24 + o] = 0xC0
    end
  end
  last[0x34] = 0xD0
  return last, shad
end
-- The fruit code's direct color stores (STA <$00 at $81ED, $824E, $8259) follow a WRITE and
-- rely on the VDP address it leaves: they must land in the sprite table. Build 13's broke
-- this (the color went into the bitmap and the fruit was never shown).
r.fruit_direct_in_table, r.fruit_direct_elsewhere, r.fruit_frames = 0, 0, 0
do
  local cpu = m.devices[":videocpu"]
  _G.d_fruit = vram:install_write_tap(0x0000, 0x3FFF, "fruit", function(offset)
    local pc = cpu.state["CURPC"].value
    if pc >= 0x81E0 and pc <= 0x8262 and frame >= 700 then
      if offset >= 0x1B00 and offset <= 0x1B7F then r.fruit_direct_in_table = r.fruit_direct_in_table + 1
      else
        r.fruit_direct_elsewhere = r.fruit_direct_elsewhere + 1
        r.fruit_direct_elsewhere_cases = r.fruit_direct_elsewhere_cases or {}
        if #r.fruit_direct_elsewhere_cases < 4 then
          r.fruit_direct_elsewhere_cases[#r.fruit_direct_elsewhere_cases + 1] = string.format('"frame %d pc %04X vram %04X"', frame, pc, offset)
        end
      end
    end
  end)
end
local function lines_of(y) if y > 0xE0 then y = y - 256 end; return y + 1, y + 16 end
-- Step 7 (EYES_SWAP): eyes and bodies trade places on odd frames after a crowded table, as
-- eyes_swap.asm states it. CROWD ($62D3) and ORDER ($62D4) are checked against these rules.
local swap = os.getenv("EYES_SWAP") ~= nil
-- Step 8 (EYES_ROTATE): step 6's order, the eyes sprites 9-12 rotated by $6002 & 3 (eyes_rotate.asm).
local rotate = os.getenv("EYES_ROTATE") ~= nil
local function rotated(t, k)
  local o = {}
  for i = 0, 55 do o[i] = t[i] end
  for i = 0, 3 do for b = 0, 3 do o[0x24 + 4 * i + b] = t[0x24 + 4 * ((i + k) & 3) + b] end end
  return o
end
local rot_k = 0
local function crowded(t)  -- the asm's check, on the even-order table t
  if ram:read_u8(0x62D2) & 0x80 == 0 then return false end
  local function v(y) local a = (y + 0x20) & 0xFF; if a == 0 or a >= 0xDF then return nil end; return a end
  for e = 9, 12 do
    local ve = v(t[4 * e])
    if ve then
      local n = 0
      for i = 0, e - 1 do local vi = v(t[4 * i]); if vi and math.abs(vi - ve) < 16 then n = n + 1 end end
      if n >= 4 then return true end
    end
  end
  return false
end
local function permuted(t, order)
  if order == 0 then return t end
  local o, map = {}, {9, 10, 11, 12, 4, 5, 6, 7, 8, 0, 1, 2, 3, 13}  -- shown place -> even place
  for i = 0, 13 do for b = 0, 3 do o[4 * i + b] = t[4 * map[i + 1] + b] end end
  return o
end
local prev_frame, prev_crowd
if rotate then r.lines_cut = {} end
if swap or rotate then
  if swap then r.swap_frames, r.crowded_frames, r.swap_order_wrong, r.crowd_wrong, r.swap_order_unchecked = 0, 0, 0, 0, 0 end
  r.lines_cut = {}            -- by order and role: lines lost to four sprites before
  r.unknown_direct_writes = 0
  local cpu = m.devices[":videocpu"]
  local put0, put1 = (function(a) local x, y = a:match("(%x+)-(%x+)"); return tonumber(x, 16), tonumber(y, 16) end)(assert(os.getenv("EYES_PUT")))
  _G.d_direct = vram:install_write_tap(0x1B00, 0x1B37, "direct", function(offset)
    if ram:read_u8(0x6260) == 0 or frame < 700 then return end
    local pc = cpu.state["CURPC"].value
    if (pc >= put0 and pc <= put1) or (pc >= 0x81E0 and pc <= 0x8262) then return end
    r.unknown_direct_writes = r.unknown_direct_writes + 1
    r.unknown_direct_cases = r.unknown_direct_cases or {}
    if #r.unknown_direct_cases < 6 then r.unknown_direct_cases[#r.unknown_direct_cases + 1] = string.format('"frame %d pc %04X vram %04X"', frame, pc, offset) end
  end)
end
local eyes_run, room_run = {0, 0, 0, 0}, {0, 0, 0, 0}
local function sprite_check()
  r.sprites_samples = r.sprites_samples + 1
  local want = compose()
  local order = 0
  if swap then
    local cnt = ram:read_u8(0x6002)
    order = ram:read_u8(0x62D4)
    if order ~= 0 then r.swap_frames = r.swap_frames + 1 end
    if prev_frame == frame - 1 then
      local expect = (ram:read_u8(0x62D2) & 0x80 ~= 0 and prev_crowd and cnt & 1 == 1) and 1 or 0
      if expect ~= order then r.swap_order_wrong = r.swap_order_wrong + 1; note("swap_order_wrong") end
    else r.swap_order_unchecked = r.swap_order_unchecked + 1 end
    local c = crowded(want)
    if c then r.crowded_frames = r.crowded_frames + 1 end
    if (ram:read_u8(0x62D3) ~= 0) ~= c then r.crowd_wrong = r.crowd_wrong + 1; note("crowd_wrong") end
    prev_frame, prev_crowd = frame, c
    want = permuted(want, order)
  end
  rot_k = 0
  if rotate and ram:read_u8(0x62D2) & 0x80 ~= 0 then
    rot_k = ram:read_u8(0x6002) & 3
    want = rotated(want, rot_k)
  end
  local bad = false
  for k = 0, 55 do
    if vram:read_u8(0x1B00 + k) ~= want[k] then
      bad = true
      local key = string.format("sprite %d byte %d", k // 4, k % 4); r.sprites_wrong_bytes[key] = (r.sprites_wrong_bytes[key] or 0) + 1
      r.sprites_wrong_cases = r.sprites_wrong_cases or {}
      if #r.sprites_wrong_cases < 6 then
        local y = {}
        for i = 0, 13 do y[#y + 1] = string.format("%02X", vram:read_u8(0x1B00 + 4 * i)) end
        local sy = {}
        for i = 0, 9 do sy[#sy + 1] = string.format("%02X%02X", ram:read_u8(0x6262 + 4 * i), ram:read_u8(0x6265 + 4 * i)) end
        local ly = {}
        for i = 0, 13 do ly[#ly + 1] = string.format("%02X", ram:read_u8(0x629A + 4 * i)) end
        r.sprites_wrong_cases[#r.sprites_wrong_cases + 1] = string.format('"frame %d %s shown %02X wanted %02X mode %02X table Y %s step buffer Y %s shadow Y+color %s"',
          frame, key, vram:read_u8(0x1B00 + k), want[k], ram:read_u8(0x62D2), table.concat(y, " "), table.concat(ly, " "), table.concat(sy, " "))
      end
    end
  end
  if bad then r.sprites_wrong = r.sprites_wrong + 1; note("sprites_wrong") end
  local ys = {}
  for i = 0, 31 do
    local y = vram:read_u8(0x1B00 + 4 * i)
    if y == 0xD0 then break end
    ys[#ys + 1] = y
  end
  if swap or rotate then
    -- lines lost by each sprite: lines it covers where four sprites before it also do
    local ord = rotate and "rotate" or (order ~= 0 and "swap" or "even")
    local function role(i)
      if i == 4 then return "baby" elseif i >= 5 and i <= 8 then return "fruit" end
      if (i <= 3) == (order == 0) then return "body" else return "eyes" end
    end
    local cut_of = {}
    for i = 0, math.min(#ys, 13) - 1 do
      local y = ys[i + 1]
      local cut = 0
      if not (y >= 0xC0 and y <= 0xE0) then
        local a, b = lines_of(y)
        for line = math.max(a, 0), math.min(b, 191) do
          local before = 0
          for j = 1, i do local c, d = lines_of(ys[j]); if line >= c and line <= d then before = before + 1 end end
          if before >= 4 then cut = cut + 1 end
        end
      end
      cut_of[i] = cut
      if cut > 0 then local k = ord .. " " .. role(i); r.lines_cut[k] = (r.lines_cut[k] or 0) + cut end
    end
  end
  for k = 1, 4 do
    local e = (swap and order ~= 0) and k - 1 or 8 + k
    local y = ys[e + 1]
    local g = k  -- the ghost (1-4) whose eyes are at this place
    if rotate then g = ((k - 1 + rot_k) & 3) + 1 end
    if swap then g = k end
    if not (y and not (y >= 0xC0 and y <= 0xE0)) then eyes_run[g] = 0; room_run[g] = 0 end
    if y and not (y >= 0xC0 and y <= 0xE0) then
      r.eyes_sprites_shown = r.eyes_sprites_shown + 1
      local a, b = lines_of(y)
      local cut, room_cut = 0, 0  -- room_cut: lost although bodies, Baby and fruit left room
      for line = math.max(a, 0), math.min(b, 191) do
        local before, others = 0, 0
        for i = 1, e do
          local c, d = lines_of(ys[i]); if line >= c and line <= d then before = before + 1; if i <= 9 then others = others + 1 end end
        end
        if before >= 4 then cut = cut + 1; if others < 4 then room_cut = room_cut + 1 end end
      end
      r.eyes_lines_cut_with_room = (r.eyes_lines_cut_with_room or 0) + room_cut
      if room_cut > 0 then room_run[g] = room_run[g] + 1 else room_run[g] = 0 end
      if room_run[g] > (r.eyes_cut_with_room_run_max or 0) then r.eyes_cut_with_room_run_max = room_run[g]; r.eyes_cut_with_room_run_max_frame = frame end
      if cut > 0 then r.eyes_sprites_cut = r.eyes_sprites_cut + 1; r.eyes_lines_cut = r.eyes_lines_cut + cut end
      -- longest run of consecutive frames in which one ghost's eyes lose lines
      if cut > 0 then eyes_run[g] = eyes_run[g] + 1 else eyes_run[g] = 0 end
      if eyes_run[g] > r.eyes_cut_run_max then r.eyes_cut_run_max = eyes_run[g]; r.eyes_cut_run_max_frame = frame end
      local p = vram:read_u8(0x1B02 + 4 * e)
      if isslot[p] and not slot_has_art(p) then r.slot_shown_without_art = r.slot_shown_without_art + 1; note("slot_shown_without_art") end
    end
  end
end
local check
_G.d_sub = emu.add_machine_frame_notifier(function()
  frame = frame + 1
  if shots[frame] then m.screens[":screen"]:snapshot(string.format("%s.%d.png", out, frame)) end
  if stop > 0 and frame >= stop then m:exit() end
  if frame < 700 then return end
  if not flicker or ram:read_u8(0x602B) & 0x80 == 0 then check() end
end)
if flicker then
  local cpu = m.devices[":videocpu"]
  _G.d_flick = ram:install_read_tap(flicker, flicker, "flicker", function()
    if cpu.state["CURPC"].value == flicker and frame >= 700 and ram:read_u8(0x602B) & 0x80 ~= 0 then r.flicker_samples = r.flicker_samples + 1; check() end
  end)
end
check = function()
  r.frames = r.frames + 1
  if satlog then
    local b = {}
    for a = 0x1B00, 0x1B7F do b[#b + 1] = string.format("%02X", vram:read_u8(a)) end
    satlog:write(frame, " ", table.concat(b), "\n")
  end
  local game = ram:read_u8(0x602B) & 0x80 ~= 0
  if game then
    r.game_frames = r.game_frames + 1
    for j = 5, 8 do  -- a fruit (patterns $90-$9C, nonzero color) on screen
      local y, p, c = vram:read_u8(0x1B00 + 4 * j), vram:read_u8(0x1B02 + 4 * j), vram:read_u8(0x1B03 + 4 * j) & 0x0F
      if y == 0xD0 then break end
      if y < 0xC0 and p >= 0x90 and p <= 0x9C and c ~= 0 then r.fruit_frames = r.fruit_frames + 1; break end
    end
  end
  local fright = ram:read_u8(0x6008)
  for i = 0, 3 do
    local y = vram:read_u8(0x1B00 + 4 * i)
    local p, c = vram:read_u8(0x1B02 + 4 * i), vram:read_u8(0x1B03 + 4 * i) & 0x0F
    if sprites and game then
      if i == 0 then sprite_check() end
      -- only a sprite on screen: the names attract screen (dx-build-06) leaves its patterns in
      -- sprites 0-3, parked at Y $CF, until the game's first table copy loads the slots
      if isslot[p] and not slot_has_art(p) and not (y >= 0xC0 and y <= 0xE0) then r.slot_shown_without_art = r.slot_shown_without_art + 1; note("slot_shown_without_art") end
      p, c = ram:read_u8(0x6264 + 4 * i), ram:read_u8(0x6265 + 4 * i) & 0x0F
    elseif flicker and game then
      local lp, lc = ram:read_u8(0x6242 + 4 * i), ram:read_u8(0x6243 + 4 * i) & 0x0F
      local n = (ram:read_u8(0x6002) + 1) & 0xFF
      local wp, wc = lp, lc
      if ram:read_u8(0x6261) == 0 then  -- not loaded: original patterns for the borrowed slots
        wp = ({[0xD0] = 0x54, [0xD8] = 0x54, [0xE0] = 0x54, [0xD4] = 0x58, [0xDC] = 0x58, [0xE4] = 0x58,
               [0xE8] = 0x5C, [0xEC] = 0x5C, [0xF0] = 0x5C})[lp] or lp
      end
      if feyes[lp] and ram:read_u8(0x6261) ~= 0 then  -- LOADED: the slots hold Tighe's patterns
        if n & 1 == 1 then wp, wc = feyes[lp], 0x0F; r.flicker_eyes_frames = r.flicker_eyes_frames + 1
        else wp = (n & 4 == 0) and 0xD0 or 0xD4; r.flicker_body_frames = r.flicker_body_frames + 1 end
      end
      if p ~= wp or c ~= wc then
        if feyes[lp] and ram:read_u8(0x6261) ~= 0 then r.flicker_wrong = r.flicker_wrong + 1; note("flicker_wrong")
        else r.plain_wrong = r.plain_wrong + 1; note("plain_wrong") end
      end
      if isslot[p] and not slot_has_art(p) then
        r.slot_shown_without_art = r.slot_shown_without_art + 1; note("slot_shown_without_art")
        r.slot_cases = r.slot_cases or {}
        if #r.slot_cases < 5 then
          r.slot_cases[#r.slot_cases + 1] = string.format('"frame %d ghost %d shown %02X logical %02X loaded %d"', frame, i, p, lp, ram:read_u8(0x6261))
        end
      end
      p, c = lp, lc
    end
    local visible = c ~= 0 and (y < 0xC0 or y > 0xE0)
    local mismatch = false
    local here = y * 256 + vram:read_u8(0x1B01 + 4 * i)
    if visible then
      if isslot[p] and not slot_has_art(p) then
        if game then r.slot_shown_without_art = r.slot_shown_without_art + 1; note("slot_shown_without_art")
        else r.ghost_slot_in_attract = r.ghost_slot_in_attract + 1; note("ghost_slot_in_attract") end
      end
      if game then
        bump(r.patterns, string.format("%02X", p))
        local g = group[p]
        if g then bump(r.by_group, g) end
        local frightened = fright & (0x08 >> i) ~= 0
        if g == "frightened" then
          r.frightened_frames = r.frightened_frames + 1
        elseif g and g:sub(1, 5) == "eyes " then
          r.eyes_frames = r.eyes_frames + 1
          local d = ram:read_u8(0x6015 + 4 * i)
          if g:sub(6) == (expect[d] or "left") then
            r.eyes_match_direction = r.eyes_match_direction + 1
          else
            bump(r.mismatch_by_direction, string.format("eyes dir %02X shown %s", d, g))
            mismatch = true
          end
        elseif g then
          r.ghost_body_frames = r.ghost_body_frames + 1
          if frightened and (c == 0x04 or c == 0x0E) then r.frightened_with_body = r.frightened_with_body + 1; note("frightened_with_body") end
          local d = ram:read_u8(0x6015 + 4 * i)
          if lookahead then
            local key = ram:read_u8(0x6238 + i)
            if key ~= 0 and key & 0x7F == ram:read_u8(0x6016 + 4 * i) then
              if ram:read_u8(0x6230 + i) ~= d then r.showing_plan_ahead = r.showing_plan_ahead + 1 end
              d = ram:read_u8(0x6230 + i)
            end
          end
          local want = expect[d] or "left"
          if g == want then
            r.body_matches_direction = r.body_matches_direction + 1
          else
            r.body_mismatch = r.body_mismatch + 1
            bump(r.mismatch_by_direction, string.format("dir %02X shown %s", d, g))
            mismatch = true
          end
        end
      end
    end
    if mismatch then
      if runs[i + 1] == 0 and runlog then
        runstate[i + 1] = string.format("ghost %d start %d dir %02X pat %02X color %02X 6008 %02X 6012 %02X 602A %02X 6002 %02X y %02X x %02X",
          i, frame, ram:read_u8(0x6015 + 4 * i), p, c, ram:read_u8(0x6008), ram:read_u8(0x6012), ram:read_u8(0x602A), ram:read_u8(0x6002), y, vram:read_u8(0x1B01 + 4 * i))
      end
      -- compared with the previous frame, so a one-frame run is classified too
      if runs[i + 1] == 0 then moved[i + 1] = false end
      -- one or two pixels on one axis is movement; a reset to the start position is not
      local before = where[i + 1]
      if before and before ~= here and math.abs(before // 256 - y) <= 2 and math.abs(before % 256 - here % 256) <= 2 then
        moved[i + 1] = (moved[i + 1] or 0) + 1
      end
      runs[i + 1] = runs[i + 1] + 1
    elseif runs[i + 1] > 0 then
      bump(r.mismatch_runs, tostring(runs[i + 1]))
      bump(moved[i + 1] and r.moving_mismatch_runs or r.still_mismatch_runs, tostring(moved[i + 1] or runs[i + 1]))
      if moved[i + 1] and moved[i + 1] > r.longest_moving_mismatch then r.longest_moving_mismatch = moved[i + 1]; r.first.longest_moving_mismatch_end = frame end
      if runlog and runs[i + 1] >= 4 then runlog:write(runstate[i + 1], " length ", runs[i + 1], " moving ", moved[i + 1] or 0, "\n") end
      if runs[i + 1] > r.longest_mismatch then r.longest_mismatch = runs[i + 1]; r.first.longest_mismatch_end = frame end
      runs[i + 1] = 0
    end
    where[i + 1] = here
  end
end

local function obj(t)
  local keys = {}
  for k in pairs(t) do keys[#keys + 1] = k end
  table.sort(keys)
  local parts = {}
  for _, k in ipairs(keys) do
    local v = t[k]
    parts[#parts + 1] = string.format('"%s":%s', k, type(v) == "table" and obj(v) or tostring(v))
  end
  return "{" .. table.concat(parts, ",") .. "}"
end

_G.d_stop = emu.add_machine_stop_notifier(function()
  if satlog then satlog:close() end
  if runlog then runlog:close() end
  local f = assert(io.open(out, "w"))
  f:write(obj(r), "\n")
  f:close()
end)
