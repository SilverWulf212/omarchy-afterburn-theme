-- Afterburn: three-stop gradient on the focused window, plus a soft glow in the theme accent.
local active_border_color = { colors = { "rgba(f59145ee)", "rgba(ff5a1fee)", "rgba(ffc48aee)" }, angle = 45 }
local inactive_border_color = "rgba(2b2a28aa)"

hl.config({
  general = {
    col = {
      active_border = active_border_color,
      inactive_border = inactive_border_color,
    },
  },

  group = {
    col = {
      border_active = active_border_color,
      border_inactive = inactive_border_color,
    },
  },

  decoration = {
    shadow = {
      enabled = true,
      range = 14,
      render_power = 3,
      color = "rgba(f5914555)",
      color_inactive = "rgba(00000066)",
    },
  },
})

-- Subtle border turn: Hyprland's speed is deciseconds per loop (100 = 10 s).
hl.animation({ leaf = "borderangle", enabled = true, speed = 100, bezier = "linear", style = "loop" })
