"""Configuration format adapters and read-only compositor queries."""
import json
import re

from .common import command, config_home

OPTIONS = {
    "border": ("general:border_size", int, 0, 12),
    "innerGap": ("general:gaps_in", int, 0, 64),
    "outerGap": ("general:gaps_out", int, 0, 100),
    "rounding": ("decoration:rounding", int, 0, 48),
    "activeOpacity": ("decoration:active_opacity", float, 0.2, 1.0),
    "inactiveOpacity": ("decoration:inactive_opacity", float, 0.2, 1.0),
    "fullscreenOpacity": ("decoration:fullscreen_opacity", float, 0.2, 1.0),
    "dimInactive": ("decoration:dim_inactive", bool, None, None),
    "blur": ("decoration:blur:enabled", bool, None, None),
    "blurSize": ("decoration:blur:size", int, 1, 20),
    "blurPasses": ("decoration:blur:passes", int, 1, 8),
    "blurVibrancy": ("decoration:blur:vibrancy", float, 0.0, 1.0),
    "shadows": ("decoration:shadow:enabled", bool, None, None),
    "shadowRange": ("decoration:shadow:range", int, 0, 50),
    "shadowRenderPower": ("decoration:shadow:render_power", int, 1, 4),
    "animations": ("animations:enabled", bool, None, None),
    "layout": ("general:layout", str, ("dwindle", "master", "scrolling"), None),
    "dwindlePreserveSplit": ("dwindle:preserve_split", bool, None, None),
    "dwindleSmartSplit": ("dwindle:smart_split", bool, None, None),
    "masterMfact": ("master:mfact", float, 0.1, 0.9),
    "naturalScroll": ("input:touchpad:natural_scroll", bool, None, None),
    "tap": ("input:touchpad:tap-to-click", bool, None, None),
    "disableWhileTyping": ("input:touchpad:disable_while_typing", bool, None, None),
    "scrollFactor": ("input:touchpad:scroll_factor", float, 0.1, 5.0),
    "sensitivity": ("input:sensitivity", float, -1.0, 1.0),
    "accelProfile": ("input:accel_profile", str, ("adaptive", "flat", "custom"), None),
    "keyboardLayout": ("input:kb_layout", str, None, None),
    "keyboardVariant": ("input:kb_variant", str, None, None),
    "keyboardOptions": ("input:kb_options", str, None, None),
    "repeatRate": ("input:repeat_rate", int, 1, 200),
    "repeatDelay": ("input:repeat_delay", int, 100, 2000),
    "workspaceSwipeDistance": ("gestures:workspace_swipe_distance", int, 50, 2000),
    "workspaceSwipeInvert": ("gestures:workspace_swipe_invert", bool, None, None),
    "workspaceSwipeCancelRatio": ("gestures:workspace_swipe_cancel_ratio", float, 0.05, 0.95),
}

def lua_string(value):
    data = value.encode("utf-8")
    return '"' + "".join(
        chr(c) if 32 <= c <= 126 and c not in (34, 92) else f"\\{c:03}"
        for c in data
    ) + '"'


def entrypoint(home=None):
    folder = (home or config_home()) / "hypr"
    for suffix in ("lua", "conf"):
        path = folder / f"hyprland.{suffix}"
        if path.exists() or path.is_symlink():
            return path, suffix
    return folder / "hyprland.lua", "lua"


def query(name, *args):
    result = command("hyprctl", "-j", name, *args, timeout=4)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Hyprland did not return JSON for {name}: {result.stdout.strip()}") from error


def read_options():
    result = {}
    for name, (option, kind, _, _) in OPTIONS.items():
        try:
            data = query("getoption", option)
            fields = {bool: ("bool", "int"), int: ("int", "css", "custom"),
                      float: ("float",), str: ("str",)}
            for field in fields[kind]:
                if field in data:
                    value = data[field]
                    if kind is int and isinstance(value, str):
                        parts = value.split()
                        if len(set(parts)) != 1:
                            break
                        value = int(parts[0])
                    result[name] = kind(value)
                    break
        except (OSError, RuntimeError, ValueError, TypeError):
            continue
    return result


def verify_config(path, env):
    result = command("Hyprland", "--verify-config", "-c", path, timeout=15, env=env)
    output = result.stdout + result.stderr
    if not re.search(r"config ok|no errors|configuration.*valid", output, re.I):
        raise RuntimeError(output.strip() or "Hyprland did not confirm validation")
