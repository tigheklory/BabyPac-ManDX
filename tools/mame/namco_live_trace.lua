-- Prompt 0034: live ghost-AI trace while Tighe plays namco-ai-build-01 by hand.
--
-- Read-only. Nothing here writes emulated memory, presses inputs or changes speed.
--   * Read taps on single opcode addresses of the 0032 AI code (namco_ai.lst) fire when the
--     MC6809 fetches that opcode. Each callback checks CURPC, so a dummy read of the next
--     byte by an inherent instruction (RTS, NOP...) is ignored, then reads the registers and
--     stack the instruction is about to use: the AI's own results, not a prediction.
--   * Write taps on the ghost records see the commit code store the chosen move.
--   * Once per frame: game RAM, the sprite attribute table and the player's inputs.
-- Output in BPDX_TRACE_DIR: session.json, events.jsonl, frames.csv, snap/ (marker shots).
-- Keys: BPDX_MARK_KEY (default KEYCODE_U) marks a moment; BPDX_OVERLAY_KEY (default
-- KEYCODE_BACKSLASH) toggles a text overlay, off at start. The trace runs either way.

local dir = assert(os.getenv("BPDX_TRACE_DIR"), "BPDX_TRACE_DIR not set")
local machine = manager.machine
local cpu = machine.devices[":videocpu"]
local ram = cpu.spaces["program"]
local vram = machine.devices[":crtc"].spaces["vram"]
local screen = machine.screens[":screen"]
local input = machine.input
local st = cpu.state

local CLOCK = 3579545 / 4
-- Ghost name per actor slot. The launcher passes the build's own assignment; without it, the
-- Prompt 0032 slots (namco-ai-build-01).
local NAMES = {[0] = "Binky", "Sly", "Pippy", "Dinky"}
if os.getenv("BPDX_GHOST_NAMES") then
    local i = 0
    for name in os.getenv("BPDX_GHOST_NAMES"):gmatch("[^,]+") do NAMES[i] = name i = i + 1 end
end
local DIRS = {[0x10] = "R", [0x40] = "D", [0x20] = "L", [0x80] = "U", [0] = "-"}
local MAZES = {[0x8028] = 1, [0x802A] = 2, [0x802C] = 3}
local COLORS = {[0] = "transparent", "black", "medium green", "light green", "dark blue",
    "light blue", "dark red", "cyan", "medium red", "light red", "dark yellow", "light yellow",
    "dark green", "magenta", "gray", "white"}
local EYES_CALLER = {[0xACE2] = 0, [0xB05C] = 1, [0xB464] = 2, [0xB844] = 3}

-- Output files ------------------------------------------------------------------------
local events = assert(io.open(dir .. "/events.jsonl", "a"))
local frames = assert(io.open(dir .. "/frames.csv", "a"))
frames:write("frame,time,hook,irq,level,maze,player,pdir,py,px,cnt,phase,rev,fr,eyes,",
    "g0dir,g0node,g0y,g0x,g0color,g1dir,g1node,g1y,g1x,g1color,",
    "g2dir,g2node,g2y,g2x,g2color,g3dir,g3node,g3y,g3x,g3color,joy\n")

local function enc(v)
    local t = type(v)
    if t == "number" then
        if v == math.floor(v) then return string.format("%d", v) end
        return string.format("%.6f", v)
    elseif t == "string" then
        return '"' .. v:gsub('[%c"\\]', function(c) return string.format("\\u%04x", c:byte()) end) .. '"'
    elseif t == "boolean" then return tostring(v)
    elseif t == "nil" then return "null"
    elseif #v > 0 or next(v) == nil then
        local out = {}
        for i = 1, #v do out[i] = enc(v[i]) end
        return "[" .. table.concat(out, ",") .. "]"
    else
        local keys = {}
        for k in pairs(v) do keys[#keys + 1] = k end
        table.sort(keys)
        local out = {}
        for _, k in ipairs(keys) do out[#out + 1] = enc(tostring(k)) .. ":" .. enc(v[k]) end
        return "{" .. table.concat(out, ",") .. "}"
    end
end

local frame = 0          -- frames since this script started
local function now() return machine.time:as_double() end
local function emit(kind, fields)
    fields.ev = kind
    fields.frame = frame
    fields.time = now()
    events:write(enc(fields), "\n")
end

-- Helpers -------------------------------------------------------------------------------
local function u8(a) return ram:read_u8(a) end
local function s8(v) v = v & 0xFF return v >= 128 and v - 256 or v end
local function reg(name) return st[name].value end
local function pc_is(a) return st["CURPC"].value == a end
local function tile(y, x) return {(184 - y) >> 3, (x - 24) >> 3} end   -- documented 0032 conversion
local function ghost_record(g)
    local base = 0x6015 + 4 * g
    return {dir = u8(base), node = u8(base + 1), y = u8(base + 2), x = u8(base + 3)}
end
local function sat_color(g) return vram:read_u8(0x1B03 + 4 * g) & 0x0F end
local function state()
    local p = {dir = u8(0x6004), y = u8(0x6006), x = u8(0x6007)}
    p.tile = tile(p.y, p.x)
    local ghosts = {}
    for g = 0, 3 do
        local r = ghost_record(g)
        r.tile = tile(r.y, r.x)
        r.color = sat_color(g)
        ghosts[g + 1] = r
    end
    return {player = p, ghosts = ghosts, cnt = u8(0x600D) << 8 | u8(0x600E), phase = u8(0x6027),
        rev = u8(0x6028), fr = u8(0x6008), eyes = u8(0x6012), level = u8(0x6039),
        maze = MAZES[u8(0x603C) << 8 | u8(0x603D)] or 0, maze_ptr = u8(0x603C) << 8 | u8(0x603D),
        current_player = (u8(0x602B) & 1) + 1, route_group = u8(0x600F)}
end

-- Opcode taps ---------------------------------------------------------------------------
_G.bpdx0034 = {taps = {}, notifiers = {}}
local keep = _G.bpdx0034
local counts = {fired = 0, matched = 0}
local function at(address, name, fn)
    keep.taps[#keep.taps + 1] = ram:install_read_tap(address, address, name, function(offset)
        counts.fired = counts.fired + 1
        if offset == address and pc_is(address) then
            counts.matched = counts.matched + 1
            fn()
        end
    end)
end

local cur                 -- the decision being made
local emit_decision       -- defined with the per-frame code below
local pending = {}        -- finished decisions awaiting the commit write, per ghost
local last = {}           -- latest decision per ghost, for the overlay
local hook_ran = false
local resets, advances, reversals, decisions_total, eyes_total = 0, 0, 0, 0, 0

at(0xAC38, "namco", function()                      -- NAMCO: B = ghost
    local g = reg("B") & 0xFF
    local s = state()
    cur = {ghost = g, name = NAMES[g], phase = s.phase, chase = (s.phase & 1) == 1, cnt = s.cnt,
        rev_flags = s.rev, fr = s.fr, eyes = s.eyes, level = s.level, maze = s.maze,
        player = s.player, record = s.ghosts[g + 1], ghosts = s.ghosts, route_group = s.route_group,
        current_player = s.current_player, branch = {}, candidates = {}, pass = 1}
end)
at(0xB8F1, "t_chase", function() if cur then cur.branch[#cur.branch + 1] = "chase phase" end end)
at(0xB8FD, "t_binky", function() if cur then cur.branch[#cur.branch + 1] = "Binky: player tile" end end)
at(0xB901, "t_pippy", function() if cur then cur.branch[#cur.branch + 1] = "Pippy: 4 ahead" end end)
at(0xB906, "t_dinky", function() if cur then cur.branch[#cur.branch + 1] = "Dinky: 2 ahead x2 - Binky" end end)
at(0xB90B, "t_dinky2", function() if cur then cur.dinky_two_ahead = {s8(reg("A")), s8(reg("B"))} end end)
at(0xB913, "t_dinky3", function() if cur then cur.dinky_binky_tile = {s8(reg("A")), s8(reg("B"))} end end)
at(0xB922, "t_sly", function() if cur then cur.branch[#cur.branch + 1] = "Sly: distance check" end end)
at(0xB92E, "t_sly2", function()                       -- D = player tile, [S] = Sly's tile
    if cur then
        local sp = reg("S")
        cur.sly_player_tile = {s8(reg("A")), s8(reg("B"))}
        cur.sly_tile = {s8(u8(sp)), s8(u8(sp + 1))}
    end
end)
at(0xB935, "t_sly_d2", function() if cur then cur.sly_d2 = reg("D") & 0xFFFF end end)
at(0xB93F, "t_sly_near", function() if cur then cur.branch[#cur.branch + 1] = "Sly: retreat (d2 < 64)" end end)
at(0xB941, "t_scatter", function() if cur then cur.branch[#cur.branch + 1] = "scatter table" end end)
at(0xAC41, "target", function() if cur then cur.target = {s8(reg("A")), s8(reg("B"))} end end)
at(0xAC50, "reverse_dir", function() if cur then cur.reverse_dir = reg("A") & 0xFF end end)
at(0xAC57, "ghost_tile", function() if cur then cur.ghost_tile = {s8(reg("A")), s8(reg("B"))} end end)
at(0xB474, "dloop", function()                        -- Y -> DIRTAB entry, 8,S = excluded reversal
    if cur then
        local y, sp = reg("Y"), reg("S")
        local d = u8(y)
        cur.candidates[#cur.candidates + 1] = {pass = cur.pass, dir = DIRS[d] or d,
            excluded_reverse = d == u8(sp + 8)}
    end
end)
at(0xB482, "dnode", function()                        -- B = next node that way (0: no corridor)
    if cur then
        local c = cur.candidates[#cur.candidates]
        if c then c.node = reg("B") & 0xFF c.open = c.node ~= 0 end
    end
end)
at(0xB490, "dnext", function()                        -- A,B = the tile one step that way
    if cur then
        local c = cur.candidates[#cur.candidates]
        if c then c.next_tile = {s8(reg("A")), s8(reg("B"))} end
    end
end)
at(0xB493, "ddist", function()                        -- D = squared distance; 1,S = best so far
    if cur then
        local c = cur.candidates[#cur.candidates]
        if c then
            local sp = reg("S")
            c.d2 = reg("D") & 0xFFFF
            c.best_before = u8(sp + 1) << 8 | u8(sp + 2)
        end
    end
end)
at(0xB498, "dbest", function()
    if cur then
        local c = cur.candidates[#cur.candidates]
        if c then c.became_best = true end
    end
end)
at(0xB176, "dead_end", function() if cur then cur.pass = 2 cur.dead_end = true end end)
at(0xB17B, "ndone", function()                        -- 2,S node, 3,S direction, 9,S ghost
    if cur then
        local sp = reg("S")
        cur.chosen_node = u8(sp + 2)
        cur.chosen_dir = DIRS[u8(sp + 3)] or u8(sp + 3)
        cur.ghost_check = u8(sp + 9)
        cur.cycles_at = now() * CLOCK
        if pending[cur.ghost] then emit_decision(pending[cur.ghost], "superseded before commit") end
        cur.frame_made = frame
        pending[cur.ghost] = cur
        last[cur.ghost] = cur
        decisions_total = decisions_total + 1
        cur = nil
    end
end)
at(0xAD21, "reversal", function()                     -- A = new direction, X = ghost record
    local x = reg("X")
    local g = (x - 0x6015) // 4
    reversals = reversals + 1
    emit("reversal", {ghost = g, name = NAMES[g], from = DIRS[u8(x)] or u8(x),
        to = DIRS[reg("A") & 0xFF] or reg("A"), record = ghost_record(g), phase = u8(0x6027)})
end)
local frame_irq_prev
at(0xB995, "frame_hook", function() hook_ran = true end)
at(0xB9AF, "schedule_reset", function()
    resets = resets + 1
    local s = state()
    emit("schedule_reset", {cnt_before = s.cnt, phase_before = s.phase, rev_before = s.rev,
        irq = u8(0x6002), fr = s.fr, binky_node = s.ghosts[1].node, eyes = s.eyes,
        level = s.level, maze = s.maze, current_player = s.current_player,
        player = s.player, ghosts = s.ghosts})
end)
at(0xB9E4, "phase_advance", function()
    advances = advances + 1
    emit("phase_advance", {cnt = u8(0x600D) << 8 | u8(0x600E), from = u8(0x6027),
        to = u8(0x6027) + 1, level = u8(0x6039)})
end)
at(0xB05F, "eyes", function()
    local sp = reg("S")
    local caller = u8(sp) << 8 | u8(sp + 1)
    local g = EYES_CALLER[caller]
    eyes_total = eyes_total + 1
    emit("eyes_step", {ghost = g, name = g and NAMES[g], caller = caller, record = g and ghost_record(g)})
end)

-- Commit writes: the chosen move stored into the ghost record.
keep.taps[#keep.taps + 1] = ram:install_write_tap(0x6015, 0x6024, "commit", function(offset, data)
    local g, field = (offset - 0x6015) // 4, (offset - 0x6015) % 4
    local d = pending[g]
    if d and field <= 1 then
        d.commit = d.commit or {}
        d.commit[field == 0 and "dir" or "node"] = field == 0 and (DIRS[data & 0xFF] or data) or data & 0xFF
        d.commit_pc = st["CURPC"].value
    end
end)

-- Keys ----------------------------------------------------------------------------------
local MARK = os.getenv("BPDX_MARK_KEY") or "KEYCODE_U"
local OVERLAY = os.getenv("BPDX_OVERLAY_KEY") or "KEYCODE_BACKSLASH"
local function bound_elsewhere(token)
    local hits = {}
    for _, t in pairs(machine.ioport.types) do
        local seq = input:seq_to_tokens(machine.ioport:type_seq(t.type, t.player))
        if seq:find(token .. "%f[^%w_]") or seq:sub(-#token) == token then
            hits[#hits + 1] = (t.name or tostring(t.type)) .. " (" .. seq .. ")"
        end
    end
    for _, port in pairs(machine.ioport.ports) do
        for name, f in pairs(port.fields) do
            local seq = input:seq_to_tokens(f:input_seq("standard"))
            if seq:find(token .. "%f[^%w_]") or seq:sub(-#token) == token then hits[#hits + 1] = name .. " (" .. seq .. ")" end
        end
    end
    return hits
end
local mark_code, overlay_code = input:code_from_token(MARK), input:code_from_token(OVERLAY)
local key_check = {mark = {key = MARK, conflicts = bound_elsewhere(MARK)},
    overlay = {key = OVERLAY, conflicts = bound_elsewhere(OVERLAY)}}
for _, k in pairs(key_check) do
    if #k.conflicts > 0 then print("[bpdx0034] WARNING: " .. k.key .. " is also bound to: " .. table.concat(k.conflicts, "; ")) end
end

local joy_fields = {}
for _, port in pairs(machine.ioport.ports) do
    for name, f in pairs(port.fields) do
        if name:match("^P1 ") then joy_fields[#joy_fields + 1] = {name = name, field = f} end
    end
end
table.sort(joy_fields, function(a, b) return a.name < b.name end)
local function joy()
    local bits = {}
    for _, j in ipairs(joy_fields) do
        local p = j.field.port:read() & j.field.mask
        local on = (j.field.defvalue ~= p)
        if on then bits[#bits + 1] = j.name:sub(4, 4) end
    end
    return table.concat(bits)
end

-- Per-frame state -----------------------------------------------------------------------
local previous = {}
local markers, overlay_on, mark_down, overlay_down = 0, false, false, false
local hook_gap = 0
local session_start = os.date("!%Y-%m-%dT%H:%M:%SZ")

local function frame_state_events(s, j)
    local function changed(key, value, extra)
        if previous[key] ~= value then
            local f = extra or {}
            f.what = key f.from = previous[key] f.to = value
            emit("change", f)
            previous[key] = value
        end
    end
    changed("level", s.level)
    changed("maze", s.maze)
    changed("current_player", s.current_player)
    changed("frightened_mask", s.fr & 0x0F)
    changed("ram_6008", s.fr)
    changed("ram_6012", s.eyes)
    changed("phase", s.phase, {cnt = s.cnt})
    changed("joystick", j)
    for g = 0, 3 do
        local r = s.ghosts[g + 1]
        changed("g" .. g .. "_color", r.color, {ghost = g, name = NAMES[g], color_name = COLORS[r.color]})
        changed("g" .. g .. "_in_house", r.node == 0, {ghost = g, name = NAMES[g], record = r})
    end
end

-- A decision is written out once the commit code has stored its node (it can be a few
-- frames later, after Bally's turn filter), when the next decision for that ghost starts,
-- or after 600 frames.
emit_decision = function(d, why)
    d.after = ghost_record(d.ghost)
    d.commit_status = why
    emit("decision", d)
end
local function flush_pending(all)
    for g, d in pairs(pending) do
        if d.commit and d.commit.node then
            emit_decision(d, "committed") pending[g] = nil
        elseif all or frame - d.frame_made > 600 then
            emit_decision(d, all and "session ended before commit" or "no commit seen") pending[g] = nil
        end
    end
end

local function draw_overlay(s)
    local ui = machine.render.ui_container
    local mode = (s.phase & 1) == 1 and "CHASE" or "SCATTER"
    local lines = {string.format("%s phase %d  %.1fs  rev %X", mode, s.phase, s.cnt / 60, s.rev)}
    for g = 0, 3 do
        local d = last[g]
        local r = s.ghosts[g + 1]
        local t = d and d.target and string.format("(%d,%d)", d.target[1], d.target[2]) or "-"
        local extra = ""
        if NAMES[g] == "Sly" and d and d.sly_d2 then
            extra = string.format(" d2=%d %s", d.sly_d2, d.sly_d2 < 64 and "RETREAT" or "chase")
        end
        lines[#lines + 1] = string.format("%-5s %s tgt %s at (%d,%d)%s", NAMES[g], DIRS[r.dir] or "?",
            t, r.tile[1], r.tile[2], extra)
    end
    lines[#lines + 1] = string.format("Pac %s (%d,%d)", DIRS[s.player.dir] or "?", s.player.tile[1], s.player.tile[2])
    for i, text in ipairs(lines) do
        ui:draw_text(0.01, 0.01 + (i - 1) * 0.035, text, 0xffffffff, 0xc0000000)
    end
end

local function write_session(extra)
    local f = assert(io.open(dir .. "/session.json", "w"))
    local info = {prompt = "0034", build = os.getenv("BPDX_BUILD"), rom_sha256 = os.getenv("BPDX_ROM_SHA256"),
        mame = emu.app_version(), system = emu.romname(), started_utc = session_start,
        mark_key = MARK, overlay_key = OVERLAY, ghost_names = {NAMES[0], NAMES[1], NAMES[2], NAMES[3]}, key_check = key_check, taps = #keep.taps}
    for k, v in pairs(extra or {}) do info[k] = v end
    f:write(enc(info), "\n")
    f:close()
end
write_session({status = "running"})

local function by_name(t)
    local out = {}
    for g = 0, 3 do if t[g] then out[NAMES[g]] = t[g] end end
    return out
end

-- A marker: Tighe saw something odd. Snapshot goes to MAME's snapshot directory (the
-- launcher points it at the trace's snap/ folder).
function keep.mark(s)
    s = s or state()
    markers = markers + 1
    local ok, err = pcall(function() machine.video:snapshot() end)
    emit("marker", {number = markers, snapshot_requested = ok, snapshot_error = (not ok) and tostring(err) or nil,
        state = s, last_decisions = by_name(last)})
    print(string.format("[bpdx0034] marker %d at frame %d", markers, frame))
    events:flush() frames:flush()
end

function keep.overlay(on)
    overlay_on = on
    emit("overlay", {on = overlay_on})
end

keep.notifiers[#keep.notifiers + 1] = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    local s = state()
    local j = joy()
    flush_pending()
    if hook_ran then
        if hook_gap > 0 then emit("play_resumed", {after_frames = hook_gap, state = s}) end
        hook_gap = 0
    else
        if hook_gap == 0 and previous.hook_seen then emit("play_paused", {state = s}) end
        hook_gap = hook_gap + 1
    end
    if hook_ran then previous.hook_seen = true end
    frame_state_events(s, j)
    local g = s.ghosts
    frames:write(string.format("%d,%.4f,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d", frame, now(), hook_ran and 1 or 0,
        u8(0x6002), s.level, s.maze, s.current_player, s.player.dir, s.player.y, s.player.x, s.cnt, s.phase, s.rev, s.fr, s.eyes))
    for i = 1, 4 do
        frames:write(string.format(",%d,%d,%d,%d,%d", g[i].dir, g[i].node, g[i].y, g[i].x, g[i].color))
    end
    frames:write(",", j, "\n")
    hook_ran = false

    local m = input:code_pressed(mark_code)
    if m and not mark_down then keep.mark(s) end
    mark_down = m
    local o = input:code_pressed(overlay_code)
    if o and not overlay_down then keep.overlay(not overlay_on) end
    overlay_down = o
    if overlay_on then draw_overlay(s) end
    if frame % 60 == 0 then events:flush() frames:flush() end
end)

keep.notifiers[#keep.notifiers + 1] = emu.add_machine_stop_notifier(function()
    flush_pending(true)
    emit("session_end", {decisions = decisions_total, resets = resets, phase_advances = advances,
        reversals = reversals, eyes_steps = eyes_total, markers = markers, tap_fired = counts.fired,
        tap_matched = counts.matched})
    events:flush() events:close()
    frames:flush() frames:close()
    write_session({status = "closed", frames = frame, emulated_seconds = now(), decisions = decisions_total,
        markers = markers, schedule_resets = resets, ended_utc = os.date("!%Y-%m-%dT%H:%M:%SZ")})
    print("[bpdx0034] trace closed: " .. dir)
end)

emit("session_start", {build = os.getenv("BPDX_BUILD"), mame = emu.app_version(), key_check = key_check,
    taps = #keep.taps, joy_fields = #joy_fields})
events:flush()
if os.getenv("BPDX_TEST_DRIVER") then dofile(os.getenv("BPDX_TEST_DRIVER")) end  -- smoke test only
print(string.format("[bpdx0034] tracing to %s; marker %s, overlay %s (off)", dir, MARK, OVERLAY))
