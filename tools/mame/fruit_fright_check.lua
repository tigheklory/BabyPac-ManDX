-- Read-only check for Easy mode's fruit frightening (specs/graphics/fruit_fright.asm).
-- Environment: FRUIT_OUT (report), FRUIT_EATEN / FRUIT_SCARE (hex addresses of FEATEN and
-- FSCARE in the build's listing), CENSUS_PLAYER (the 0026 automatic player), and the player's
-- own variables. Nothing is written to RAM or VRAM.
-- For each fruit eaten (FEATEN reached) it records how far Baby is from the fruit, whether
-- the next frightening (FSCARE) follows within 2 frames, and what that frightening set:
-- the time $600C, the frightened bits $6008 and the ghost colors. Energizer frightenings
-- ($BBF5) are recorded the same way, for comparison.
dofile(assert(os.getenv("CENSUS_PLAYER")))
local m = manager.machine
local cpu = m.devices[":videocpu"]
local ram = cpu.spaces["program"]
local eaten_at = tonumber(assert(os.getenv("FRUIT_EATEN")), 16)
local scare_at = tonumber(assert(os.getenv("FRUIT_SCARE")), 16)
local frame = 0
local r = {fruit_eaten = 0, scares = 0, scares_after_fruit = 0, fruit_without_scare = 0, scare_without_fruit = 0,
           energizers = 0, baby_fruit_distance_max = 0, scare_delay_max = 0, cases = {},
           fruit_time = {}, energizer_time = {}, wrong_time = 0, ghosts_not_frightened = 0, not_blue = 0}
local pending_fruit, pending_check = nil, {}
local times = {[1] = 0xC8, [2] = 0x96, [3] = 0x78, [4] = 0x64}
local function want_time(level) return times[level] or (level > 4 and 0x50 or 0xC8) end

local function bump(t, k) t[k] = (t[k] or 0) + 1 end
local function shadow(i, b) return ram:read_u8(0x6262 + 4 * i + b) end

local function fetch(address, fn)
  return ram:install_read_tap(address, address, "f" .. address, function()
    if cpu.state["CURPC"].value == address and ram:read_u8(0x602B) & 0x80 ~= 0 then fn() end
  end)
end

_G.ff_eaten = fetch(eaten_at, function()
  r.fruit_eaten = r.fruit_eaten + 1
  -- Baby (sprite 4) and the fruit (sprite 5) in the game's own sprite table (the shadow)
  local dy = math.abs(shadow(4, 0) - shadow(5, 0))
  local dx = math.abs(shadow(4, 1) - shadow(5, 1))
  local d = math.max(dx, dy)
  if d > r.baby_fruit_distance_max then r.baby_fruit_distance_max = d end
  if #r.cases < 8 then
    r.cases[#r.cases + 1] = string.format('"frame %d Baby %02X,%02X fruit %02X,%02X pattern %02X level %d"', frame,
      shadow(4, 0), shadow(4, 1), shadow(5, 0), shadow(5, 1), shadow(5, 2), ram:read_u8(0x6039))
  end
  if pending_fruit then r.fruit_without_scare = r.fruit_without_scare + 1 end
  pending_fruit = frame
end)

local function after(kind)
  pending_check[#pending_check + 1] = {kind = kind, eyes = ram:read_u8(0x6012), level = ram:read_u8(0x6039), at = frame}
end
_G.ff_scare = fetch(scare_at, function()
  r.scares = r.scares + 1
  if pending_fruit then
    r.scares_after_fruit = r.scares_after_fruit + 1
    local delay = frame - pending_fruit
    if delay > r.scare_delay_max then r.scare_delay_max = delay end
    pending_fruit = nil
  else r.scare_without_fruit = r.scare_without_fruit + 1 end
  after("fruit")
end)
_G.ff_energizer = fetch(0xBBF5, function() r.energizers = r.energizers + 1; after("energizer") end)

_G.ff_frame = emu.add_machine_frame_notifier(function()
  frame = frame + 1
  if pending_fruit and frame - pending_fruit > 2 then r.fruit_without_scare = r.fruit_without_scare + 1; pending_fruit = nil end
  for _, p in ipairs(pending_check) do
    local t = ram:read_u8(0x600C)
    bump(p.kind == "fruit" and r.fruit_time or r.energizer_time, string.format("level %d time %02X", p.level, t))
    if t ~= want_time(p.level) then r.wrong_time = r.wrong_time + 1 end
    local bits = ram:read_u8(0x6008)
    for g = 0, 3 do
      -- a ghost returning as eyes before, or eaten during this frame, is left out
      local eyes = (p.eyes | ram:read_u8(0x6012)) & (0x11 << g) ~= 0
      if not eyes then
        local missed = bits & (0x08 >> g) == 0
        if missed then r.ghosts_not_frightened = r.ghosts_not_frightened + 1 end
        if shadow(g, 3) & 0x0F ~= 0x04 then r.not_blue = r.not_blue + 1; missed = true end
        if missed then
          r.missed_cases = r.missed_cases or {}
          if #r.missed_cases < 6 then
            r.missed_cases[#r.missed_cases + 1] = string.format('"%s at frame %d ghost %d: eyes %02X then %02X, frightened %02X, color %02X, pattern %02X"',
              p.kind, p.at, g, p.eyes, ram:read_u8(0x6012), bits, shadow(g, 3), shadow(g, 2))
          end
        end
      end
    end
  end
  pending_check = {}
end)

_G.ff_stop = emu.add_machine_stop_notifier(function()
  local function obj(t)
    local parts = {}
    for k, v in pairs(t) do
      local value
      if type(v) == "table" then
        if #v > 0 then value = "[" .. table.concat(v, ", ") .. "]" else value = obj(v) end
      else value = tostring(v) end
      parts[#parts + 1] = string.format('"%s": %s', k, value)
    end
    table.sort(parts)
    return "{" .. table.concat(parts, ", ") .. "}"
  end
  local f = assert(io.open(assert(os.getenv("FRUIT_OUT")), "w"))
  f:write(obj(r), "\n")
  f:close()
end)
