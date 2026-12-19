-- Prompt 0032 timing: video IRQ handler length and ghost decision length, in CPU cycles.
-- Read-only taps. While a CPU executes, the scheduler reports that CPU's local time, so
-- tap callbacks see cycle-accurate times. IRQ: the INC $02,U at $A074 (just after entry)
-- to the STA ,U at $BBBC (just before RTI). Decision: NAMCO's first stack push to the
-- first write by the commit or turn-filter code ($6009 or a ghost record) that follows it. Output: BPDX_TIMING_OUT, one line per event.
local machine = manager.machine
local cpu = machine.devices[":videocpu"]
local ram = cpu.spaces["program"]
local clock = 3579545 / 4
-- BPDX_NAMCO_AT: NAMCO's address, or several comma-separated decision entries (look-ahead builds).
local entries = {}
for value in (os.getenv("BPDX_NAMCO_AT") or ""):gmatch("[^,]+") do entries[tonumber(value, 16)] = true end
local commits = {[0xABDD] = true, [0xAFD3] = true, [0xB3DB] = true, [0xB7BB] = true}
local out = assert(io.open(os.getenv("BPDX_TIMING_OUT"), "w"))
local irq, decision
local function now() return machine.time:as_double() * clock end
_G.bpdx_t1 = ram:install_write_tap(0x6002, 0x6002, "t1", function()
    if cpu.state["CURPC"].value == 0xA074 then irq = now() end
end)
_G.bpdx_t2 = ram:install_write_tap(0x6000, 0x6000, "t2", function()
    if cpu.state["CURPC"].value == 0xBBBC and irq then
        out:write(string.format("I %.0f\n", now() - irq)) irq = nil
    end
end)
_G.bpdx_t3 = ram:install_write_tap(0x6300, 0x63FF, "t3", function()
    if entries[cpu.state["CURPC"].value] and not decision then decision = now() end
end)
local function finish()
    if decision then out:write(string.format("D %.0f\n", now() - decision)) decision = nil end
end
_G.bpdx_t4 = ram:install_write_tap(0x6015, 0x6024, "t4", finish)
_G.bpdx_t5 = ram:install_write_tap(0x6009, 0x6009, "t5", finish)
_G.bpdx_t6 = ram:install_write_tap(0x6238, 0x623B, "t6", finish)  -- a look-ahead plan's key
dofile(os.getenv("BPDX_NEXT"))
