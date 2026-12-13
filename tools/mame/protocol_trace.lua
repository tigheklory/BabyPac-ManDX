-- Baby Pac-Man DX: trace the original MPU/Vidiot communication interfaces.
--
-- This script observes address-space traffic and optionally pulses authentic
-- MAME input fields.  It does not write to either CPU's memory or invent
-- protocol bytes.  Environment variables:
--   BPDX_TRACE_OUT  destination CSV (required)
--   BPDX_SCENARIO   idle, coin_start, left_saucer, right_saucer,
--                   energizer_1, energizer_2, energizer_3, energizer_4,
--                   return_probe, all_energizers_left_saucer, or
--                   all_energizers_right_saucer
--   BPDX_TRACE_LEVEL protocol (default) or all

local output_path = assert(os.getenv("BPDX_TRACE_OUT"), "BPDX_TRACE_OUT is required")
local scenario = os.getenv("BPDX_SCENARIO") or "idle"
local trace_level = os.getenv("BPDX_TRACE_LEVEL") or "protocol"
local output = assert(io.open(output_path, "w"))

local maincpu = assert(manager.machine.devices[":maincpu"])
local videocpu = assert(manager.machine.devices[":videocpu"])
local main_program = assert(maincpu.spaces["program"])
local video_program = assert(videocpu.spaces["program"])

local frame = 0
local sequence = 0
local taps = {}
local stopped = false
local pia = {
    u10_cra = 0,
    u10_crb = 0,
    u11_cra = 0,
    u11_crb = 0,
    u11_a = 0xff,
    u7_cra = 0,
    u7_crb = 0,
    last_mpu_to_vid = nil,
    last_vid_to_mpu_read = nil,
    last_vid_to_mpu_write = nil,
    last_vid_status = nil,
    last_u7_status = nil
}
local seen_configuration = {}

local function first_configuration(key)
    if seen_configuration[key] then
        return false
    end
    seen_configuration[key] = true
    return true
end

local function csv(value)
    local text = tostring(value or "")
    if text:find('[,\"\r\n]') then
        return '"' .. text:gsub('"', '""') .. '"'
    end
    return text
end

local function emit(kind, cpu, pc, access, address, data, mask, detail)
    sequence = sequence + 1
    local values = {
        sequence,
        frame,
        kind,
        cpu,
        pc,
        access,
        address,
        data,
        mask,
        scenario,
        detail
    }
    for index, value in ipairs(values) do
        values[index] = csv(value)
    end
    output:write(table.concat(values, ","), "\n")
end

local function pc_of(device)
    local pc = device.state["PC"]
    if pc then
        return string.format("%04X", pc.value)
    end
    return ""
end

local function add_tap(space, device, cpu_name, access, first, last, name)
    local callback = function(offset, data, mask)
        local detail = name

        if trace_level ~= "all" and cpu_name == "maincpu" then
            local record = false
            if access == "write" and offset == 0x0089 then
                pia.u10_cra = data
                detail = "u10_control_a"
                record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
            elseif access == "write" and offset == 0x008b then
                pia.u10_crb = data
                detail = "u10_control_b"
                record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
            elseif access == "write" and offset == 0x0091 then
                pia.u11_cra = data
                detail = "u11_control_a"
                record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
            elseif access == "write" and offset == 0x0093 then
                pia.u11_crb = data
                detail = "u11_control_b"
                record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
            elseif access == "write" and offset == 0x0090 then
                if (pia.u11_cra & 0x04) ~= 0 then
                    record = (data & 0x06) ~= (pia.u11_a & 0x06)
                    pia.u11_a = data
                    detail = "u11_port_a_handshake_lines"
                else
                    record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
                    detail = "u11_ddr_a"
                end
            elseif access == "write" and offset == 0x0088 then
                if (pia.u10_cra & 0x04) ~= 0 and (pia.u11_a & 0x04) == 0 then
                    record = data ~= pia.last_mpu_to_vid
                    pia.last_mpu_to_vid = data
                    detail = string.format("mpu_to_vid_raw=%02X;mame_latch=%02X", data, data ~ 0x0f)
                elseif (pia.u10_cra & 0x04) == 0 then
                    record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
                    detail = "u10_ddr_a"
                end
            elseif access == "read" and offset == 0x008a and (pia.u10_crb & 0x04) ~= 0 then
                if (pia.u11_a & 0x02) == 0 then
                    record = data ~= pia.last_vid_to_mpu_read
                    pia.last_vid_to_mpu_read = data
                    detail = "vid_to_mpu_data"
                elseif (pia.u11_a & 0x08) == 0 then
                    record = data ~= pia.last_vid_status
                    pia.last_vid_status = data
                    detail = "vid_to_mpu_status_low2"
                end
            elseif access == "write" and (offset == 0x008a or offset == 0x0092) then
                record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
                detail = name .. "_port_or_ddr_b"
            end
            if not record then
                return
            end
        elseif trace_level ~= "all" and cpu_name == "videocpu" and name == "mpu_latch" then
            local record = false
            if access == "read" then
                record = data ~= pia.last_mpu_to_vid_read
                pia.last_mpu_to_vid_read = data
                detail = "mpu_to_vid_latch_read"
            else
                record = data ~= pia.last_vid_to_mpu_write
                pia.last_vid_to_mpu_write = data
                detail = "vid_to_mpu_latch_write"
            end
            if not record then
                return
            end
        elseif trace_level ~= "all" and cpu_name == "videocpu" and name == "u7_pia" then
            local register = offset & 0x03
            local record = false
            if access == "write" and register == 1 then
                pia.u7_cra = data
                detail = "u7_control_a"
                record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
            elseif access == "write" and register == 3 then
                pia.u7_crb = data
                detail = "u7_control_b"
                record = first_configuration(string.format("%s:%04X:%02X:%s", access, offset, data, pc_of(device)))
            elseif register == 0 then
                record = (data & 0x03) ~= pia.last_u7_status
                pia.last_u7_status = data & 0x03
                detail = access == "write" and "u7_port_a_status" or "u7_port_a_read"
            end
            if not record then
                return
            end
        end

        emit(
            "bus",
            cpu_name,
            pc_of(device),
            access,
            string.format("%04X", offset),
            string.format("%02X", data),
            string.format("%02X", mask),
            detail
        )
        -- No return value: this is an observing tap, not a data modifier.
    end

    local tap_name = "bpdx_" .. cpu_name .. "_" .. access .. "_" .. name
    if access == "read" then
        taps[#taps + 1] = space:install_read_tap(first, last, tap_name, callback)
    else
        taps[#taps + 1] = space:install_write_tap(first, last, tap_name, callback)
    end
end

local function field(port_tag, field_name)
    local port = assert(manager.machine.ioport.ports[port_tag], "missing port " .. port_tag)
    return assert(port.fields[field_name], "missing field " .. field_name)
end

local actions = {}

local function schedule_pulse(at_frame, duration, port_tag, field_name, label)
    actions[at_frame] = actions[at_frame] or {}
    actions[at_frame + duration] = actions[at_frame + duration] or {}
    actions[at_frame][#actions[at_frame] + 1] = {
        active = true,
        field = field(port_tag, field_name),
        port = port_tag,
        name = field_name,
        label = label
    }
    actions[at_frame + duration][#actions[at_frame + duration] + 1] = {
        active = false,
        field = field(port_tag, field_name),
        port = port_tag,
        name = field_name,
        label = label
    }
end

local function add_coin_and_start()
    -- The original Vidiot executes its full power-on self-test first.  On the
    -- set-1 ROMs under MAME 0.276, normal attract mode begins near frame 4500.
    schedule_pulse(4800, 4, ":X1", "Coin 1", "coin_1")
    schedule_pulse(4860, 4, ":X0", "1 Player Start", "start_1_player")
end

local switch_scenarios = {
    left_saucer = {":X3", "L. Maze Saucer", "left_saucer"},
    right_saucer = {":X3", "R. Maze Saucer", "right_saucer"},
    energizer_1 = {":X2", "R. Top Loop Lane", "energizer_1"},
    energizer_2 = {":X2", "L. Inside Outlane", "energizer_2"},
    energizer_3 = {":X2", "R. Inside Outlane", "energizer_3"},
    energizer_4 = {":X2", "L. Top Loop Lane", "energizer_4"}
}

if scenario == "coin_start" then
    add_coin_and_start()
elseif switch_scenarios[scenario] then
    add_coin_and_start()
    schedule_pulse(5040, 5, ":X0", "Rebounds", "start_pinball_motion")
    local item = switch_scenarios[scenario]
    schedule_pulse(5160, 5, item[1], item[2], item[3])
elseif scenario == "return_probe" then
    add_coin_and_start()
    schedule_pulse(5040, 5, ":X0", "Rebounds", "start_pinball_motion")
    schedule_pulse(5160, 5, ":X3", "Outhole", "outhole")
elseif scenario == "all_energizers_left_saucer" or scenario == "all_energizers_right_saucer" then
    add_coin_and_start()
    schedule_pulse(5040, 5, ":X0", "Rebounds", "start_pinball_motion")
    schedule_pulse(5160, 5, ":X2", "L. Inside Outlane", "energizer_2")
    schedule_pulse(5220, 5, ":X2", "R. Inside Outlane", "energizer_3")
    schedule_pulse(5280, 5, ":X2", "R. Top Loop Lane", "energizer_1")
    schedule_pulse(5340, 5, ":X2", "L. Top Loop Lane", "energizer_4")
    schedule_pulse(5400, 5, ":X2", "R. Top Loop Lane", "energizer_1_retry")
    schedule_pulse(5460, 5, ":X2", "L. Top Loop Lane", "energizer_4_retry")
    local saucer = scenario == "all_energizers_left_saucer" and "L. Maze Saucer" or "R. Maze Saucer"
    schedule_pulse(5520, 5, ":X3", saucer, "return_saucer")
elseif scenario ~= "idle" then
    error("unsupported BPDX_SCENARIO: " .. scenario)
end

output:write("sequence,frame,kind,cpu,pc,access,address,data,mask,scenario,detail\n")
emit("metadata", "", "", "", "", "", "", "MAME system=" .. manager.machine.system.name)

local function install_taps()
    for _, tap in ipairs(taps) do
        pcall(function() tap:remove() end)
    end
    taps = {}
    -- MPU: U10 and U11 PIAs.  Vidiot: the MPU latch window and PIA U7.
    for _, spec in ipairs({
        {main_program, maincpu, "maincpu", 0x0088, 0x008b, "u10_pia"},
        {main_program, maincpu, "maincpu", 0x0090, 0x0093, "u11_pia"},
        {video_program, videocpu, "videocpu", 0x0000, 0x1fff, "mpu_latch"},
        {video_program, videocpu, "videocpu", 0x2000, 0x2fff, "u7_pia"}
    }) do
        add_tap(spec[1], spec[2], spec[3], "read", spec[4], spec[5], spec[6])
        add_tap(spec[1], spec[2], spec[3], "write", spec[4], spec[5], spec[6])
    end
end

install_taps()

emu.add_machine_reset_notifier(function()
    install_taps()
    emit("reset", "", "", "", "", "", "", "address taps reinstalled")
end)

emu.register_frame_done(function()
    frame = frame + 1
    if frame % 60 == 0 then
        emit("heartbeat", "maincpu", pc_of(maincpu), "", "", "", "", "periodic_pc")
        emit("heartbeat", "videocpu", pc_of(videocpu), "", "", "", "", "periodic_pc")
    end
    for _, action in ipairs(actions[frame] or {}) do
        if action.active then
            action.field:set_value(1)
            emit("input", "", "", "press", action.port, "1", "", action.label .. ":" .. action.name)
        else
            action.field:clear_value()
            emit("input", "", "", "release", action.port, "0", "", action.label .. ":" .. action.name)
        end
    end
end, "frame")

emu.add_machine_stop_notifier(function()
    if not stopped then
        stopped = true
        emit("metadata", "", "", "", "", "", "", "capture_stop")
        output:flush()
        output:close()
    end
end)
