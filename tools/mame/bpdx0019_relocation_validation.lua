-- Prompt 0019 stock/relocated behavioral comparison.
-- Observation is read-only; only named coin, start, and joystick inputs are driven.

local output_path = assert(os.getenv("BPDX_0019_TRACE_OUT"))
local output = assert(io.open(output_path, "w"))
local cpu = assert(manager.machine.devices[":videocpu"])
local program = assert(cpu.spaces["program"])
local frame = 0

local function byte(address)
    return program:read_u8(address)
end

local function ram_hex()
    local values = {}
    for address = 0x6000, 0x603B do
        values[#values + 1] = string.format("%02X", byte(address))
    end
    return table.concat(values)
end

local function emit()
    output:write(string.format(
        "%d,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%s\n",
        frame, byte(0x6015), byte(0x6016), byte(0x6017), byte(0x6018),
        byte(0x6019), byte(0x601A), byte(0x601B), byte(0x601C),
        byte(0x601D), byte(0x601E), byte(0x601F), byte(0x6020), ram_hex()))
    -- Ghost 3 is emitted separately to keep the format call comfortably bounded.
    output:write(string.format(
        "G3,%d,%02X,%02X,%02X,%02X\n",
        frame, byte(0x6021), byte(0x6022), byte(0x6023), byte(0x6024)))
end

output:write("frame,g0_direction,g0_node,g0_y,g0_x,g1_direction,g1_node,g1_y,g1_x,g2_direction,g2_node,g2_y,g2_x,ram_6000_603b\n")

local function field(port, name)
    return assert(assert(manager.machine.ioport.ports[port]).fields[name])
end

local actions = {}
local function pulse(at, duration, port, name)
    actions[at] = actions[at] or {}
    actions[at + duration] = actions[at + duration] or {}
    actions[at][#actions[at] + 1] = {field(port, name), true}
    actions[at + duration][#actions[at + duration] + 1] = {field(port, name), false}
end

pulse(4800, 4, ":X1", "Coin 1")
pulse(4860, 4, ":X0", "1 Player Start")
pulse(4920, 100, ":JOY", "P1 Right")
pulse(5020, 100, ":JOY", "P1 Up")
pulse(5120, 100, ":JOY", "P1 Left")
pulse(5220, 100, ":JOY", "P1 Down")

emu.register_frame_done(function()
    frame = frame + 1
    for _, action in ipairs(actions[frame] or {}) do
        if action[2] then
            action[1]:set_value(1)
        else
            action[1]:clear_value()
        end
    end
    if frame >= 4870 then
        emit()
    end
    if frame == 6200 then
        output:flush()
        manager.machine:exit()
    end
end, "frame")

emu.add_machine_stop_notifier(function()
    output:flush()
    output:close()
end)
