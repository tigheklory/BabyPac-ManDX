-- Prompt 0032: original Pac-Man (puckman) capture for checking tools/ai/namco_reference.py.
-- Inputs only: coin, start and random joystick moves. RAM $4C00-$4FFF every frame to
-- OUT/ram.bin; video and color RAM once, 60 frames into play, to OUT/vram.bin.
local m=manager.machine
local s=m.devices[":maincpu"].spaces["program"]
local out=assert(io.open(os.getenv("OUT").."/ram.bin","wb"))
local frames=tonumber(os.getenv("FRAMES"))
local seed=tonumber(os.getenv("SEED") or "1")
local function field(name) for _,p in pairs(m.ioport.ports) do if p.fields[name] then return p.fields[name] end end end
local coin,start=field("Coin 1"),field("1 Player Start")
local dirs={field("P1 Up"),field("P1 Down"),field("P1 Left"),field("P1 Right")}
local tick,cur,vdone,playing=0,nil,false,nil
math.randomseed(seed)
emu.register_frame_done(function()
  tick=tick+1
  if tick==700 then coin:set_value(1) elseif tick==706 then coin:clear_value() end
  if tick==800 then start:set_value(1) elseif tick==806 then start:clear_value() end
  if tick>400 and tick%math.random(20,90)==0 then
    if cur then cur:clear_value() end
    cur=dirs[math.random(1,4)] cur:set_value(1)
  end
  local t={}
  for a=0x4C00,0x4FFF do t[#t+1]=string.char(s:read_u8(a)) end
  out:write(table.concat(t))
  playing=(s:read_u8(0x4E00)==3 and s:read_u8(0x4E04)==3) and (playing or 0)+1 or nil
  if not vdone and playing==60 then
    vdone=true
    local v={} for a=0x4000,0x47FF do v[#v+1]=string.char(s:read_u8(a)) end
    local f=io.open(os.getenv("OUT").."/vram.bin","wb") f:write(table.concat(v)) f:close()
  end
  if tick==frames then out:close() m:exit() end
end,"frame")
