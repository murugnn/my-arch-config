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
    "customThemes": {}, "presets": {}, "components": dict(styles.STYLES["classic"]),
    "reducedMotion": False, "barEdge": "left", "barSize": 46, "glyphEnabled": True,
    "rofiTheme": "KooL_style-2-Dark",
    "dockApps": ["kitty.desktop"], "dnd": False, "options": {}, "motion": {}, "bindings": [],
}
PALETTE = ("background", "surface", "foreground", "muted", "accent")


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
    if not isinstance(parts, dict) or set(parts) != set(styles.CAPABILITIES):
        raise ValueError("Every component needs a provider")
    for component, choices in styles.CAPABILITIES.items():
        if parts[component] not in choices:
            raise ValueError(f"Invalid provider for {component}")
    if parts["dock"] != "off" and parts["launcher"] == "off":
        raise ValueError("The dock needs a launcher provider")
    return parts


def validate(prefs):
    if not isinstance(prefs, dict) or set(prefs) != set(DEFAULT):
        raise ValueError("Unknown preference or missing preference fields")
    if prefs["style"] not in {*styles.STYLES, "custom"}:
        raise ValueError("Invalid desktop style")
    if not isinstance(prefs["customThemes"], dict) or not isinstance(prefs["presets"], dict):
        raise ValueError("Invalid theme or preset library")
    builtins = read_json(ROOT / "themes/builtin.json")
    for name, theme in prefs["customThemes"].items():
        if name in builtins or not re.fullmatch(r"[a-z0-9-]{1,40}", name):
            raise ValueError(f"Invalid custom theme ID: {name}")
        check_palette(theme)
    if not isinstance(prefs["themes"], dict) or set(prefs["themes"]) != set(DEFAULT["themes"]):
        raise ValueError("Each style needs a theme preference")
    if any(not isinstance(theme, str) or theme not in theme_catalog(prefs) for theme in prefs["themes"].values()):
        raise ValueError("Unknown theme")
    check_components(prefs["components"])
    for name, parts in prefs["presets"].items():
        if not re.fullmatch(r"[a-z0-9-]{1,40}", name):
            raise ValueError(f"Invalid preset ID: {name}")
        check_components(parts)
    for flag in ("reducedMotion", "glyphEnabled", "dnd"):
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
    if not isinstance(prefs["options"], dict):
        raise ValueError("Invalid Hyprland option list")
    prefs["options"] = {name: hypr.validate_option(name, value) for name, value in prefs["options"].items()}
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
    if not isinstance(prefs["bindings"], list) or len(prefs["bindings"]) > 256:
        raise ValueError("Invalid shortcut library")
    prefs["bindings"] = [bindings.validate(row) for row in prefs["bindings"]]
    if len({row["id"] for row in prefs["bindings"]}) != len(prefs["bindings"]):
        raise ValueError("Duplicate shortcut ID")
    bindings.conflicts(prefs["bindings"], [])
    return prefs


def read_defaults():
    return deepcopy(DEFAULT)


def read():
    raw = read_json(path(), {})
    return validate({**read_defaults(), **raw})


def render(prefs, syntax):
    options = prefs["options"]
    shortcuts = [row for row in prefs["bindings"] if row["enabled"]]
    if syntax == "lua":
        lines = ["-- Generated by cerelac-rice.", *hypr.lua_options(options)]
        for name, row in prefs["motion"].items():
            enabled = str(row["enabled"]).lower()
            fields = [f"leaf = {hypr.lua_string(name)}", f"speed = {row['speed']}",
                      f"enabled = {enabled}", f"bezier = {hypr.lua_string(row['curve'])}"]
            if row["style"]:
                fields.append(f"style = {hypr.lua_string(row['style'])}")
            lines.append("hl.animation({ " + ", ".join(fields) + " })")
        if shortcuts:
            lines.append('hl.define_submap("reset", function()')
            for row in shortcuts:
                chord = hypr.lua_string(row["chord"])
                cmd = hypr.lua_string(row["command"])
                desc = hypr.lua_string(bindings.CUSTOM_LABEL + row["description"])
                lines.append(f"    hl.bind({chord}, hl.dsp.exec_cmd({cmd}), {{ description = {desc} }})")
            lines.append("end)")
    else:
        lines = ["# Generated by cerelac-rice."]
        for name, value in options.items():
            option = hypr.OPTIONS[name][0]
            lines.append(f"{option} = {str(value).lower() if type(value) is bool else value}")
        for name, row in prefs["motion"].items():
            tail = ", " + row["style"] if row["style"] else ""
            lines.append(f"animation = {name}, {int(row['enabled'])}, {row['speed']}, {row['curve']}{tail}")
        if shortcuts:
            lines.append("submap = reset")
        for row in shortcuts:
            mask, key = bindings.parse(row["chord"])
            if "#" in row["command"] or any(char in row["description"] for char in ",#"):
                raise ValueError("Hyprlang shortcut commands cannot contain # and descriptions cannot contain # or ,")
            mods = " ".join(mod for i, mod in enumerate(bindings.MODIFIERS) if mask & (1 << i))
            lines.append(f"bindd = {mods}, {key}, {bindings.CUSTOM_LABEL}{row['description']}, exec, {row['command']}")
    return ("\n".join(lines) + "\n").encode()


def runtime_state(prefs):
    return {
        **prefs, "palette": theme_catalog(prefs)[prefs["themes"][prefs["style"]]],
        "providers": styles.session_components(prefs),
    }


def runtime_path():
    return project_config() / "desktop.json"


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
        styles.require_compatible(new)
        entry, syntax = hypr.entrypoint()
        changed_compositor = any(new[key] != old[key] for key in ("options", "motion", "bindings"))
        provider_change = styles.session_components(new) != styles.session_components(old)
        active = hypr.connected() if changed_compositor or provider_change else False
        if changed_compositor:
            if not entry.exists() or "cerelac-rice managed loader" not in entry.read_text():
                raise RuntimeError("Install the compositor integration before changing Hyprland settings.")
            if active and new["motion"] != old["motion"] and new["motion"]:
                leaves, curves = hypr.query("animations")
                allowed_leaves = {row["name"] for row in leaves}
                allowed_curves = {row["name"] for row in curves}
                for name, row in new["motion"].items():
                    if name not in allowed_leaves or row["curve"] not in allowed_curves:
                        raise ValueError(f"Hyprland does not offer the animation or curve for {name}")
            if new["bindings"] != old["bindings"]:
                if not active:
                    raise RuntimeError("Connect to Hyprland to check shortcut conflicts.")
                if new["bindings"]:
                    bindings.conflicts(new["bindings"], bindings.normalized_baseline(hypr.query("binds")))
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
