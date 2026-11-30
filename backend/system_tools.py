"""Real desktop controls for fonts, icons, cursors, defaults, audio, connectivity, and diagnostics."""
import configparser
import os
import re
import shutil
import subprocess
from pathlib import Path

from . import hypr, preferences, styles, wallpaper
from .common import atomic_write, command, config_home, data_home, state_home, read_json


def _scan_dirs(bases, predicate):
    found = set()
    for base in bases:
        if not base.is_dir():
            continue
        for entry in base.iterdir():
            if entry.is_dir() and predicate(entry):
                found.add(entry.name)
    return sorted(found)


def theme_resources():
    home = Path.home()
    theme_dirs = [home / ".themes", data_home() / "themes", Path("/usr/share/themes")]
    icon_dirs = [home / ".icons", data_home() / "icons", Path("/usr/share/icons")]
    gtk_themes = _scan_dirs(theme_dirs, lambda p: (p / "gtk-3.0").is_dir() or (p / "gtk-4.0").is_dir())
    icon_themes = _scan_dirs(icon_dirs, lambda p: (p / "index.theme").is_file())
    cursor_themes = _scan_dirs(icon_dirs, lambda p: (p / "cursors").is_dir())
    fonts = []
    if shutil.which("fc-list"):
        res = command("fc-list", ":", "family", check=False, timeout=8)
        if not res.returncode:
            families = {part.strip() for line in res.stdout.splitlines() for part in line.split(",") if part.strip()}
            fonts = sorted(families)[:300]
    current_fonts = {}
    if shutil.which("fc-match"):
        for alias in ("sans", "serif", "monospace"):
            res = command("fc-match", alias, check=False, timeout=4)
            current_fonts[alias] = res.stdout.strip() if not res.returncode else ""
    return {
        "gtkThemes": gtk_themes,
        "iconThemes": icon_themes,
        "cursorThemes": cursor_themes,
        "fonts": fonts,
        "currentFonts": current_fonts,
    }


def kool_catalogs():
    hypr_dir = config_home() / "hypr"
    return {
        "waybarLayouts": sorted(p.name for p in (hypr_dir / "waybar/configs").glob("*") if p.is_file())
        if (hypr_dir / "waybar/configs").is_dir() else [],
        "waybarStyles": sorted(p.name for p in (hypr_dir / "waybar/style").glob("*.css") if p.is_file())
        if (hypr_dir / "waybar/style").is_dir() else [],
        "swayncThemes": sorted(p.name for p in (config_home() / "swaync/themes").glob("*") if p.is_dir())
        if (config_home() / "swaync/themes").is_dir() else [],
        "animationPresets": sorted(p.stem for p in (hypr_dir / "animations").glob("*.lua") if p.is_file())
        if (hypr_dir / "animations").is_dir() else [],
        "monitorProfiles": sorted(p.stem for p in (hypr_dir / "Monitor_Profiles").glob("*.lua") if p.is_file())
        if (hypr_dir / "Monitor_Profiles").is_dir() else [],
        "starshipPrompts": sorted(p.stem for p in (config_home() / "starship").glob("*.toml") if p.is_file())
        if (config_home() / "starship").is_dir() else [],
        "kittyThemes": sorted(p.stem for p in (hypr_dir / "UserConfigs/kitty-themes").glob("*.conf") if p.is_file())
        if (hypr_dir / "UserConfigs/kitty-themes").is_dir() else [],
        "ghosttyThemes": sorted(p.name for p in (config_home() / "ghostty/themes").glob("*") if p.is_file())
        if (config_home() / "ghostty/themes").is_dir() else [],
        "wlogoutThemes": sorted(p.name for p in (config_home() / "wlogout/themes").glob("*") if p.is_dir())
        if (config_home() / "wlogout/themes").is_dir() else [],
    }


def apply_appearance(settings):
    """Apply GTK, icon, cursor, and font preferences atomically."""
    gtk_theme = settings.get("gtkTheme", "")
    icon_theme = settings.get("iconTheme", "")
    cursor_theme = settings.get("cursorTheme", "")
    cursor_size = int(settings.get("cursorSize") or 24)
    font_sans = settings.get("fontSans", "")
    color_scheme = settings.get("colorScheme", "")

    if shutil.which("gsettings"):
        pairs = []
        if gtk_theme:
            pairs.append(("gtk-theme", gtk_theme))
        if icon_theme:
            pairs.append(("icon-theme", icon_theme))
        if cursor_theme:
            pairs.append(("cursor-theme", cursor_theme))
        if cursor_size:
            pairs.append(("cursor-size", str(cursor_size)))
        if font_sans:
            pairs.append(("font-name", f"{font_sans} 11"))
        if color_scheme in ("prefer-dark", "prefer-light", "default"):
            pairs.append(("color-scheme", color_scheme))
        for key, val in pairs:
            command("gsettings", "set", "org.gnome.desktop.interface", key, val, check=False, timeout=5)

    for folder in ("gtk-3.0", "gtk-4.0"):
        ini_path = config_home() / folder / "settings.ini"
        parser = configparser.ConfigParser()
        parser.optionxform = str
        if ini_path.is_file():
            parser.read(ini_path, encoding="utf-8")
        if "Settings" not in parser:
            parser["Settings"] = {}
        sec = parser["Settings"]
        if gtk_theme:
            sec["gtk-theme-name"] = gtk_theme
        if icon_theme:
            sec["gtk-icon-theme-name"] = icon_theme
        if cursor_theme:
            sec["gtk-cursor-theme-name"] = cursor_theme
        if cursor_size:
            sec["gtk-cursor-theme-size"] = str(cursor_size)
        if font_sans:
            sec["gtk-font-name"] = f"{font_sans} 11"
        if color_scheme:
            sec["gtk-application-prefer-dark-theme"] = "1" if color_scheme == "prefer-dark" else "0"
        from io import StringIO
        buf = StringIO()
        parser.write(buf, space_around_delimiters=False)
        atomic_write(ini_path, buf.getvalue().encode("utf-8"), mode=0o644)

    if cursor_theme and hypr.connected():
        command("hyprctl", "setcursor", cursor_theme, str(cursor_size), check=False, timeout=4)
    return settings


def apply_defaults(defaults):
    """Apply default application choices to mimeapps.list / KoolDots user_defaults.lua."""
    terminal = defaults.get("terminal", "").strip()
    browser = defaults.get("browser", "").strip()
    file_mgr = defaults.get("fileManager", "").strip()
    editor = defaults.get("editor", "").strip()
    visual = defaults.get("visual", "").strip()

    if browser and shutil.which("xdg-settings") and browser.endswith(".desktop"):
        command("xdg-settings", "set", "default-web-browser", browser, check=False, timeout=5)
    if file_mgr and shutil.which("xdg-mime") and file_mgr.endswith(".desktop"):
        command("xdg-mime", "default", file_mgr, "inode/directory", check=False, timeout=5)

    user_defaults = config_home() / "hypr/UserConfigs/user_defaults.lua"
    if user_defaults.is_file() and not user_defaults.is_symlink():
        lines = user_defaults.read_text().splitlines()
        updates = {}
        if terminal:
            updates["term"] = terminal
        if editor:
            updates["edit"] = editor
        if visual:
            updates["visual"] = visual
        if file_mgr:
            updates["files"] = file_mgr.removesuffix(".desktop")
        if browser:
            updates["browser"] = browser.removesuffix(".desktop")
        if updates:
            new_lines = []
            handled = set()
            for line in lines:
                matched = False
                for key, val in updates.items():
                    if re.match(rf"^\s*KOOLDOTS_DEFAULTS\.{key}\s*=", line):
                        new_lines.append(f'KOOLDOTS_DEFAULTS.{key} = {hypr.lua_string(val)}')
                        handled.add(key)
                        matched = True
                        break
                if not matched:
                    new_lines.append(line)
            for key, val in updates.items():
                if key not in handled:
                    new_lines.append(f'KOOLDOTS_DEFAULTS.{key} = {hypr.lua_string(val)}')
            atomic_write(user_defaults, ("\n".join(new_lines) + "\n").encode("utf-8"), mode=0o644)
    return defaults


def status_snapshot():
    wifi_state = "unavailable"
    bt_state = "unavailable"
    power_profile = "unavailable"
    volume_text = "unavailable"
    if shutil.which("nmcli"):
        res = command("nmcli", "radio", "wifi", check=False, timeout=4)
        wifi_state = res.stdout.strip() if not res.returncode else "unknown"
    if shutil.which("bluetoothctl"):
        res = command("bluetoothctl", "show", check=False, timeout=4)
        bt_state = "on" if "Powered: yes" in res.stdout else "off"
    if shutil.which("powerprofilesctl"):
        res = command("powerprofilesctl", "get", check=False, timeout=4)
        power_profile = res.stdout.strip() if not res.returncode else "unknown"
    if shutil.which("wpctl"):
        res = command("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@", check=False, timeout=4)
        volume_text = res.stdout.strip() if not res.returncode else "unknown"
    return {
        "wifi": wifi_state,
        "bluetooth": bt_state,
        "powerProfile": power_profile,
        "volume": volume_text,
        "wallpaperBackends": wallpaper.available_backends(),
    }


def diagnostics():
    prefs = preferences.read()
    parts = styles.composition(prefs)
    return {
        "hyprlandConnected": hypr.connected(),
        "configErrors": hypr.config_errors() if hypr.connected() else ["No Hyprland connection"],
        "configuration": str(config_home() / "hypr"),
        "projectConfig": str(config_home() / "cerelac-rice"),
        "state": str(state_home()),
        "profile": styles.profile(),
        "activeStyle": prefs["style"],
        "providers": parts,
        "missingDependencies": styles.missing_dependencies(prefs),
        "nothingShellRunning": styles.instance(styles.DESKTOP),
        "notificationOwnerActive": styles.notification_owner(),
        "wallpaperBackends": wallpaper.available_backends(),
        "lastStartup": read_json(state_home() / "last-start.json"),
        "legacyLogDir": str(state_home()),
    }
