-- Bounded Prompt 0013/0014 observation of original ghost-targeting state.
-- Reads Vidiot RAM; only authentic named coin, start and joystick inputs are driven.

local output_path = assert(os.getenv("BPDX_TARGET_TRACE_OUT"))
local output = assert(io.open(output_path, "w"))
local cpu = assert(manager.machine.devices[":videocpu"])
local program = assert(cpu.spaces["program"])
local frame = 0

local function pc()
    return cpu.state["PC"] and cpu.state["PC"].value or 0
end

local function byte(address)
    return program:read_u8(address)
end

local function emit()
    output:write(string.format(
        "%d,%04X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X,%02X\n",
        frame, pc(), byte(0x6006), byte(0x6007), byte(0x600f), byte(0x6010),
        byte(0x6011), byte(0x6012), byte(0x6031), byte(0x6039),
        byte(0x6015), byte(0x6019), byte(0x601d), byte(0x6021),
        byte(0x6016), byte(0x601a), byte(0x601e), byte(0x6022)))
end

output:write("frame,pc,reference_y,reference_x,route_set,preference,pattern,mode_flags,lcg,phase,g0_direction,g1_direction,g2_direction,g3_direction,g0_node,g1_node,g2_node,g3_node\n")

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
