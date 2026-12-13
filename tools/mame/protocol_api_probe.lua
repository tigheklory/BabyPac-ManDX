-- Baby Pac-Man DX: report the MAME Lua objects required by protocol tracing.
-- This script is read-only; use MAME's -seconds_to_run option to end the probe.

local function sorted_keys(value)
    local keys = {}
    for key, _ in pairs(value) do
        keys[#keys + 1] = key
    end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    return keys
end

local output_path = os.getenv("BPDX_PROBE_OUT") or "/tmp/bpdx_mame_api_probe.tsv"
local output = assert(io.open(output_path, "w"))

local function emit(...)
    local values = {...}
    for index, value in ipairs(values) do
        values[index] = tostring(value)
    end
    output:write(table.concat(values, "\t"), "\n")
end

local function probe()
    emit("BPDX_API_PROBE_BEGIN")
    for _, tag in ipairs(sorted_keys(manager.machine.devices)) do
        local device = manager.machine.devices[tag]
        emit("DEVICE", tag, device.name or "")
        if tag == ":maincpu" or tag == ":videocpu" then
            for _, state_name in ipairs(sorted_keys(device.state)) do
                emit("STATE", tag, state_name)
            end
            for _, space_name in ipairs(sorted_keys(device.spaces)) do
                emit("SPACE", tag, space_name)
            end
        end
    end

    for _, tag in ipairs(sorted_keys(manager.machine.ioport.ports)) do
        local port = manager.machine.ioport.ports[tag]
        emit("PORT", tag, string.format("%02X", port:read()))
        for _, name in ipairs(sorted_keys(port.fields)) do
            local field = port.fields[name]
            emit("FIELD", tag, name, string.format("%02X", field.mask))
        end
    end
    emit("BPDX_API_PROBE_END")
    output:flush()
end

-- Autoboot scripts in MAME 0.276 run after the machine object is available.
probe()

emu.add_machine_stop_notifier(function()
    output:close()
end)
