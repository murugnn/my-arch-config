"""Provider declarations and activation for project and recognized legacy instances."""
import json
import os
import shutil
import subprocess
import time

from . import hypr
from .common import ROOT, command, config_home, project_config, read_json, state_home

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
    command("qs", "kill", "-p", path, timeout=5)
    for _ in range(25):
        if not instance(path):
            return
        time.sleep(0.1)
    raise RuntimeError(f"The shell instance did not stop: {path.name}")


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


def private_log(filename, flags):
    return os.open(filename, flags | os.O_NOFOLLOW, 0o600)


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
            for _ in range(60):
                if notification_owner():
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("The project notification provider did not register")
        deadline = time.monotonic() + 20
        detail = "no response"
        while time.monotonic() < deadline:
            try:
                result = ipc(DESKTOP, "desktop", "ping")
            except subprocess.TimeoutExpired:
                detail = "IPC timed out"
            else:
                if not result.returncode and result.stdout.strip() == "true":
                    return
                detail = result.stderr.strip() or result.stdout.strip() or "no response"
            time.sleep(0.25)
        raise RuntimeError(f"The desktop shell did not answer its health check: {detail}")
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
