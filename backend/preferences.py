"""Validate desktop preferences and commit persistent and live changes together."""
import json
import re
import subprocess
from copy import deepcopy

from . import bindings, hypr, styles
from .common import ROOT, locked, project_config, read_json, state_home
from .transaction import image, rollback, transact

DEFAULT = {
    "style": "classic",
    "themes": {"classic": "graphite", "nothing": "nothing", "custom": "graphite"},
    "customThemes": {},
    "presets": {},
    "components": dict(styles.STYLES["classic"]),
    "reducedMotion": False,
    "barEdge": "left",
    "barSize": 46,
    "glyphEnabled": True,
    "rofiTheme": "KooL_style-2-Dark",
    "dockApps": ["kitty.desktop"],
    "dnd": False,
    "nothingWidgets": ["weather", "calendar", "cpu", "player", "buds", "system"],
    "nothingGrid": True,
    "nothingOrb": True,
    "nothingManageHypr": False,
    "options": {},
    "curves": {},
    "motion": {},
    "bindings": [],
    "unbinds": [],
    "windowRules": [],
    "workspaceRules": [],
    "gestures": [],
    "monitors": [],
    "startupApps": [],
    "defaultApps": {"terminal": "", "browser": "", "fileManager": "", "editor": "", "visual": ""},
    "appearance": {
        "gtkTheme": "", "iconTheme": "", "cursorTheme": "",
        "cursorSize": 24, "fontSans": "", "fontMono": "", "colorScheme": "",
    },
}
PALETTE = ("background", "surface", "foreground", "muted", "accent")
NOTHING_WIDGET_IDS = (
    "weather", "calendar", "cpu", "ram", "gpu", "disk",
    "battery", "buds", "player", "system", "cat", "cava", "photo",
)
GESTURE_DIRECTIONS = ("horizontal", "vertical", "left", "right", "up", "down", "swipe", "pinch")


def json_image(value):
    return image((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def theme_catalog(prefs):
    return {**read_json(ROOT / "themes/builtin.json"), **prefs["customThemes"]}


def path():
    return project_config() / "preferences.json"


def history_path():
    return state_home() / "settings-history.json"


def check_palette(value):
    if not isinstance(value, dict) or set(value) != {*PALETTE, "label"}:
        raise ValueError("A theme needs a label and five #RRGGBB colors")
    if not isinstance(value["label"], str) or not value["label"].strip() or len(value["label"]) > 60:
        raise ValueError("Invalid theme label")
    if any(not isinstance(value[key], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value[key]) for key in PALETTE):
        raise ValueError("Theme colors must be #RRGGBB values")
    return value


def check_components(parts):
    if not isinstance(parts, dict) or not set(styles.CAPABILITIES).issubset(parts):
        raise ValueError("Every component needs a provider")
    normalized = {}
    for component, choices in styles.CAPABILITIES.items():
        val = parts[component]
        if val not in choices:
            raise ValueError(f"Invalid provider for {component}")
        normalized[component] = val
    if normalized["dock"] != "off" and normalized["launcher"] == "off":
        raise ValueError("The dock needs a launcher provider")
    return normalized


def _validate_id(value, label):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,50}", value):
        raise ValueError(f"Invalid {label} ID")
    return value


def _validate_curves(curves):
    if not isinstance(curves, dict) or len(curves) > 40:
        raise ValueError("Invalid animation curve list")
    out = {}
    for name, points in curves.items():
        if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,39}", name):
            raise ValueError(f"Invalid curve name: {name}")
        if not isinstance(points, dict) or set(points) != {"p1x", "p1y", "p2x", "p2y"}:
            raise ValueError(f"Invalid bezier points for {name}")
        row = {}
        for k, v in points.items():
            if type(v) not in {int, float} or not -2.0 <= v <= 3.0:
                raise ValueError(f"Bezier coordinate out of range for {name}.{k}")
            row[k] = float(v)
        out[name] = row
    return out


def _validate_window_rules(rules):
    if not isinstance(rules, list) or len(rules) > 100:
        raise ValueError("Invalid window rules list")
    out = []
    seen = set()
    for row in rules:
        if not isinstance(row, dict):
            raise ValueError("Invalid window rule")
        rid = _validate_id(row.get("id", ""), "window rule")
        if rid in seen:
            raise ValueError("Duplicate window rule ID")
        seen.add(rid)
        match_class = str(row.get("matchClass", "")).strip()
        match_title = str(row.get("matchTitle", "")).strip()
        if not match_class and not match_title:
            raise ValueError("A window rule needs a class or title matcher")
        entry = {
            "id": rid, "matchClass": match_class[:120], "matchTitle": match_title[:120],
            "float": bool(row.get("float", False)),
            "center": bool(row.get("center", False)),
            "noblur": bool(row.get("noblur", False)),
            "workspace": str(row.get("workspace", "")).strip()[:20],
            "size": str(row.get("size", "")).strip()[:30],
            "move": str(row.get("move", "")).strip()[:30],
            "opacity": row.get("opacity"),
            "rounding": row.get("rounding"),
            "enabled": bool(row.get("enabled", True)),
        }
        if entry["opacity"] not in (None, ""):
            op = float(entry["opacity"])
            if not 0.1 <= op <= 1.0:
                raise ValueError("Window rule opacity must be between 0.1 and 1.0")
            entry["opacity"] = op
        else:
            entry["opacity"] = None
        if entry["rounding"] not in (None, ""):
            rnd = int(entry["rounding"])
            if not 0 <= rnd <= 48:
                raise ValueError("Window rule rounding must be 0-48")
            entry["rounding"] = rnd
        else:
            entry["rounding"] = None
        out.append(entry)
    return out


def _validate_workspace_rules(rules):
    if not isinstance(rules, list) or len(rules) > 40:
        raise ValueError("Invalid workspace rules list")
    out = []
    seen = set()
    for row in rules:
        if not isinstance(row, dict):
            raise ValueError("Invalid workspace rule")
        rid = _validate_id(row.get("id", ""), "workspace rule")
        if rid in seen:
            raise ValueError("Duplicate workspace rule ID")
        seen.add(rid)
        ws = str(row.get("workspace", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9:_-]{1,30}", ws):
            raise ValueError(f"Invalid workspace selector: {ws}")
        layout = str(row.get("layout", "")).strip()
        if layout and layout not in ("dwindle", "master", "scrolling"):
            raise ValueError(f"Invalid workspace layout: {layout}")
        monitor = str(row.get("monitor", "")).strip()
        if monitor and not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", monitor):
            raise ValueError(f"Invalid monitor name: {monitor}")
        out.append({
            "id": rid, "workspace": ws, "monitor": monitor, "layout": layout,
            "default": bool(row.get("default", False)),
            "persistent": bool(row.get("persistent", False)),
            "enabled": bool(row.get("enabled", True)),
        })
    return out


def _validate_gestures(rows):
    if not isinstance(rows, list) or len(rows) > 30:
        raise ValueError("Invalid gestures list")
    out = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid gesture rule")
        rid = _validate_id(row.get("id", ""), "gesture")
        if rid in seen:
            raise ValueError("Duplicate gesture ID")
        seen.add(rid)
        fingers = int(row.get("fingers", 3))
        if not 2 <= fingers <= 5:
            raise ValueError("Gesture finger count must be 2 to 5")
        direction = str(row.get("direction", "horizontal")).strip()
        if direction not in GESTURE_DIRECTIONS:
            raise ValueError(f"Invalid gesture direction: {direction}")
        action = str(row.get("action", "workspace")).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", action):
            raise ValueError("Invalid gesture action")
        out.append({
            "id": rid, "fingers": fingers, "direction": direction,
            "action": action, "enabled": bool(row.get("enabled", True)),
        })
    return out


def _validate_monitors(rows):
    if not isinstance(rows, list) or len(rows) > 20:
        raise ValueError("Invalid monitors list")
    out = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid monitor rule")
        rid = _validate_id(row.get("id", ""), "monitor")
        if rid in seen:
            raise ValueError("Duplicate monitor ID")
        seen.add(rid)
        output = str(row.get("output", "")).strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", output):
            raise ValueError("Invalid monitor output name")
        mode = str(row.get("mode", "preferred")).strip() or "preferred"
        position = str(row.get("position", "auto")).strip() or "auto"
        scale = str(row.get("scale", "auto")).strip() or "auto"
        transform = int(row.get("transform", 0))
        if not 0 <= transform <= 7:
            raise ValueError("Monitor transform must be 0-7")
        out.append({
            "id": rid, "output": output, "mode": mode[:40], "position": position[:40],
            "scale": scale[:20], "transform": transform,
            "disabled": bool(row.get("disabled", False)),
            "mirror": str(row.get("mirror", "")).strip()[:40],
            "enabled": bool(row.get("enabled", True)),
        })
    return out


def _validate_startup(rows):
    if not isinstance(rows, list) or len(rows) > 60:
        raise ValueError("Invalid startup list")
    out = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid startup item")
        rid = _validate_id(row.get("id", ""), "startup")
        if rid in seen:
            raise ValueError("Duplicate startup ID")
        seen.add(rid)
        cmd = str(row.get("command", "")).strip()
        if not cmd or len(cmd) > 1024 or any(ord(c) < 32 for c in cmd):
            raise ValueError("Invalid startup command")
        desc = str(row.get("description", cmd[:40])).strip()[:80]
        out.append({"id": rid, "command": cmd, "description": desc, "enabled": bool(row.get("enabled", True))})
    return out


def validate(prefs):
    defaults = read_defaults()
    if not isinstance(prefs, dict) or not set(prefs).issubset(set(defaults)):
        raise ValueError("Unknown preference fields")
    prefs = {**defaults, **prefs}

    if prefs["style"] not in {*styles.STYLES, "custom"}:
        raise ValueError("Invalid desktop style")
    if not isinstance(prefs["customThemes"], dict) or not isinstance(prefs["presets"], dict):
        raise ValueError("Invalid theme or preset library")
    builtins = read_json(ROOT / "themes/builtin.json")
    for name, theme in prefs["customThemes"].items():
        if name in builtins or not re.fullmatch(r"[a-z0-9-]{1,40}", name):
            raise ValueError(f"Invalid custom theme ID: {name}")
        check_palette(theme)
    if not isinstance(prefs["themes"], dict) or set(prefs["themes"]) != set(defaults["themes"]):
        raise ValueError("Each style needs a theme preference")
    if any(not isinstance(theme, str) or theme not in theme_catalog(prefs) for theme in prefs["themes"].values()):
        raise ValueError("Unknown theme")
    prefs["components"] = check_components(prefs["components"])
    for name, parts in list(prefs["presets"].items()):
        if not re.fullmatch(r"[a-z0-9-]{1,40}", name):
            raise ValueError(f"Invalid preset ID: {name}")
        prefs["presets"][name] = check_components(parts)
    for flag in ("reducedMotion", "glyphEnabled", "dnd", "nothingGrid", "nothingOrb", "nothingManageHypr"):
        if type(prefs[flag]) is not bool:
            raise ValueError(f"{flag} must be Boolean")
    if prefs["barEdge"] not in ("left", "top", "bottom", "right"):
        raise ValueError("Invalid bar edge")
    if type(prefs["barSize"]) is not int or not 34 <= prefs["barSize"] <= 80:
        raise ValueError("Bar size must be 34–80 pixels")
    from .rofi import catalog
    if prefs["rofiTheme"] not in catalog():
        raise ValueError("Unknown Rofi theme")
    if not isinstance(prefs["dockApps"], list) or len(prefs["dockApps"]) > 20 or any(
        not isinstance(app, str) or not re.fullmatch(r"[a-zA-Z0-9_+.-]+\.desktop", app)
        for app in prefs["dockApps"]
    ):
        raise ValueError("Dock entries must be desktop application IDs")
    if not isinstance(prefs["nothingWidgets"], list) or any(w not in NOTHING_WIDGET_IDS for w in prefs["nothingWidgets"]):
        raise ValueError("Invalid Nothing widget list")
    if not isinstance(prefs["options"], dict):
        raise ValueError("Invalid Hyprland option list")
    prefs["options"] = {name: hypr.validate_option(name, value) for name, value in prefs["options"].items()}
    prefs["curves"] = _validate_curves(prefs["curves"])
    if not isinstance(prefs["motion"], dict) or len(prefs["motion"]) > 60:
        raise ValueError("Invalid animation override list")
    for name, row in prefs["motion"].items():
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9]{0,39}", name):
            raise ValueError("Invalid animation name")
        if not isinstance(row, dict) or set(row) != {"speed", "curve", "style", "enabled"}:
            raise ValueError(f"Invalid animation definition: {name}")
        if type(row["speed"]) not in {int, float} or not 0.05 <= row["speed"] <= 100:
            raise ValueError(f"Animation speed must be 0.05 to 100: {name}")
        if type(row["enabled"]) is not bool or not isinstance(row["curve"], str) or not re.fullmatch(
                r"[a-zA-Z_][a-zA-Z0-9_]{0,39}", row["curve"]):
            raise ValueError(f"Invalid animation curve: {name}")
        if not isinstance(row["style"], str) or not re.fullmatch(r"[a-zA-Z0-9 %_-]{0,60}", row["style"]):
            raise ValueError(f"Invalid animation style: {name}")
    if not isinstance(prefs["unbinds"], list) or len(prefs["unbinds"]) > 128:
        raise ValueError("Invalid unbinds list")
    prefs["unbinds"] = [bindings.validate_unbind(c) for c in prefs["unbinds"]]
    if not isinstance(prefs["bindings"], list) or len(prefs["bindings"]) > 256:
        raise ValueError("Invalid shortcut library")
    prefs["bindings"] = [bindings.validate(row) for row in prefs["bindings"]]
    if len({row["id"] for row in prefs["bindings"]}) != len(prefs["bindings"]):
        raise ValueError("Duplicate shortcut ID")
    bindings.conflicts(prefs["bindings"], [], prefs["unbinds"])
    prefs["windowRules"] = _validate_window_rules(prefs["windowRules"])
    prefs["workspaceRules"] = _validate_workspace_rules(prefs["workspaceRules"])
    prefs["gestures"] = _validate_gestures(prefs["gestures"])
    prefs["monitors"] = _validate_monitors(prefs["monitors"])
    prefs["startupApps"] = _validate_startup(prefs["startupApps"])
    if not isinstance(prefs["defaultApps"], dict) or not set(prefs["defaultApps"]).issubset(set(defaults["defaultApps"])):
        raise ValueError("Invalid default applications map")
    prefs["defaultApps"] = {k: str(prefs["defaultApps"].get(k, "")).strip()[:200] for k in defaults["defaultApps"]}
    if not isinstance(prefs["appearance"], dict) or not set(prefs["appearance"]).issubset(set(defaults["appearance"])):
        raise ValueError("Invalid appearance settings map")
    app_out = {**defaults["appearance"], **prefs["appearance"]}
    app_out["cursorSize"] = max(12, min(96, int(app_out.get("cursorSize") or 24)))
    for k in ("gtkTheme", "iconTheme", "cursorTheme", "fontSans", "fontMono", "colorScheme"):
        app_out[k] = str(app_out.get(k, "")).strip()[:120]
    prefs["appearance"] = app_out
    return prefs


def read_defaults():
    return deepcopy(DEFAULT)


def read():
    raw = read_json(path(), {})
    return validate({**read_defaults(), **raw})


def _lua_dispatcher(row):
    disp = row.get("dispatcher", "exec")
    cmd = row["command"]
    if disp == "exec":
        return f"hl.dsp.exec_cmd({hypr.lua_string(cmd)})"
    simple = {
        "killactive": "hl.dsp.window.close()",
        "togglefloating": "hl.dsp.window.float()",
        "centerwindow": "hl.dsp.window.center()",
        "pin": "hl.dsp.window.pin()",
        "exit": "hl.dsp.exit()",
    }
    if disp in simple:
        return simple[disp]
    if disp == "workspace":
        return f"hl.dsp.focus({{ workspace = {hypr.lua_string(cmd)} }})"
    if disp == "movetoworkspace":
        return f"hl.dsp.window.move({{ workspace = {hypr.lua_string(cmd)} }})"
    if disp == "fullscreen":
        return f"hl.dsp.window.fullscreen({{ mode = {hypr.lua_string(cmd)} }})"
    return f"function() hl.exec_cmd({hypr.lua_string('hyprctl dispatch ' + disp + ' ' + cmd)}) end"


def _render_lua_bind(row):
    chord = hypr.lua_string(row["chord"])
    desc = hypr.lua_string(bindings.CUSTOM_LABEL + row["description"])
    opts = [f"description = {desc}"]
    flag_map = {
        "locked": "locked", "release": "release", "repeat": "repeating",
        "longPress": "long_press", "non_consuming": "non_consuming",
        "mouse": "click", "submap_universal": "submap_universal",
    }
    for flag in row.get("flags", []):
        if lua_key := flag_map.get(flag):
            opts.append(f"{lua_key} = true")
    return f"hl.bind({chord}, {_lua_dispatcher(row)}, {{ {', '.join(opts)} }})"


def _render_lua(prefs):
    lines = ["-- Generated by cerelac-rice.", *hypr.lua_options(prefs["options"])]
    for name, pts in prefs["curves"].items():
        lines.append(
            f'hl.curve({hypr.lua_string(name)}, {{ type = "bezier", points = {{ '
            f'{{ {pts["p1x"]}, {pts["p1y"]} }}, {{ {pts["p2x"]}, {pts["p2y"]} }} }} }})'
        )
    for name, row in prefs["motion"].items():
        enabled = str(row["enabled"]).lower()
        fields = [f"leaf = {hypr.lua_string(name)}", f"speed = {row['speed']}",
                  f"enabled = {enabled}", f"bezier = {hypr.lua_string(row['curve'])}"]
        if row["style"]:
            fields.append(f"style = {hypr.lua_string(row['style'])}")
        lines.append("hl.animation({ " + ", ".join(fields) + " })")

    for rule in prefs["windowRules"]:
        if not rule["enabled"]:
            continue
        match_parts = []
        if rule["matchClass"]:
            match_parts.append(f"class = {hypr.lua_string(rule['matchClass'])}")
        if rule["matchTitle"]:
            match_parts.append(f"title = {hypr.lua_string(rule['matchTitle'])}")
        fields = [f"name = {hypr.lua_string('cerelac-' + rule['id'])}",
                  f"match = {{ {', '.join(match_parts)} }}"]
        if rule["float"]:
            fields.append("float = true")
        if rule["center"]:
            fields.append("center = true")
        if rule["noblur"]:
            fields.append("no_blur = true")
        if rule["workspace"]:
            fields.append(f"workspace = {hypr.lua_string(rule['workspace'])}")
        if rule["size"]:
            fields.append(f"size = {hypr.lua_string(rule['size'])}")
        if rule["move"]:
            fields.append(f"move = {hypr.lua_string(rule['move'])}")
        if rule["opacity"] is not None:
            fields.append(f"opacity = {rule['opacity']}")
        if rule["rounding"] is not None:
            fields.append(f"rounding = {rule['rounding']}")
        lines.append("hl.window_rule({ " + ", ".join(fields) + " })")

    for rule in prefs["workspaceRules"]:
        if not rule["enabled"]:
            continue
        fields = [f"workspace = {hypr.lua_string(rule['workspace'])}"]
        if rule["monitor"]:
            fields.append(f"monitor = {hypr.lua_string(rule['monitor'])}")
        if rule["layout"]:
            fields.append(f"layout = {hypr.lua_string(rule['layout'])}")
        if rule["default"]:
            fields.append("default = true")
        if rule["persistent"]:
            fields.append("persistent = true")
        lines.append("hl.workspace_rule({ " + ", ".join(fields) + " })")

    for g in prefs["gestures"]:
        if not g["enabled"]:
            continue
        lines.append(
            f"hl.gesture({{ fingers = {g['fingers']}, direction = {hypr.lua_string(g['direction'])}, "
            f"action = {hypr.lua_string(g['action'])} }})"
        )

    for m in prefs["monitors"]:
        if not m["enabled"]:
            continue
        fields = [f"output = {hypr.lua_string(m['output'])}"]
        if m["disabled"]:
            fields.append("disabled = true")
        else:
            fields.append(f"mode = {hypr.lua_string(m['mode'])}")
            fields.append(f"position = {hypr.lua_string(m['position'])}")
            fields.append(f"scale = {hypr.lua_string(m['scale'])}")
            if m["transform"]:
                fields.append(f"transform = {m['transform']}")
            if m["mirror"]:
                fields.append(f"mirror = {hypr.lua_string(m['mirror'])}")
        lines.append("hl.monitor({ " + ", ".join(fields) + " })")

    active_startup = [s for s in prefs["startupApps"] if s["enabled"]]
    if active_startup:
        cmds = "; ".join(f"hl.exec_cmd({hypr.lua_string(s['command'])})" for s in active_startup)
        lines.append(f'hl.on("hyprland.start", function() {cmds} end)')

    shortcuts = [row for row in prefs["bindings"] if row["enabled"]]
    unbind_chords = list(prefs["unbinds"])
    for row in shortcuts:
        if row.get("replaceChord"):
            unbind_chords.append(row["replaceChord"])
    for chord in dict.fromkeys(unbind_chords):
        lines.append(f"pcall(hl.unbind, {hypr.lua_string(chord)})")

    default_binds = [row for row in shortcuts if not row.get("submap")]
    submap_groups = {}
    for row in shortcuts:
        if sm := row.get("submap"):
            submap_groups.setdefault(sm, []).append(row)

    if default_binds:
        lines.append('hl.define_submap("reset", function()')
        for row in default_binds:
            lines.append("    " + _render_lua_bind(row))
        lines.append("end)")
    for sm, rows in submap_groups.items():
        lines.append(f'hl.define_submap({hypr.lua_string(sm)}, "reset", function()')
        for row in rows:
            lines.append("    " + _render_lua_bind(row))
        lines.append("end)")
    return lines


def _render_conf(prefs):
    lines = ["# Generated by cerelac-rice."]
    for name, value in prefs["options"].items():
        option = hypr.OPTIONS[name][0]
        lines.append(f"{option} = {str(value).lower() if type(value) is bool else value}")
    for name, pts in prefs["curves"].items():
        lines.append(f"bezier = {name}, {pts['p1x']}, {pts['p1y']}, {pts['p2x']}, {pts['p2y']}")
    for name, row in prefs["motion"].items():
        tail = ", " + row["style"] if row["style"] else ""
        lines.append(f"animation = {name}, {int(row['enabled'])}, {row['speed']}, {row['curve']}{tail}")
    for rule in prefs["workspaceRules"]:
        if not rule["enabled"]:
            continue
        parts = [rule["workspace"]]
        if rule["monitor"]:
            parts.append(f"monitor:{rule['monitor']}")
        if rule["layout"]:
            parts.append(f"layout:{rule['layout']}")
        if rule["default"]:
            parts.append("default:true")
        if rule["persistent"]:
            parts.append("persistent:true")
        lines.append("workspace = " + ", ".join(parts))
    for g in prefs["gestures"]:
        if g["enabled"]:
            lines.append(f"gesture = {g['fingers']}, {g['direction']}, {g['action']}")
    for m in prefs["monitors"]:
        if not m["enabled"]:
            continue
        if m["disabled"]:
            lines.append(f"monitor = {m['output']}, disable")
        else:
            lines.append(f"monitor = {m['output']}, {m['mode']}, {m['position']}, {m['scale']}")
    for s in prefs["startupApps"]:
        if s["enabled"]:
            lines.append(f"exec-once = {s['command']}")

    shortcuts = [row for row in prefs["bindings"] if row["enabled"]]
    unbind_chords = list(prefs["unbinds"]) + [r["replaceChord"] for r in shortcuts if r.get("replaceChord")]
    for chord in dict.fromkeys(unbind_chords):
        lines.append(f"unbind = {bindings.hypr_unbind_key(chord)}")

    if shortcuts:
        lines.append("submap = reset")
    for row in shortcuts:
        mask, key = bindings.parse(row["chord"])
        if "#" in row["command"] or any(char in row["description"] for char in ",#"):
            raise ValueError("Hyprlang shortcut commands cannot contain # and descriptions cannot contain # or ,")
        mods = " ".join(mod for i, mod in enumerate(bindings.MODIFIERS) if mask & (1 << i))
        disp = row.get("dispatcher", "exec")
        lines.append(f"bindd = {mods}, {key}, {bindings.CUSTOM_LABEL}{row['description']}, {disp}, {row['command']}")
    return lines


def render(prefs, syntax):
    lines = _render_lua(prefs) if syntax == "lua" else _render_conf(prefs)
    return ("\n".join(lines) + "\n").encode()


def runtime_state(prefs):
    return {
        **prefs,
        "palette": theme_catalog(prefs)[prefs["themes"][prefs["style"]]],
        "providers": styles.composition(prefs),
    }


def runtime_path():
    return project_config() / "desktop.json"


COMPOSITOR_KEYS = ("options", "curves", "motion", "bindings", "unbinds", "windowRules", "workspaceRules", "gestures", "monitors", "startupApps")


def commit(transform, expected=None, history_move=None):
    state = state_home()
    journal = state / "settings-journal.json"
    with locked(state):
        old = read()
        if expected is not None and old != expected:
            raise RuntimeError("Preferences changed in another window. Refresh and apply again.")
        history = read_json(history_path(), {"undo": [], "redo": []})
        if history_move:
            if not history[history_move]:
                raise RuntimeError(f"No settings to {history_move}")
            proposed = history[history_move].pop()
            inverse = "redo" if history_move == "undo" else "undo"
            history[inverse] = [*history[inverse][-19:], old]
        else:
            proposed = transform(deepcopy(old))
            if proposed == old:
                return old
            history = {"undo": [*history["undo"][-19:], old], "redo": []}
        new = validate(proposed)
        entry, syntax = hypr.entrypoint()
        changed_compositor = any(new[key] != old[key] for key in COMPOSITOR_KEYS)
        provider_change = styles.composition(new) != styles.composition(old) or new["style"] != old["style"]
        active = hypr.connected() if changed_compositor or provider_change else False
        if changed_compositor:
            if not entry.exists() or "cerelac-rice managed loader" not in entry.read_text():
                raise RuntimeError("Install the compositor integration before changing Hyprland settings.")
            if active and new["motion"] != old["motion"] and new["motion"]:
                leaves, curves = hypr.query("animations")
                allowed_leaves = {row["name"] for row in leaves}
                allowed_curves = {row["name"] for row in curves} | set(new["curves"])
                for name, row in new["motion"].items():
                    if name not in allowed_leaves or row["curve"] not in allowed_curves:
                        raise ValueError(f"Hyprland does not offer the animation or curve for {name}")
            if (new["bindings"] != old["bindings"] or new["unbinds"] != old["unbinds"]):
                if not active:
                    raise RuntimeError("Connect to Hyprland to check shortcut conflicts.")
                if new["bindings"]:
                    bindings.conflicts(new["bindings"], bindings.normalized_baseline(hypr.query("binds")), new["unbinds"])
            if active and hypr.config_errors():
                raise RuntimeError("Resolve existing compositor errors before changing settings.")
        changes = {runtime_path(): json_image(runtime_state(new)), path(): json_image(new),
                   history_path(): json_image(history)}
        if changed_compositor:
            changes[project_config() / f"override.{syntax}"] = image(render(new, syntax))

        def check():
            if active and changed_compositor:
                hypr.reload_config()
            if active and provider_change:
                styles.reconcile(new)

        try:
            transact(journal, changes, check)
        except BaseException as error:
            if not journal.exists():
                try:
                    if active and changed_compositor:
                        hypr.reload_config()
                    if active and provider_change:
                        styles.reconcile(old)
                except (OSError, RuntimeError, subprocess.SubprocessError) as recovery:
                    raise RuntimeError(f"{error}. Live recovery also failed: {recovery}") from error
            raise
        return new


def recover():
    with locked(state_home()):
        return rollback(state_home() / "settings-journal.json")
