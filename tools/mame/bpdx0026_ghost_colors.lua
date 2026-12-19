-- Prompt 0026 sprite-color capture and autonomous player.
-- Game RAM and VRAM are only read. The player acts solely through named cabinet
-- inputs: coin, start, joystick and playfield switches. No address is written.
-- Environment: BPDX_CAPTURE_DIR, BPDX_FRAMES, optional BPDX_INPUTS (replay file),
-- optional BPDX_SHOTS (snapshot interval during frames listed in BPDX_SHOT_FROM/TO).

local directory = assert(os.getenv("BPDX_CAPTURE_DIR"))
local last_frame = tonumber(assert(os.getenv("BPDX_FRAMES")))
local replay = os.getenv("BPDX_INPUTS")
local machine = manager.machine
local cpu = assert(machine.devices[":videocpu"])
local ram = cpu.spaces["program"]
local vram = assert(machine.devices[":crtc"]).spaces["vram"]
local screen = assert(machine.screens[":screen"])
local frame = 0

local function open(name) return assert(io.open(directory .. "/" .. name, "wb")) end
local writes, states, inputs = open("sat_color_writes.csv"), open("states.bin"), open("inputs.txt")
local notes, pixels = open("notes.txt"), open("pixels.bin")
local video_ram, pia = open("vram.bin"), open("pia.bin")
writes:write("frame,writer,address,value\n")

-- The shared accessor $BC66 performs most writes, so record its caller instead.
_G.bpdx_tap = vram:install_write_tap(0x1B00, 0x1B7F, "sat", function(offset, data)
    if offset & 3 ~= 3 then return end
    local pc = cpu.state["CURPC"].value
    if pc >= 0xBC66 and pc <= 0xBC6E then
        pc = (ram:read_u16(cpu.state["S"].value) - 3) & 0xFFFF
    end
    writes:write(string.format("%d,%04X,%04X,%02X\n", frame, pc, offset, data))
end)

_G.bpdx_pia = ram:install_write_tap(0x2000, 0x2003, "u7", function(offset, data)
    pia:write(string.pack("<I4BB", frame, offset & 3, data & 0xFF))
end)

local function field(port, name)
    return assert(assert(machine.ioport.ports[port]).fields[name], name)
end
local controls = {
    coin = field(":X1", "Coin 1"), start = field(":X0", "1 Player Start"),
    R = field(":JOY", "P1 Right"), L = field(":JOY", "P1 Left"),
    D = field(":JOY", "P1 Down"), U = field(":JOY", "P1 Up"),
    d1 = field(":X3", "#1 Drop Target (L.)"), d2 = field(":X3", "#2 Drop Target"),
    d3 = field(":X3", "#3 Drop Target"), d4 = field(":X3", "#4 Drop Target"),
    d5 = field(":X3", "#5 Drop Target (R.)"),
    ltop = field(":X2", "L. Top Loop Lane"), rtop = field(":X2", "R. Top Loop Lane"),
    lin = field(":X2", "L. Inside Outlane"), rin = field(":X2", "R. Inside Outlane"),
    rebound = field(":X0", "Rebounds"), outhole = field(":X3", "Outhole"), flip = field(":X0", "Right Flipper EOS"),
}
local held = {}
local function set(name, down)
    if (held[name] or false) == down then return end
    held[name] = down
    if down then controls[name]:set_value(1) else controls[name]:clear_value() end
    inputs:write(string.format("%d %s %d\n", frame, name, down and 1 or 0))
end

local script = {}
if replay then
    for line in io.lines(replay) do
        local at, name, down = line:match("(%d+) (%w+) (%d)")
        at = tonumber(at)
        script[at] = script[at] or {}
        table.insert(script[at], {name, down == "1"})
    end
end

local function u8(offset) return ram:read_u8(0x6000 + offset) end
local stick = {[0x10] = "R", [0x20] = "L", [0x40] = "D", [0x80] = "U"}
local function steer(direction)
    for mask, name in pairs(stick) do if mask ~= direction then set(name, false) end end
    if direction then set(stick[direction], true) end
end

-- Maze graph from the original ten-byte records. A state is (node, end heading to):
-- end 0 is the low coordinate bound and end 1 the high one.
local maze, maze_pointer
local route_offset = {[0x80] = 0, [0x40] = 1, [0x10] = 2, [0x20] = 3}
local toward_high = {[0x40] = 1, [0x20] = 1, [0x80] = 0, [0x10] = 0}
local function load_maze()
    local pointer = ram:read_u16(0x603C)
    if pointer == maze_pointer then return end
    maze_pointer, maze = pointer, {next = {}, low = {}, high = {}, cross = {}, dots = {}}
    local base = ram:read_u16(pointer)
    for node = 0, 0x56 do
        local record = base + node * 10
        maze.low[node], maze.high[node] = ram:read_u8(record), ram:read_u8(record + 1)
        for ending = 0, 1 do
            local choices = {}
            for mask, offset in pairs(route_offset) do
                local target = ram:read_u8(record + 2 + ending * 4 + offset)
                if target ~= 0 then choices[mask] = target end
            end
            maze.next[node * 2 + ending] = choices
        end
    end
    for node = 0, 0x56 do
        for ending = 0, 1 do
            for mask, target in pairs(maze.next[node * 2 + ending]) do
                if (node <= 0x2A) ~= (target <= 0x2A) then
                    maze.cross[target] = ending == 0 and maze.low[node] or maze.high[node]
                end
            end
        end
    end
end
local function length(node) return math.max(2, maze.high[node] - maze.low[node]) end

local function distances(node, coordinate, heading, reversible)
    local cost, first, queue, via = {}, {}, {}, {}
    local function push(state, value, direction, from)
        if not cost[state] or value < cost[state] then
            cost[state], first[state], via[state] = value, direction, from
            queue[#queue + 1] = state
        end
    end
    local xaxis = node <= 0x2A
    local low, high = node * 2, node * 2 + 1
    if heading == 0 or reversible then
        push(low, math.max(0, coordinate - maze.low[node]), xaxis and 0x80 or 0x10)
    end
    if heading == 1 or reversible then
        push(high, math.max(0, maze.high[node] - coordinate), xaxis and 0x40 or 0x20)
    end
    while #queue > 0 do
        local best = 1
        for index = 2, #queue do if cost[queue[index]] < cost[queue[best]] then best = index end end
        local state = table.remove(queue, best)
        for mask, target in pairs(maze.next[state]) do
            if target <= 0x56 and target ~= state >> 1 then
                push(target * 2 + toward_high[mask], cost[state] + length(target),
                     first[state], state)
            end
        end
    end
    return cost, first, via
end

local function coordinate(node, y, x) return node <= 0x2A and x or y end
local ghost_base = {0x15, 0x19, 0x1D, 0x21}
-- Positions tested by the player code at $A9C2-$AA02: {Y, X} for each $6042 bit.
local energizers = {[0x80] = {0xB0, 0x4C}, [0x40] = {0xB0, 0xBC},
                    [0x20] = {0x00, 0xBC}, [0x10] = {0x00, 0x4C}}

-- Remaining dots on each node, read with the game's own $BF80 test: the VRAM bit
-- $2000 + row/column of pixel (Y + 7, X + 8).
local function remaining_dots(node)
    local found, cross = {}, maze.cross[node]
    if not cross then return found end
    for along = maze.low[node], maze.high[node] do
        local row = (node <= 0x2A and cross or along) + 7
        local column = (node <= 0x2A and along or cross) + 8
        if row < 0x100 and column < 0x100 then
            local address = 0x2000 + ((row >> 3) << 8) + (column & 0xF8) + (row & 7)
            if vram:read_u8(address & 0x3FFF) & (0x80 >> (column & 7)) ~= 0 then
                found[#found + 1] = along
            end
        end
    end
    return found
end
local dots, dots_age = {}, 0

local function play()
    load_maze()
    local node, y, x = u8(5), u8(6), u8(7)
    if node > 0x56 then return end
    local here = coordinate(node, y, x)
    dots_age = dots_age - 1
    if dots_age <= 0 then
        dots_age = 6
        for target = 0, 0x56 do dots[target] = remaining_dots(target) end
    end
    local moving = u8(3)
    local cost, first, via = distances(node, here, nil, true)

    local fright, danger, prey = u8(8) & 0x0F, {}, {}
    for index, base in ipairs(ghost_base) do
        local gnode, gy, gx = u8(base + 1), u8(base + 2), u8(base + 3)
        local bit, mode = 8 >> (index - 1), u8(0x12)
        if gnode <= 0x56 then
            if fright & bit ~= 0 then
                if mode & (0x11 << (index - 1)) == 0 then prey[#prey + 1] = {gnode, gy, gx} end
            elseif mode & (0x11 << (index - 1)) == 0 then
                for state, value in pairs((distances(gnode, coordinate(gnode, gy, gx), nil, true))) do
                    danger[state] = math.min(danger[state] or 9999, value)
                end
            end
        end
    end
    local function safe(state)
        while state do
            if cost[state] + 10 >= (danger[state] or 9999) then return false end
            state = via[state]
        end
        return true
    end
    local goal_value, goal = 99999, nil
    local function offer(state, value)
        if value < goal_value and cost[state] and safe(state) then goal_value, goal = value, state end
    end
    local escape = u8(0x2C) & 0x03
    if #prey > 0 and u8(0x0C) > 24 then
        for _, ghost in ipairs(prey) do
            for ending = 0, 1 do
                local state = ghost[1] * 2 + ending
                if cost[state] then offer(state, cost[state]) end
            end
            if ghost[1] == node then
                local there = coordinate(node, ghost[2], ghost[3])
                offer(node * 2 + (there > here and 1 or 0), 0)
            end
        end
    elseif #prey == 0 and _G.want_fruit and u8(0x2A) & 0x08 ~= 0 then
        -- Optional (BPDX_FRUIT): while the fruit is showing ($602A bit 3), go for it. Its {Y, X}
        -- is the maze record's word at +$1E, which $AA06-$AA0C compares with Baby's ($6006).
        local at = ram:read_u16(ram:read_u16(0x603C) + 0x1E)
        local fy, fx = at >> 8, at & 0xFF
        for target = 0, 0x56 do
            if target ~= 1 and target ~= 2 and target ~= 0x2B and target ~= 0x2C and maze.cross[target] then
                local cross, along = (target <= 0x2A) and fy or fx, (target <= 0x2A) and fx or fy
                if maze.cross[target] == cross and maze.low[target] <= along and maze.high[target] >= along then
                    if target == node then
                        if along ~= here then offer(node * 2 + (along > here and 1 or 0), 0) end
                    else
                        offer(target * 2, cost[target * 2] or 9999)
                        offer(target * 2 + 1, cost[target * 2 + 1] or 9999)
                    end
                end
            end
        end
    elseif #prey == 0 and u8(0x42) & 0xF0 ~= 0 then
        for bit, spot in pairs(energizers) do
            if u8(0x42) & bit ~= 0 then
                for target = 0, 0x2A do
                    if maze.cross[target] == spot[1] and maze.low[target] < spot[2]
                        and maze.high[target] > spot[2] then
                        if target == node then
                            offer(node * 2 + (spot[2] > here and 1 or 0), 0)
                        else
                            offer(target * 2, cost[target * 2] or 9999)
                            offer(target * 2 + 1, cost[target * 2 + 1] or 9999)
                        end
                    end
                end
            end
        end
    elseif escape ~= 0 and u8(0x42) & 0xF0 == 0 and _G.want_pinball then
        -- The player enters the escape lanes (nodes 1/2) from special cases at
        -- $A7AD/$A7D1: node $2D at Y=$2A or node $2E at Y=$86, with Down requested.
        if node == 1 or node == 2 then steer(0x40); return end
        for lane, spot in pairs({[0x2D] = 0x2A, [0x2E] = 0x86}) do
            if node == lane then
                if y == spot or (y < spot) == (moving == 0x20) then steer(0x40)
                else steer(y < spot and 0x20 or 0x10) end
                return
            end
            offer(lane * 2, cost[lane * 2] or 9999)
            offer(lane * 2 + 1, cost[lane * 2 + 1] or 9999)
        end
    end
    if not goal then
        for target = 0, 0x56 do
            if target ~= 1 and target ~= 2 and cost[target * 2] then
                if target ~= 0x2B and target ~= 0x2C then
                    local low, high = maze.low[target], maze.high[target]
                    for _, spot in ipairs(dots[target]) do
                        if target == node then
                            if spot ~= here then
                                offer(node * 2 + (spot > here and 1 or 0), math.abs(spot - here))
                            end
                        else
                            offer(target * 2 + 1, cost[target * 2 + 1] - (high - spot))
                            offer(target * 2, cost[target * 2] - (spot - low))
                        end
                    end
                end
            end
        end
    end
    if not goal then
        local best = -9999
        for state, value in pairs(cost) do
            local margin = (danger[state] or 500) - value
            local path, state_ok = via[state], true
            while path do
                if cost[path] >= (danger[path] or 9999) then state_ok = false end
                path = via[path]
            end
            if state_ok and margin > best and state ~= 3 and state ~= 5 then best, goal = margin, state end
        end
    end
    if not goal then return end
    -- The first move is either along the node or, at its end, into the next one.
    local path = goal
    while via[path] do
        if via[via[path]] == nil then break end
        path = via[path]
    end
    local start = via[path] or path
    local direction = first[start]
    if via[path] and cost[start] <= 6 then
        for mask, target in pairs(maze.next[start]) do
            if target * 2 + toward_high[mask] == path then direction = mask end
        end
    end
    steer(direction)
end

_G.want_pinball = true
_G.want_fruit = os.getenv("BPDX_FRUIT") ~= nil  -- optional: go for the fruit while it shows
local last_status, pin_frames, sequence = nil, 0, {"d1","d2","d3","d4","d5","ltop","rtop","lin","rin"}
local function status(text)
    if text ~= last_status then notes:write(frame, " ", text, "\n"); last_status = text end
end

local idle = 0
local function drive()
    idle = u8(0x2A) & 0x40 ~= 0 and 0 or idle + 1
    if frame > 3000 and idle >= 4000 then  -- game over: buy another game
        if idle == 4000 then set("coin", true) elseif idle == 4006 then set("coin", false)
        elseif idle == 4060 then set("start", true)
        elseif idle == 4066 then set("start", false); idle = 0; pin_frames = 0 end
        return
    end
    if frame == 900 or frame == 960 then set("coin", true) end
    if frame == 905 or frame == 965 then set("coin", false) end
    if frame == 1000 then set("start", true) elseif frame == 1005 then set("start", false) end
    if frame < 1010 then return end
    local mode = u8(0x2A)
    status(string.format("mode=%02X level=%02X energizers=%02X fright=%02X eyes=%02X doors=%02X",
        mode, u8(0x39), u8(0x42), u8(8), u8(0x12), u8(0x2C)))
    if mode & 0xE3 == 0 then
        pin_frames = pin_frames + 1
        steer(nil)
        local slot = pin_frames // 20
        local name = sequence[slot % #sequence + 1]
        if pin_frames < 400 then
            set("flip", pin_frames % 100 >= 50)
        elseif pin_frames < 2200 then
            set("flip", false)
            for _, other in ipairs(sequence) do if other ~= name then set(other, false) end end
            set(name, pin_frames % 20 < 8)
        elseif pin_frames % 300 < 30 then
            for _, other in ipairs(sequence) do set(other, false) end
            set("outhole", true)
        else
            set("outhole", false)
        end
    else
        if pin_frames > 0 then
            for _, other in ipairs(sequence) do set(other, false) end
            set("outhole", false); set("flip", false)
        end
        pin_frames = 0
        if mode & 0x40 ~= 0 then play() else steer(nil) end
    end
end

local shot_every = tonumber(os.getenv("BPDX_SHOTS") or "0")
local shot_from = tonumber(os.getenv("BPDX_SHOT_FROM") or "0")
local shot_to = tonumber(os.getenv("BPDX_SHOT_TO") or "0")
emu.register_frame_done(function()
    frame = frame + 1
    if replay then
        for _, action in ipairs(script[frame] or {}) do set(action[1], action[2]) end
    else
        local ok, message = pcall(drive)
        if not ok then notes:write(frame, " ERROR ", tostring(message), "\n") end
    end
    -- Per-frame evidence: all 0x400 RAM bytes, then the first 0x28 sprite attributes.
    local bytes = {}
    for offset = 0, 0x3FF do bytes[#bytes + 1] = string.char(u8(offset)) end
    for offset = 0, 0x27 do bytes[#bytes + 1] = string.char(vram:read_u8(0x1B00 + offset)) end
    states:write(table.concat(bytes))
    if shot_every > 0 and frame >= shot_from and frame <= shot_to and frame % shot_every == 0 then
        pixels:write(string.pack("<I4", frame), (screen:pixels()))
    end
    if frame % 300 == 0 then  -- complete VRAM sample
        local dump = {}
        for address = 0, 0x3FFF do dump[#dump + 1] = string.char(vram:read_u8(address)) end
        video_ram:write(table.concat(dump))
    end
    if frame == last_frame then machine:exit() end
end, "frame")

_G.bpdx_stop = emu.add_machine_stop_notifier(function()
    for _, file in ipairs({writes, states, inputs, notes, pixels, video_ram, pia}) do file:close() end
end)
