"""Map the captured files into a target home and validate an isolated copy."""
import base64
import json
import os
import re
import shutil
import stat
import tempfile
from pathlib import Path, PurePosixPath

from backend import hypr
from backend.common import ROOT, command, config_home, data_home, xdg
from backend.transaction import image, snapshot

CAPTURE = ROOT / "config/classic"
SYSTEM_LINK_ROOT = Path("/usr/lib/systemd/user")
WALLPAPER_TYPES = {".png", ".jpeg", ".jpg", ".webp", ".gif", ".bmp", ".tiff"}
RETIRED_BINDING = b'''unbind("SUPER SHIFT", "C")
bind(
  "SUPER SHIFT",
  "C",
  exec_cmd("$HOME/.local/bin/cerelac-rice settings"),
  { description = "Cerelac Rice Customization Centre" }
)
'''
PERSONAL_HYPR = {
    "UserConfigs/display-layouts.json", "UserConfigs/monitors.lua", "UserConfigs/workspaces.lua",
    "UserConfigs/user_laptops.lua", "UserConfigs/user_env.lua", "UserConfigs/user_settings.lua",
    "UserConfigs/user_keybinds.lua", "UserConfigs/user_defaults.lua",
    "UserConfigs/user_startup.lua", "UserConfigs/user_decorations.lua", "UserConfigs/user_animations.lua",
    "UserConfigs/user_window_rules.lua", "UserConfigs/user_layer_rules.lua",
}

# A local choice or edit can still depend on a previously deployed library.
PRUNED_COLLECTIONS = (
    (("hypr/waybar/configs", "hypr/waybar/style"), ("hypr/waybar/config", "hypr/waybar/style.css")),
    (("hypr/rofi/themes",), ("hypr/rofi/config.rasi",)),
    (("hypr/animations",), ("hypr/UserConfigs/.current_animation", "hypr/UserConfigs/user_animations.lua")),
    (("wlogout/themes",), ("wlogout/.current_theme", "wlogout/layout", "wlogout/style.css")),
    (("swaync/themes",), ("swaync/.current_theme", "swaync/config.json", "swaync/style.css")),
    (("kitty/kitty-themes", "hypr/UserConfigs/kitty-themes"), ("kitty/kitty.conf", "hypr/UserConfigs/kitty.conf")),
    (("ghostty/themes",), ("ghostty/config",)),
    (("Kvantum",), ("Kvantum/kvantum.kvconfig",)),
    (("starship", "hypr/scripts/ChangeStarshipPrompt.sh", "hypr/rofi/config-starship.rasi"), ("starship.toml",)),
    (("quickshell/GlobalStates.qml", "quickshell/modules", "quickshell/services"), ("quickshell/shell.qml",)),
    (("nwg-dock-hyprland", "hypr/scripts/Dock.sh", "hypr/wallust/templates/colors-nwg-dock.css"),
     ("hypr/configs/system_keybinds.lua",)),
    (("hypr/hyprlock-1080p.conf", "hypr/hyprlock-1080p-default.conf", "hypr/hyprlock-2k.conf",
      "hypr/hyprlock-2k-default.conf", "hypr/hyprlock-default.conf", "hypr/hyprlock-nothing.conf",
      "hypr/hyprlock-nothing-dial.conf", "hypr/hyprlock-nothing-dial.png"), ("hypr/hyprlock.conf",)),
    (("hypr/rofi/0-shared-fonts.rasi", "hypr/rofi/00-terminal.rasi", "hypr/rofi/config-emacs-keybinds.rasi",
      "hypr/rofi/dwm-config-horiz.rasi", "hypr/rofi/dwm-config-vert.rasi",
      "hypr/rofi/dwm-dmenu-horiz.rasi", "hypr/rofi/dwm-dmenu-vert.rasi",
      "hypr/scripts/rofi-emacs-keybinds", "hypr/scripts/debian-fix-version.sh"), ()),
)


def pruned_managed_files(changes, managed):
    cfg = config_home()
    previous = {Path(path): record for path, record in managed.items()}
    retired = {}
    for roots, selectors in PRUNED_COLLECTIONS:
        collections = tuple(cfg / rel for rel in roots)
        candidates = {path: record for path, record in previous.items() if path not in changes
                      and any(path.is_relative_to(collection) for collection in collections)}
        if not candidates:
            continue
        if any(path.parent.resolve() != path.parent or
               (path.exists() and not (path.is_file() or path.is_symlink())) for path in candidates):
            continue
        local = False
        for rel in selectors:
            path = cfg / rel
            if path.parent.resolve() != path.parent or (
                    path.exists() and not (path.is_file() or path.is_symlink())):
                local = True
                break
            before = snapshot(path)
            if before is None or before == previous.get(path, {}).get("deployed") or before == changes.get(path):
                continue
            if "link" not in before or path.resolve() not in changes:
                local = True
                break
        if local or any(snapshot(path) not in (None, record["deployed"]) for path, record in candidates.items()):
            continue
        retired.update({path: record["original"] for path, record in candidates.items()})
    return retired


def add_tree(changes, source, destination):
    for path in sorted(source.rglob("*")):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            target = os.readlink(path)
            changes[destination / path.relative_to(source)] = link(target)
        elif path.is_file():
            changes[destination / path.relative_to(source)] = image(path.read_bytes(), stat.S_IMODE(path.stat().st_mode))


def link(target):
    return {"link": str(target), "owner": [os.geteuid(), os.getegid()]}


def read_image(source):
    path = Path(source).expanduser()
    if not path.is_file() or path.suffix.lower() not in WALLPAPER_TYPES:
        raise ValueError(f"Select a readable wallpaper image: {path}")
    with path.open("rb") as file:
        data = file.read(128 * 1024**2 + 1)
    if not data or len(data) > 128 * 1024**2:
        raise ValueError("Wallpaper images must be nonempty and at most 128 MiB")
    return image(data, 0o600)


def wallpaper_target(source):
    return Path.home() / "Pictures/wallpapers" / ("cerelac-imported" + Path(source).suffix.lower())


def wallpaper_state(original, target):
    values = json.loads(base64.b64decode(original["data"]))
    values.update(wall=str(target), wallDir=str(target.parent))
    return image((json.dumps(values, indent=4) + "\n").encode(), original["mode"], original["owner"])


def personal_path(path, config, same_rice):
    rel = path.relative_to(config).as_posix() if path.is_relative_to(config) else None
    return bool(
        rel is not None and (
            same_rice and (rel in {f"hypr/{value}" for value in PERSONAL_HYPR}
                           or rel.startswith("hypr/Monitor_Profiles/"))
            or rel.startswith(("hypr/wallpaper_effects/", "hypr/rofi/.current_wallpaper"))
            or rel.split("/")[0] in {"gtk-3.0", "gtk-4.0", "qt5ct", "qt6ct", "kitty", "ghostty", "Thunar",
                                      "mimeapps.list"}
        )
        or path in {Path.home() / ".zshrc", Path.home() / ".zprofile", Path.home() / ".gtkrc-2.0"}
        or path.is_relative_to(xdg("XDG_STATE_HOME", ".local/state") / "rice")
    )


def remove_retired_binding(before):
    if not before or "data" not in before:
        return before
    data = base64.b64decode(before["data"])
    if RETIRED_BINDING not in data:
        return before
    return image(data.replace(RETIRED_BINDING, b""), before["mode"], before["owner"])


def files(env, args):
    if not (CAPTURE / "hypr/hyprland.lua").is_file():
        raise RuntimeError("The captured Lua desktop is missing from this checkout.")
    cfg = config_home()
    home = Path.home()
    changes = {}
    for source in sorted(CAPTURE.iterdir()):
        if source.name == "local-state-rice":
            add_tree(changes, source, xdg("XDG_STATE_HOME", ".local/state") / "rice")
        elif source.name == "systemd-user":
            add_tree(changes, source, cfg / "systemd/user")
        elif source.name in ("zshrc", "zprofile", "gtkrc-2.0"):
            changes[home / f".{source.name}"] = image(source.read_bytes(), 0o644)
        elif source.name == "mimeapps.list":
            data = source.read_bytes()
            if args.skip_aur:
                omitted = [desktop for package, desktop in (
                    ("zen-browser-bin", b"zen.desktop"), ("clash-verge-rev-bin", b"Clash Verge.desktop"),
                ) if package not in args.optional]
                data = b"\n".join(line for line in data.split(b"\n") if not any(name in line for name in omitted))
            changes[cfg / source.name] = image(data, 0o644)
        elif source.is_dir():
            add_tree(changes, source, cfg / source.name)
    add_tree(changes, ROOT / "assets/fonts", data_home() / "fonts/cerelac-rice")
    add_tree(changes, ROOT / "assets/themes", home / ".themes")
    cts_dest = data_home() / "cerelac-rice/scripts/circle-to-search"
    add_tree(changes, ROOT / "scripts/circle-to-search", cts_dest)
    changes[home / ".local/bin/cerelac-circle-to-search"] = link(
        os.path.relpath(cts_dest / "launch", home / ".local/bin")
    )
    for name in ("gtk.css", "gtk-dark.css"):
        source = (CAPTURE / "gtk-4.0" / name).resolve()
        asset = source.relative_to(ROOT / "assets/themes")
        path = cfg / "gtk-4.0" / name
        changes[path] = link(os.path.relpath(home / ".themes" / asset, path.parent))
    for source, target in (
        ("start-cerelac-hyprland", home / ".local/bin/start-cerelac-hyprland"),
        ("cursor.theme", home / ".icons/default/index.theme"),
    ):
        path = ROOT / "scripts" / source
        changes[target] = image(path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
    for name in ("LICENSE", "CREDITS.md"):
        changes[data_home() / "cerelac-rice" / name] = image((ROOT / name).read_bytes(), 0o644)
    checkout = xdg("XDG_STATE_HOME", ".local/state") / "cerelac-rice/checkout"
    changes[checkout] = image((str(ROOT) + "\n").encode(), 0o600)

    # Keep native geometry, scale and workspace rules. Rebind just the captured
    # connector on a target with a different output and no preserved overrides.
    outputs = env["drmOutputs"]
    if outputs and "eDP-1" not in outputs:
        primary = next((name for name in outputs if name.startswith(("eDP-", "LVDS-"))), outputs[0])
        for name in ("monitors.lua", "workspaces.lua"):
            if name == "monitors.lua" and (primary == "Virtual-1" or env.get("virt") == "oracle"):
                continue
            path = cfg / "hypr/UserConfigs" / name
            text = base64.b64decode(changes[path]["data"]).decode()
            text = re.sub(r'((?:output|monitor)\s*=\s*)"eDP-1"', lambda m: m[1] + hypr.lua_string(primary), text)
            changes[path] = image(text.encode(), changes[path]["mode"])

    default_wallpaper = ROOT / "assets/wallpapers/9thcm3X1.png"
    if args.wallpaper:
        value = read_image(args.wallpaper)
        target = wallpaper_target(args.wallpaper)
        changes[target] = value
        changes[cfg / "hypr/wallpaper_effects/.wallpaper_current"] = value
        state = xdg("XDG_STATE_HOME", ".local/state") / "rice/glyph.json"
        changes[state] = wallpaper_state(changes[state], target)
    elif default_wallpaper.is_file():
        target = home / "Pictures/wallpapers" / default_wallpaper.name
        raw = default_wallpaper.read_bytes()
        changes[target] = image(raw, 0o644)
        changes[cfg / "hypr/wallpaper_effects/.wallpaper_current"] = image(raw, 0o600)
        rofi_link = cfg / "hypr/rofi/.current_wallpaper"
        changes[rofi_link] = link(os.path.relpath(target, rofi_link.parent))
        state = xdg("XDG_STATE_HOME", ".local/state") / "rice/glyph.json"
        changes[state] = wallpaper_state(changes[state], target)
    if args.lock_wallpaper:
        changes[cfg / "hypr/wallpaper_effects/.hyprlock_current"] = read_image(args.lock_wallpaper)
    elif not args.wallpaper and default_wallpaper.is_file():
        lock_link = cfg / "hypr/wallpaper_effects/.hyprlock_current"
        changes[lock_link] = link(os.path.relpath(home / "Pictures/wallpapers" / default_wallpaper.name, lock_link.parent))
    return changes


def verify_links(changes):
    for path, item in changes.items():
        if not item or "link" not in item:
            continue
        target = PurePosixPath(item["link"])
        if target.is_absolute():
            if (target == PurePosixPath("/dev/null") or
                    target.parent == SYSTEM_LINK_ROOT and (config_home() / "systemd/user") in path.parents):
                continue
            raise RuntimeError(f"Unapproved absolute link in payload: {path}")
        destination = Path(os.path.normpath(path.parent / target))
        if not destination.is_relative_to(Path.home()) and not destination.is_relative_to(config_home()):
            raise RuntimeError(f"Link leaves the installation tree: {path}")
        if destination not in changes and not destination.exists():
            raise RuntimeError(f"Missing bundled link target: {path} -> {target}")


def verify_config(changes):
    """Verify the captured modules from a scratch home, with no live IPC environment."""
    with tempfile.TemporaryDirectory(prefix="cerelac-rice-validation-") as tmp:
        home = Path(tmp)
        config = home / ".config"
        runtime = home / "run"
        runtime.mkdir(mode=0o700)
        target_root = config_home() / "hypr"
        staged = config / "hypr"
        shutil.copytree(CAPTURE / "hypr", staged, symlinks=True)
        for path, item in changes.items():
            if not path.is_relative_to(target_root) or not item or "data" not in item or path.suffix != ".lua":
                continue
            target = staged / path.relative_to(target_root)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(base64.b64decode(item["data"]))
        for binary in ("Hyprland", "luac"):
            if not shutil.which(binary):
                raise RuntimeError(f"{binary} is required for configuration validation")
        for path in staged.rglob("*.lua"):
            command("luac", "-p", path, timeout=15)
        verify_env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home),
                      "XDG_CONFIG_HOME": str(config), "XDG_RUNTIME_DIR": str(runtime),
                      "XDG_CACHE_HOME": str(home / ".cache"), "XDG_STATE_HOME": str(home / ".state")}
        hypr.verify_config(staged / "hyprland.lua", verify_env)
        cache = runtime / "kooldots-keybinds.txt"
        if not cache.is_file() or not cache.stat().st_size:
            raise RuntimeError("The KoolDots Lua verifier did not produce its keybinding cache.")
