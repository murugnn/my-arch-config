"""Provider declarations, dependency checks, and live activation for Classic, Nothing, and Custom styles."""
import json
import os
import shutil
import subprocess
import time

from .common import ROOT, command, config_home, data_home, project_config, read_json, state_home

SETTINGS = ROOT / "config/quickshell/SettingsShell.qml"
DESKTOP = ROOT / "config/quickshell/nothing/shell.qml"
NOTHING_LOCK = ROOT / "config/quickshell/nothing/lock.qml"
CAPABILITIES = {
    "bar": ("classic", "nothing", "off"),
    "notifications": ("classic", "nothing", "off"),
    "launcher": ("classic", "nothing", "rofi", "off"),
    "control": ("classic", "nothing", "off"),
    "glyph": ("nothing", "off"),
    "widgets": ("nothing", "off"),
    "dock": ("nothing", "off"),
    "lock": ("classic", "nothing"),
}
STYLES = {
    "classic": {
        "bar": "classic", "notifications": "classic", "launcher": "classic",
        "control": "classic", "glyph": "off", "widgets": "off", "dock": "off", "lock": "classic",
    },
    "nothing": {
        "bar": "nothing", "notifications": "nothing", "launcher": "nothing",
        "control": "nothing", "glyph": "nothing", "widgets": "nothing", "dock": "off", "lock": "nothing",
    },
}
SHELL_CAPABILITIES = ("bar", "notifications", "launcher", "control", "glyph", "widgets", "dock")


def profile():
    return read_json(project_config() / "install.json", {"profile": "portable"})["profile"]


def composition(prefs):
    if prefs["style"] == "custom":
        return prefs["components"]
    return STYLES[prefs["style"]]


def ipc(path, target, operation, *args):
    return command("qs", "ipc", "-p", path, "call", target, operation, *args, check=False, timeout=14)


def instance(path):
    listing = command("qs", "list", "--json", "--path", path, check=False, timeout=8)
    output = listing.stdout.strip()
    if listing.returncode or not output or output.startswith("No running instances"):
        return False
    return bool(json.loads(output))


def stop(path):
    if not instance(path):
        return
    command("qs", "kill", "-p", path, check=False, timeout=5)
    for _ in range(25):
        if not instance(path):
            return
        time.sleep(0.1)
    raise RuntimeError(f"The shell instance did not stop: {path.name}")


def private_log(filename, flags):
    return os.open(filename, flags | os.O_NOFOLLOW, 0o600)


def start(path):
    if instance(path):
        return
    state = state_home()
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    log_path = state / f"{path.stem}.log"
    with open(log_path, "wb", opener=private_log) as log:
        process = subprocess.Popen(
            ["qs", "--no-duplicate", "--path", path], start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
        )
    deadline = time.monotonic() + 22
    while time.monotonic() < deadline:
        if instance(path):
            return
        if process.poll() is not None:
            break
        time.sleep(0.2)
    if process.poll() is None:
        process.terminate()
        process.wait(timeout=5)
    raise RuntimeError(f"The {path.stem} shell did not start. See {log_path}")


def settings_window():
    if not shutil.which("qs"):
        raise RuntimeError("Quickshell is required to open settings")
    start(SETTINGS)
    result = ipc(SETTINGS, "settings", "openWindow")
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "The settings window did not open")


def legacy_paths():
    folder = config_home() / "quickshell/glyph-launcher"
    return [folder / name for name in ("shell.qml", "minimal.qml")]


def session_components(prefs):
    parts = composition(prefs)
    return {name: parts[name] for name in SHELL_CAPABILITIES if parts.get(name, "off") != "off"}


def needs_nothing_shell(parts):
    return any(parts.get(name) == "nothing" for name in SHELL_CAPABILITIES)


def missing_dependencies(prefs):
    parts = composition(prefs)
    missing = []
    if needs_nothing_shell(parts) or parts.get("lock") == "nothing":
        if not shutil.which("qs"):
            missing.append("quickshell")
    if parts.get("bar") == "classic" and not shutil.which("waybar"):
        missing.append("waybar")
    if parts.get("notifications") == "classic" and not shutil.which("swaync"):
        missing.append("swaync")
    if parts.get("launcher") in ("classic", "rofi") and not shutil.which("rofi"):
        missing.append("rofi")
    if parts.get("lock") == "classic" and not shutil.which("hyprlock"):
        missing.append("hyprlock")
    return list(dict.fromkeys(missing))


def require_compatible(prefs):
    desired = session_components(prefs)
    missing = missing_dependencies(prefs)
    if missing:
        raise RuntimeError(f"Missing required dependencies for this style: {', '.join(missing)}")
    return desired


def notification_owner():
    result = command("busctl", "--user", "call", "org.freedesktop.DBus", "/org/freedesktop/DBus",
                     "org.freedesktop.DBus", "NameHasOwner", "s", "org.freedesktop.Notifications", check=False)
    return result.stdout.strip() == "b true"


def _stop_legacy_glyph():
    for path in legacy_paths():
        if path.exists():
            stop(path)
    command("pkill", "-f", "quickshell/glyph-launcher", check=False, timeout=4)


def _stop_waybar():
    for proc in ("waybar", r"\.waybar-wrapped", "waybar-weather"):
        command("pkill", "-x", proc, check=False, timeout=4)


def _start_waybar():
    _stop_waybar()
    script = config_home() / "hypr/scripts/WaybarStartup.sh"
    if script.is_file():
        subprocess.Popen(["bash", str(script)], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif shutil.which("waybar"):
        subprocess.Popen(["waybar"], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _dbus_service_dir():
    return data_home() / "dbus-1/services"


def _mask_swaync():
    if shutil.which("systemctl"):
        command("systemctl", "--user", "mask", "swaync.service", check=False, timeout=5)
        command("systemctl", "--user", "stop", "swaync.service", check=False, timeout=5)
    svc_dir = _dbus_service_dir()
    svc_dir.mkdir(parents=True, exist_ok=True)
    for name in ("org.erikreider.swaync.service", "org.erikreider.swaync.cc.service"):
        link = svc_dir / name
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to("/dev/null")
    command("pkill", "-x", "swaync-client", check=False, timeout=4)
    command("pkill", "-x", "swaync", check=False, timeout=4)
    for _ in range(20):
        if command("pgrep", "-x", "swaync", check=False, timeout=2).returncode != 0:
            return
        time.sleep(0.05)
    command("pkill", "-9", "-x", "swaync", check=False, timeout=4)


def _unmask_and_start_swaync():
    svc_dir = _dbus_service_dir()
    for name in ("org.erikreider.swaync.service", "org.erikreider.swaync.cc.service"):
        link = svc_dir / name
        if link.is_symlink() and os.readlink(link) == "/dev/null":
            link.unlink()
    if shutil.which("systemctl"):
        command("systemctl", "--user", "unmask", "swaync.service", check=False, timeout=5)
        res = command("systemctl", "--user", "start", "swaync.service", check=False, timeout=5)
        if res.returncode == 0:
            return
    if shutil.which("swaync") and command("pgrep", "-x", "swaync", check=False, timeout=2).returncode != 0:
        subprocess.Popen(["swaync"], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _sync_external_bar_mode(parts):
    # Keep KoolDots state file aligned if present
    rice_dir = state_home().parent / "rice"
    if rice_dir.is_dir():
        mode = "glyph" if parts.get("bar") == "nothing" else "waybar"
        (rice_dir / "bar-mode").write_text(f"{mode}\n")


def reconcile(prefs):
    """Activate Classic, Nothing, or Custom providers with service conflict prevention and rollback."""
    parts = composition(prefs)
    require_compatible(prefs)
    want_nothing = needs_nothing_shell(parts)

    # 1. Stop conflicting services before starting replacements
    if parts.get("notifications") != "classic":
        _mask_swaync()
    if parts.get("bar") != "classic":
        _stop_waybar()
    _stop_legacy_glyph()

    # 2. Restart or stop the Nothing Quickshell instance
    if instance(DESKTOP):
        stop(DESKTOP)

    if want_nothing:
        if parts.get("notifications") == "nothing" and notification_owner():
            raise RuntimeError("Another notification daemon still owns org.freedesktop.Notifications")
        start(DESKTOP)
        try:
            if parts.get("notifications") == "nothing":
                for _ in range(60):
                    if notification_owner():
                        break
                    time.sleep(0.1)
                else:
                    raise RuntimeError("The Nothing notification provider did not register")
            deadline = time.monotonic() + 20
            detail = "no response"
            while time.monotonic() < deadline:
                try:
                    result = ipc(DESKTOP, "desktop", "ping")
                except subprocess.TimeoutExpired:
                    detail = "IPC timed out"
                else:
                    if not result.returncode and result.stdout.strip() == "true":
                        break
                    detail = result.stderr.strip() or result.stdout.strip() or "no response"
                time.sleep(0.25)
            else:
                raise RuntimeError(f"The Nothing desktop shell did not answer its health check: {detail}")
        except BaseException:
            stop(DESKTOP)
            raise

    # 3. Start Classic services when selected
    if parts.get("bar") == "classic":
        _start_waybar()
    if parts.get("notifications") == "classic":
        _unmask_and_start_swaync()

    _sync_external_bar_mode(parts)


def launch(component):
    from . import preferences, rofi
    prefs = preferences.read()
    parts = composition(prefs)

    if component == "lock":
        if parts.get("lock") == "nothing" and NOTHING_LOCK.is_file() and shutil.which("qs"):
            subprocess.Popen(["qs", "-p", str(NOTHING_LOCK)], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        if shutil.which("hyprlock"):
            subprocess.Popen(["hyprlock"], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        raise RuntimeError("No lock screen provider is available")

    if component == "launcher":
        mode = parts.get("launcher", "off")
        if mode == "nothing":
            if not instance(DESKTOP):
                start(DESKTOP)
            res = ipc(DESKTOP, "desktop", "launcher")
            if not res.returncode and res.stdout.strip() == "true":
                return
        elif mode == "classic":
            script = config_home() / "hypr/scripts/RofiLauncher.sh"
            if script.is_file():
                subprocess.Popen(["bash", str(script)], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            rofi.launch(prefs["rofiTheme"])
            return
        elif mode == "rofi":
            rofi.launch(prefs["rofiTheme"])
            return

    if component in ("quick", "notifications"):
        target_mode = parts.get("control" if component == "quick" else "notifications", "off")
        if target_mode == "nothing":
            if not instance(DESKTOP):
                start(DESKTOP)
            res = ipc(DESKTOP, "desktop", component)
            if not res.returncode and res.stdout.strip() == "true":
                return
        elif target_mode == "classic" and shutil.which("swaync-client"):
            subprocess.Popen(["swaync-client", "-t", "-sw"], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return

    if component in ("power", "cal", "overview", "clip", "charms", "wall", "shot", "deck"):
        if instance(DESKTOP):
            res = ipc(DESKTOP, "desktop", component)
            if not res.returncode:
                return
        if component == "power":
            wlogout = config_home() / "hypr/scripts/Wlogout.sh"
            if wlogout.is_file():
                subprocess.Popen(["bash", str(wlogout)], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return

    if instance(DESKTOP):
        result = ipc(DESKTOP, "desktop", component)
        if not result.returncode and result.stdout.strip() == "true":
            return
    if profile() == "kooldots":
        for path in legacy_paths():
            target = {"launcher": "launcher", "quick": "quick", "notifications": "quick"}.get(component)
            if target and instance(path) and not ipc(path, target, "open").returncode:
                return
    raise RuntimeError(f"No provider for {component}")
