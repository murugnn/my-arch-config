"""Exercise the portable profile in a disposable Hyprland session."""
from copy import deepcopy
from pathlib import Path
import json
import os
import subprocess
import time


def invoke(*args):
    result = subprocess.run(args, text=True, capture_output=True, timeout=75)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stdout.strip()} {result.stderr.strip()}")
    return result.stdout.strip()


def data_location():
    override = Path(os.environ.get("XDG_DATA_HOME", ""))
    home = override if override.is_absolute() else Path.home() / ".local/share"
    return home / "cerelac-rice"


def main():
    root = data_location()
    tool = root / "bin/cerelac-rice"
    config = root / "config/quickshell"
    settings = config / "SettingsShell.qml"
    desktop = config / "DesktopShell.qml"

    def api(action, payload=None):
        return json.loads(invoke(tool, "api", action, json.dumps(payload or {})))["result"]

    def ipc(path, target, action):
        return invoke("qs", "ipc", "--path", path, "call", target, action)

    state = api("state")
    if state["profile"] != "portable" or not state["hyprland"]:
        raise RuntimeError("A disposable portable installation running Hyprland is required")

    original = state["preferences"]
    if original["style"] != "classic":
        raise RuntimeError("Start the session with the portable Classic profile")
    binding = {"id": "session-smoke-test", "chord": "SUPER + F8", "command": "true",
               "description": "Session smoke test", "duplicate": False, "enabled": True}
    draft = deepcopy(original)
    draft["style"] = "nothing"
    draft["options"]["rounding"] = 23
    draft["bindings"].append(binding)

    timestamp = time.monotonic()
    invoke(tool, "settings")
    print(f"Settings IPC startup: {time.monotonic() - timestamp:.3f} s", flush=True)
    assert ipc(settings, "settings", "shown") == "true"
    assert ipc(desktop, "desktop", "ping") == "true"
    for _ in range(3):
        ipc(settings, "settings", "hide")
        ipc(settings, "settings", "openWindow")
    invoke(tool, "launcher")
    invoke(tool, "quick")
    invoke("notify-send", "-t", "1000", "cerelac-rice Classic smoke test")

    try:
        assert api("apply", {"value": draft, "expected": original}) == draft
        assert int(json.loads(invoke("hyprctl", "-j", "getoption", "decoration:rounding"))["int"]) == 23
        assert any(row.get("id") == binding["id"] for row in api("bindings"))
        invoke(tool, "launcher")
        invoke(tool, "quick")
        invoke("notify-send", "-t", "1000", "cerelac-rice Nothing smoke test")
        assert api("undo")["style"] == "classic"
        assert api("redo")["style"] == "nothing"
        assert not any(json.loads(invoke("hyprctl", "-j", "configerrors")))
        print(invoke("ps", "-C", "qs,quickshell", "-o", "pid,rss,time,comm"), flush=True)
    finally:
        current = api("state")["preferences"]
        if current != original:
            api("apply", {"value": original, "expected": current})
    print("Verified settings IPC, launchers, notifications, live settings, shortcuts, and style undo/redo")


if __name__ == "__main__":
    main()
