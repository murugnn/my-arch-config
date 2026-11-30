"""Provider declarations and activation for project and recognized legacy instances."""
import shutil
import subprocess
import time

from . import hypr
from .common import ROOT, command, config_home, project_config, read_json

SETTINGS = ROOT / "config/quickshell/SettingsShell.qml"
DESKTOP = ROOT / "config/quickshell/DesktopShell.qml"
CAPABILITIES = {
    "bar": ("classic", "nothing", "off"),
    "notifications": ("classic", "nothing", "off"),
    "launcher": ("classic", "nothing", "rofi", "off"),
    "control": ("classic", "nothing", "off"),
    "glyph": ("nothing", "off"),
    "dock": ("nothing", "off"),
}
STYLES = {
    "classic": {name: ("classic" if "classic" in choices else "off")
                for name, choices in CAPABILITIES.items()},
    "nothing": {"bar": "nothing", "notifications": "nothing", "launcher": "nothing",
                "control": "nothing", "glyph": "nothing", "dock": "off"},
}


def profile():
    return read_json(project_config() / "install.json", {"profile": "portable"})["profile"]


def composition(prefs):
    if prefs["style"] == "custom":
        return prefs["components"]
    return STYLES[prefs["style"]]


def ipc(path, target, operation, *args):
    return command("qs", "ipc", "-p", path, "call", target, operation, *args, check=False, timeout=3)


def instance(path):
    return command("qs", "ipc", "-p", path, "show", check=False, timeout=3).returncode == 0


def stop(path):
    if not instance(path):
        return
    command("qs", "kill", "-p", path, timeout=5)
    for _ in range(25):
        if not instance(path):
            return
        time.sleep(0.1)
    raise RuntimeError(f"The shell instance did not stop: {path.name}")


def start(path):
    if not instance(path):
        command("qs", "-n", "-d", "-p", path, timeout=7)
    for _ in range(30):
        if instance(path):
            return
        time.sleep(0.1)
    raise RuntimeError(f"The shell instance did not start: {path.name}")


def settings_window():
    if not shutil.which("qs"):
        raise RuntimeError("Quickshell is required to open settings")
    start(SETTINGS)
    result = ipc(SETTINGS, "settings", "show")
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "The settings window did not open")


def legacy_paths():
    folder = config_home() / "quickshell/glyph-launcher"
    return [folder / name for name in ("shell.qml", "minimal.qml")]


def session_components(prefs):
    parts = composition(prefs)
    external = profile() != "portable"
    return {name: value for name, value in parts.items() if value in ("nothing", "rofi") or
            value == "classic" and not external}


def notification_owner():
    result = command("busctl", "--user", "call", "org.freedesktop.DBus", "/org/freedesktop/DBus",
                     "org.freedesktop.DBus", "NameHasOwner", "s", "org.freedesktop.Notifications")
    return result.stdout.strip() == "b true"


def require_compatible(prefs):
    desired = session_components(prefs)
    if profile() != "portable" and desired.get("notifications"):
        raise RuntimeError("Existing notification providers own the D-Bus name. Select Classic notifications in a Custom preset.")
    if profile() != "portable" and desired.get("bar"):
        raise RuntimeError("An existing desktop owns its bar. Select Classic bar in a Custom preset.")
    if desired.get("launcher") == "rofi" and not shutil.which("rofi"):
        raise RuntimeError("Install the Arch rofi package to activate that launcher provider.")
    return desired


def reconcile(prefs):
    """Activate project providers with a verified IPC readiness check."""
    desired = require_compatible(prefs)
    if not desired:
        stop(DESKTOP)
        return
    was_running = instance(DESKTOP)
    if was_running:
        stop(DESKTOP)
    if desired.get("notifications") and notification_owner():
        raise RuntimeError("An existing notification provider is active on this session")
    start(DESKTOP)
    try:
        if desired.get("notifications"):
            for _ in range(30):
                if notification_owner():
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("The project notification provider did not register")
        result = ipc(DESKTOP, "desktop", "ping")
        if result.returncode or result.stdout.strip() != "true":
            raise RuntimeError("The desktop shell did not answer its health check")
    except BaseException:
        stop(DESKTOP)
        raise


def launch(component):
    if instance(DESKTOP):
        result = ipc(DESKTOP, "desktop", component)
        if not result.returncode and result.stdout.strip() == "true":
            return
    if profile() == "kooldots":
        for path in legacy_paths():
            target = {"launcher": "launcher", "quick": "quick", "notifications": "quick"}.get(component)
            if target and instance(path) and not ipc(path, target, "open").returncode:
                return
    if component == "launcher" and shutil.which("rofi"):
        subprocess.Popen(["rofi", "-show", "drun"], start_new_session=True)
        return
    raise RuntimeError(f"No provider for {component}")
