"""Capture and compare private Hyprland baseline data."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import bindings, hypr
from .common import command, config_home, write_json

COMPONENTS = (
    "hypr", "waybar", "rofi", "swaync", "quickshell", "kitty", "wallust", "gtk-3.0",
    "gtk-4.0", "qt5ct", "qt6ct", "systemd/user", "wlogout", "ghostty", "Kvantum",
    "fastfetch", "cava", "Thunar", "swappy", "btop", "starship", "nwg-displays",
    "nwg-look", "nwg-dock-hyprland",
)
ENVIRONMENT = (
    "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "GDK_BACKEND", "QT_QPA_PLATFORM",
    "QT_QPA_PLATFORMTHEME", "GTK_THEME", "XCURSOR_THEME", "XCURSOR_SIZE",
)


def attempt(function, *args):
    try:
        return function(*args)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        return {"unavailable": str(error)}


def inventory():
    folders = {name: config_home() / name for name in COMPONENTS}
    folders.update({path: Path.home() / path for path in (
        ".local/bin", ".local/share/themes", ".local/share/icons", ".local/share/fonts",
        ".themes", ".icons", ".local/state/rice",
    )})
    rows = {}
    for name, directory in folders.items():
        entries = {}
        if directory.is_dir():
            for path in sorted(directory.rglob("*")):
                relative = path.relative_to(directory)
                if len(relative.parts) > 6:
                    continue
                if path.is_symlink():
                    entries[str(relative)] = {"link": os.readlink(path)}
                elif path.is_file() and path.stat().st_size <= 1024**2:
                    entries[str(relative)] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        rows[name] = entries
    return rows


def output(*args):
    return command(*args, timeout=10).stdout.strip()


def capture():
    live = {query: attempt(hypr.query, query) for query in (
        "version", "binds", "monitors", "animations", "workspaces", "workspacerules",
        "devices", "layouts", "layers", "configerrors",
    )}
    services = {
        "units": attempt(output, "systemctl", "--user", "--no-pager", "list-units", "--type=service", "--all"),
        "files": attempt(output, "systemctl", "--user", "--no-pager", "list-unit-files"),
        "providers": attempt(output, "systemctl", "--user", "show", "waybar.service", "swaync.service",
                             "hypridle.service", "-p", "Id", "-p", "ActiveState", "-p", "UnitFileState"),
    }
    wallpaper = next((tool for tool in ("awww", "swww") if shutil.which(tool)), None)
    return {
        "schema": 1, "runtime": live, "options": hypr.read_options(),
        "services": services, "files": inventory(),
        "packages": attempt(output, "pacman", "-Q"), "foreignPackages": attempt(output, "pacman", "-Qm"),
        "processNames": attempt(output, "ps", "-u", str(os.getuid()), "-o", "comm="),
        "audio": attempt(output, "wpctl", "status"),
        "wallpaper": attempt(output, wallpaper, "query") if wallpaper else None,
        "fonts": {name: attempt(output, "fc-match", name) for name in ("sans", "serif", "monospace")},
        "gpu": attempt(output, "lspci", "-nn"),
        "environment": {name: os.environ[name] for name in ENVIRONMENT if name in os.environ},
    }


def signature(data):
    run = data["runtime"]
    # Invalid captures must never compare equal.
    for name in ("binds", "animations", "monitors", "configerrors"):
        if not isinstance(run[name], list):
            raise ValueError(f"Missing live {name} data. Capture again from the running desktop.")
    for name in ("version", "devices", "workspacerules"):
        if isinstance(run[name], dict) and "unavailable" in run[name]:
            raise ValueError(f"Missing live {name} data. Capture again from the running desktop.")
    normalized = bindings.normalized_baseline(run["binds"])
    layers = sorted({surface["namespace"] for output in run["layers"].values()
                     for level in output["levels"].values() for surface in level})
    if data["options"] == {}:
        raise ValueError("Missing live compositor options.")
    return {
        "bindings": normalized,
        "animations": [sorted(values, key=lambda row: row["name"]) for values in run["animations"]],
        "monitorSettings": [{key: row.get(key) for key in ("name", "width", "height", "scale", "refreshRate",
                              "x", "y", "transform", "dpmsStatus")} for row in run["monitors"]],
        "options": data["options"], "layers": layers,
        "services": data["services"]["providers"], "configErrors": run["configerrors"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    save = actions.add_parser("capture")
    save.add_argument("path", type=Path)
    compare = actions.add_parser("compare")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("current", type=Path)
    args = parser.parse_args()
    if args.action == "capture":
        if args.path.exists() or args.path.is_symlink():
            parser.error("choose a new filename for the private baseline")
        value = capture()
        write_json(args.path, value)
        print(f"Private baseline written to {args.path}")
        if isinstance(value["runtime"]["binds"], dict):
            print("The session socket could not be queried. Run capture in the desktop session.", file=sys.stderr)
            return 1
        return 0
    try:
        before = signature(json.loads(args.baseline.read_text()))
        after = signature(json.loads(args.current.read_text()))
    except (TypeError, ValueError, KeyError) as error:
        parser.error(str(error))
    differences = [key for key in before if before[key] != after[key]]
    print(json.dumps({"equivalent": not differences, "changed": differences}, indent=2))
    return bool(differences)


if __name__ == "__main__":
    raise SystemExit(main())
