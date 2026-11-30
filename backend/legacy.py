"""Audited shortcuts into the installed KoolDots providers."""
import os
import shlex
import shutil
import subprocess

from .common import config_home

GROUPS = {
    "Default applications": [
        ("Manage User Defaults", "RofiUserDefaults.sh"),
        ("Edit User Defaults", "@UserConfigs/user_defaults.lua"),
    ],
    "Keybindings": [
        ("Edit User Keybinds", "@UserConfigs/user_keybinds.lua"),
        ("Edit System Default Keybinds", "@configs/system_keybinds.lua"),
        ("Search legacy bindings", "KeyBinds.sh"),
    ],
    "Windows": [
        ("Edit User Window Rules", "@UserConfigs/user_window_rules.lua"),
        ("Edit User Layer Rules", "@UserConfigs/user_layer_rules.lua"),
        ("Edit System Default Window Rules", "@configs/system_window_rules.lua"),
        ("Edit System Default Layer Rules", "@configs/system_layer_rules.lua"),
    ],
    "Workspaces": [("Select Hyprview Layout", "select-hyprview-layout.sh")],
    "Startup applications": [
        ("Edit User Startup Apps", "@UserConfigs/user_startup.lua"),
        ("Edit System Default Startup Apps", "@configs/system_startup.lua"),
    ],
    "Appearance": [
        ("Edit User Decorations", "@UserConfigs/user_decorations.lua"),
    ],
    "Icons and cursors": [
        ("GTK Settings", "=nwg-look"),
        ("Qt 5 Settings", "=qt5ct"),
        ("Qt 6 Settings", "=qt6ct"),
    ],
    "Animations": [
        ("Choose Hyprland Animations", "Animations.sh"),
        ("Edit User Animations", "@UserConfigs/user_animations.lua"),
    ],
    "Input devices": [("Edit User Laptop Settings", "@UserConfigs/user_laptops.lua")],
    "Status bar": [
        ("Choose Waybar Layout", "WaybarLayout.sh"),
        ("Choose Waybar Style", "WaybarStyles.sh"),
        ("Toggle Waybar Weather Units", "Toggle-weather-waybar-units.sh"),
        ("Toggle Waybar Clock Format", "ToggleWaybarTime.sh"),
    ],
    "Displays": [
        ("Edit User Monitor Config", "@UserConfigs/monitors.lua"),
        ("Choose Monitor Profiles", "MonitorProfiles.sh"),
        ("Arrange Monitors", "!Arrange Monitors (nwg-displays)"),
    ],
    "Lock screen": [("Set Hyprlock Wallpaper", "HyprlockWallpaperSelect.sh")],
    "Application launcher": [("Choose Rofi Theme", "RofiThemeSelector.sh")],
    "Notifications": [("Choose SwayNC Theme", "RofiSwayncTheme.sh")],
    "Wallpaper": [
        ("Choose Wallpaper Effects", ":WallpaperEffects.sh"),
        ("Legacy Wallpaper Selection", ":WallpaperSelect.sh"),
        ("Set SDDM Wallpaper", "!Set SDDM Wallpaper"),
    ],
    "Themes": [
        ("Choose Kitty Theme", "Kitty_themes.sh"),
        ("Choose Ghostty Theme", "Ghostty_themes.sh"),
        ("Choose Wlogout Theme", "RofiWlogoutTheme.sh"),
        ("Choose Wlogout Wallpaper", "RofiWlogoutWallust.sh"),
        ("Change Starship Prompt", "ChangeStarshipPrompt.sh"),
        ("KoolDots Global Themes", "ThemeChanger.sh"),
    ],
    "Advanced configuration": [
        ("Edit User Environment Variables", "@UserConfigs/user_env.lua"),
        ("Edit User Settings", "@UserConfigs/user_settings.lua"),
        ("Edit System Default Settings", "@configs/system_settings.lua"),
        ("Toggle Legacy Game Mode", "GameMode.sh"),
        ("Rainbow Borders Mode", "!Rainbow Borders Mode"),
        ("Open Original Settings Menu", "Kool_Quick_Settings.sh"),
    ],
}


def target(spec):
    hypr = config_home() / "hypr"
    if spec.startswith("="):
        return shutil.which(spec[1:])
    if spec.startswith("@"):
        return hypr / spec[1:]
    if spec.startswith("!"):
        return hypr / "scripts/Kool_Quick_Settings.sh"
    if spec.startswith(":"):
        return hypr / "UserScripts" / spec[1:]
    return hypr / "scripts" / spec


def available(spec):
    path = target(spec)
    if not path or not os.path.isfile(path):
        return False
    if spec == "!Arrange Monitors (nwg-displays)" and not shutil.which("nwg-displays"):
        return False
    return True


def inventory():
    return [
        {"category": category, "id": f"{category}/{index}", "label": title,
         "available": available(spec), "confirm": spec == "!Set SDDM Wallpaper"}
        for category, items in GROUPS.items()
        for index, (title, spec) in enumerate(items)
    ]


def activate(identity, confirmed=False):
    group, index = identity.rsplit("/", 1)
    _, spec = GROUPS[group][int(index)]
    if not available(spec):
        raise RuntimeError("The legacy action is unavailable. Its installed script or dependency is missing.")
    path = str(target(spec))
    if spec.startswith("@"):
        editor = shlex.split(os.environ.get("VISUAL") or os.environ.get("EDITOR") or "nano")
        if os.path.basename(editor[0]) in {"nano", "vim", "nvim", "vi", "hx", "micro", "emacs-nox"}:
            terminal = shlex.split(os.environ.get("TERMINAL") or "kitty")
            argv = [*terminal, "-e", *editor, path]
        else:
            argv = [*editor, path]
    elif spec.startswith("!"):
        if spec == "!Set SDDM Wallpaper" and not confirmed:
            raise ValueError("The SDDM wallpaper action can ask for administrative access. Confirm it first.")
        text = target(spec).read_text()
        boundary = "# Check if rofi is already running"
        if text.count(boundary) != 1 or "\nhandle_choice() {" not in text:
            raise RuntimeError("This version of the legacy settings script needs its original menu.")
        argv = ["bash", "-c", text.split(boundary)[0] + '\nhandle_choice "$1" "$(get_context_monitor_name)"',
                path, spec[1:]]
    elif spec.startswith("=") or os.access(path, os.X_OK):
        argv = [path]
    else:
        argv = ["bash", path]
    subprocess.Popen(argv, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
