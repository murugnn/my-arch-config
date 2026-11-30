-- Portable defaults derived from the live desktop measurements.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })
hl.config({
    general = { border_size = 3, gaps_in = 2, gaps_out = 6, layout = "dwindle" },
    decoration = {
        rounding = 17, active_opacity = 1.0, inactive_opacity = 0.95,
        blur = { enabled = true }, shadow = { enabled = true },
    },
    input = { kb_layout = "us", touchpad = { natural_scroll = true, disable_while_typing = true } },
})
hl.bind("SUPER + Return", hl.dsp.exec_cmd("kitty"), { description = "Open terminal" })
hl.bind("SUPER + Q", hl.dsp.window.close(), { description = "Close window" })
hl.bind("CTRL + ALT + L", hl.dsp.exec_cmd("hyprlock"), { description = "Lock screen" })
for i = 1, 9 do
    hl.bind("SUPER + " .. i, hl.dsp.focus({ workspace = tostring(i) }), { description = "Switch workspace " .. i })
    hl.bind("SUPER + SHIFT + " .. i, hl.dsp.window.move({ workspace = tostring(i) }), { description = "Move window to workspace " .. i })
end
