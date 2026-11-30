"""CLI shared by the shell, settings window, and terminal recovery."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import bindings, hypr, legacy, preferences, rofi, styles, wallpaper
from .common import command, config_home, locked, read_json, state_home, write_json
from .transaction import rollback


def snapshot():
    prefs = preferences.read()
    active = hypr.connected()
    info = hypr.query("version") if active else None
    return {
        "preferences": prefs, "themes": preferences.theme_catalog(prefs),
        "profiles": styles.STYLES, "capabilities": styles.CAPABILITIES,
        "profile": styles.profile(), "hyprland": info["version"] if info else None,
        "rofiThemes": rofi.catalog(),
        "quickshell": command("qs", "--version").stdout.strip() if shutil.which("qs") else None,
        "legacy": legacy.inventory(), "liveOptions": hypr.read_options() if active else {},
        "programs": {name: bool(shutil.which(name)) for name in ("wpctl", "brightnessctl", "awww", "wallust", "nmcli",
                                                                "bluetoothctl", "powerprofilesctl", "hyprlock", "swaync-client")},
        "history": {key: len(rows) for key, rows in read_json(preferences.history_path(), {"undo": [], "redo": []}).items()},
        "wallpapers": wallpaper.history(),
    }


def binding_sources():
    root = config_home() / "hypr"
    paths = ("configs/system_keybinds.lua", "UserConfigs/user_keybinds.lua")
    sources = {}
    for relative in paths:
        path = root / relative
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if line.lstrip().startswith("--"):
                continue
            for label in re.findall(r'\bdescription\s*=\s*"([^"]+)"', line):
                sources.setdefault(label, []).append(f"hypr/{relative}:{number}")
    return {label: items[0] for label, items in sources.items() if len(items) == 1}


def binding_rows():
    if not hypr.connected():
        raise RuntimeError("Connect to a running Hyprland session to inspect shortcuts.")
    rows = [bindings.normalize_live(row) for row in hypr.query("binds")]
    prefs = preferences.read()
    if styles.profile() == "kooldots":
        sources = binding_sources()
        for row in rows:
            if row["source"] == "Hyprland runtime" and row["description"] in sources:
                row["source"] = sources[row["description"]]
    for row in prefs["bindings"]:
        if row["enabled"]:
            for live in rows:
                if live["source"] == "cerelac-rice override" and live["description"] == bindings.CUSTOM_LABEL + row["description"] and live["chord"].lower() == row["chord"].lower():
                    live.update(id=row["id"], argument=row["command"], opaque=False)
                    break
        else:
            mask, key = bindings.parse(row["chord"])
            rows.append({"chord": row["chord"], "key": key, "mask": mask, "description": row["description"],
                         "source": "cerelac-rice override", "dispatcher": "exec", "argument": row["command"],
                         "flags": [], "submap": "", "enabled": False, "id": row["id"]})
    return rows


def import_prefs(filename):
    with Path(filename).expanduser().open("rb") as file:
        data = file.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise ValueError("Preference imports must be smaller than 1 MiB")
    parsed = json.loads(data)
    if not isinstance(parsed, dict):
        raise ValueError("Expected a JSON preferences object")
    return preferences.validate({**preferences.read_defaults(), **parsed})


def export_prefs(path):
    path = Path(path).expanduser()
    if path.exists() or path.is_symlink():
        raise ValueError("Choose a new filename for the export")
    write_json(path, preferences.read())
    return str(path)


def apply_action(action, payload):
    operations = {
        "volume-up": ["wpctl", "set-volume", "-l", "1", "@DEFAULT_AUDIO_SINK@", "5%+"],
        "volume-down": ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"],
        "mute": ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
        "mic": ["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"],
        "bright-up": ["brightnessctl", "set", "5%+"],
        "bright-down": ["brightnessctl", "set", "5%-"],
        "audio": ["wpctl", "status"],
        "wifi": ["nmcli", "radio", "wifi", "on" if payload.get("enabled") else "off"],
        "bluetooth": ["bluetoothctl", "power", "on" if payload.get("enabled") else "off"],
        "power": ["powerprofilesctl", "set", payload.get("profile", "")],
        "power-list": ["powerprofilesctl", "list"],
        "swaync": ["swaync-client", "-t", "-sw"],
    }
    if action == "rofi":
        return rofi.launch(payload.get("theme", preferences.read()["rofiTheme"]))
    if action == "lock":
        subprocess.Popen(["hyprlock"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return None
    if action == "power" and payload.get("profile") not in ("power-saver", "balanced", "performance"):
        raise ValueError("Choose a valid power profile")
    if action not in operations:
        raise ValueError("Unknown desktop action")
    if action in {"bright-up", "bright-down"}:
        operation = operations[action]
        result = command(operation[0], "-m", *operation[1:]).stdout.strip()
        fields = result.split(",")
        if len(fields) >= 5 and fields[3].endswith("%") and shutil.which("qs"):
            styles.ipc(styles.DESKTOP, "desktop", "brightness", str(float(fields[3][:-1]) / 100))
        return result
    return command(*operations[action]).stdout.strip()


def api(action, payload):
    if action == "state":
        return snapshot()
    if action == "apply":
        return preferences.commit(lambda _: payload["value"], payload["expected"])
    if action in ("undo", "redo"):
        return preferences.commit(lambda _: None, history_move=action)
    if action == "reset":
        return preferences.commit(lambda _: preferences.DEFAULT)
    if action == "import":
        return import_prefs(payload["path"])
    if action == "export":
        return export_prefs(payload["path"])
    if action == "bindings":
        return binding_rows()
    if action == "legacy":
        return legacy.activate(payload["id"], payload.get("confirmed", False))
    if action == "wallpaper":
        return wallpaper.apply(payload["path"], payload.get("monitor", ""), payload.get("transition", "fade"))
    if action == "wallpaper-collection":
        return wallpaper.collection(payload["path"])
    if action == "wallpaper-random":
        return wallpaper.random_wallpaper(payload["path"], payload.get("monitor", ""), payload.get("transition", "fade"))
    if action == "wallpaper-palette":
        return wallpaper.generate(payload["path"])
    queries = {"displays": "monitors", "workspaces": "workspacerules", "devices": "devices", "animations": "animations"}
    if action in queries:
        return hypr.query(queries[action])
    if action == "diagnostics":
        return {"configErrors": hypr.config_errors() if hypr.connected() else ["No Hyprland connection"],
                "configuration": str(config_home() / "hypr"),
                "state": str(state_home()), "profile": styles.profile(),
                "lastStartup": read_json(state_home() / "last-start.json")}
    if action == "desktop":
        return apply_action(payload["action"], payload)
    if action == "open":
        return styles.launch(payload["component"])
    raise ValueError(f"Unknown operation: {action}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("settings", "session-start", "recover", "api", "launcher", "quick", "notifications", "desktop"))
    parser.add_argument("action", nargs="?")
    parser.add_argument("payload", nargs="?", default="{}")
    args = parser.parse_args()
    try:
        if args.operation == "settings":
            styles.settings_window()
        elif args.operation == "session-start":
            with locked(state_home()):
                prefs = preferences.read()
                write_json(preferences.runtime_path(), preferences.runtime_state(prefs))
                try:
                    styles.reconcile(prefs)
                except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                    write_json(state_home() / "last-start.json", {"time": time.time(), "error": str(error)})
                    raise
                write_json(state_home() / "last-start.json", {"time": time.time(), "style": prefs["style"]})
        elif args.operation == "recover":
            with locked(state_home()):
                restored = rollback(state_home() / "install-journal.json")
            restored = preferences.recover() or restored
            print("Recovered interrupted changes." if restored else "No interrupted changes.")
        elif args.operation == "desktop":
            apply_action(args.action, {})
        elif args.operation == "api":
            print(json.dumps({"result": api(args.action, json.loads(args.payload))}))
        else:
            styles.launch(args.operation)
    except (ValueError, OSError, RuntimeError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as error:
        if args.operation == "api":
            print(json.dumps({"error": str(error)}))
        else:
            print(f"cerelac-rice: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
