-- Included only for an opted-in session. Opening and closing an existing
-- empty runtime file produces IN_CLOSE_WRITE without writing any bytes.
do
  local runtime = os.getenv("XDG_RUNTIME_DIR")
  local path = runtime and (runtime .. "/afterburn-typing")
  local enabled = path and io.open(path, "r")
  if enabled then
    enabled:close()
    local last
    hl.on("input.keyboard.key", function(_, time_ms, state)
      if state ~= 1 then return end
      if last and time_ms >= last and time_ms - last < 120 then return end
      last = time_ms
      local pulse = io.open(path, "r+")
      if pulse then pulse:close() end
    end)
    os.remove(path .. ".pending")
  end
end
