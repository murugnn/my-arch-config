"""Install or restore one Glyph login theme without switching system services."""
import argparse
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from backend.common import ROOT, locked, read_json
from backend.transaction import entries, image, rollback, snapshot, transact

THEMES = ROOT / "assets/login"
GLYPH = ROOT / "config/classic/quickshell/glyph"
FONTS = ROOT / "assets/fonts/glyph-nothing"
CHOICES = ("lock", "dial", "sddm", "restore")


def source(path):
    if path.resolve() != path or not path.is_file():
        raise RuntimeError(f"Expected a regular bundled file at {path}")
    return image(path.read_bytes(), 0o644)


def lock_view(text):
    rewrites = {
        "WlSessionLockSurface {": "Item {",
        'text: Quickshell.env("USER")': 'text: root.user',
        'url: `file://${Quickshell.env("HOME")}/.face`': 'url: root.face',
        "    color: Theme.bg": '    property string user: ""\n    property string face: ""\n    property alias stage: stage',
    }
    for before, after in rewrites.items():
        if before not in text:
            raise RuntimeError(f"The lock greeter template is missing {before!r}")
        text = text.replace(before, after, 1)
    text = re.sub(r'^import Quickshell.Hyprland\n|^.*mainName = Hyprland.focusedMonitor[^\n]*\n', "", text, flags=re.M)
    text, primary = re.subn(r"readonly property bool primary: .*", "readonly property bool primary: true", text)
    text, power = re.subn(r"readonly property bool power: true.*", "readonly property bool power: false", text)
    if primary != 1 or power != 1 or "Hyprland." in text:
        raise RuntimeError("The lock greeter template has unexpected compositor dependencies.")
    return text


def approved(path, root):
    relative = path.relative_to(root).as_posix()
    return (
        relative in ("etc/greetd/config.toml", "etc/sddm.conf", "etc/sddm.conf.d/90-cerelac-glyph.conf",
                     "var/lib/sddm/state.conf",
                     "var/lib/cerelac-rice/login/installation.json")
        or relative.startswith(("usr/share/cerelac-greeter/", "usr/share/sddm/themes/cerelac-glyph/",
                                "usr/share/fonts/cerelac-glyph/"))
    ) and path.parent.resolve() == path.parent


def set_ini(text, section, key, value):
    lines = text.splitlines(keepends=True)
    active = False
    found = False
    for index, line in enumerate(lines):
        label = re.fullmatch(r"\s*\[([^]]+)\]\s*", line)
        if label:
            if active:
                lines.insert(index, f"{key}={value}\n")
                return "".join(lines)
            active = label[1] == section
            found |= active
        elif active and re.match(rf"^\s*{re.escape(key)}\s*=", line):
            lines[index] = f"{key}={value}\n"
            return "".join(lines)
    result = text if not text or text.endswith("\n") else text + "\n"
    if not found:
        result += f"\n[{section}]\n" if text else f"[{section}]\n"
    return result + f"{key}={value}\n"


def sddm_session_files(root):
    account = pwd.getpwnam("sddm")
    folder = root / "var/lib/sddm"
    state = folder / "state.conf"
    if not approved(state, root):
        raise RuntimeError("The SDDM state path crosses a symlink.")
    if not folder.exists():
        folder.mkdir(mode=0o700)
        os.chown(folder, account.pw_uid, account.pw_gid)
    changes = {}
    for path, owner, section, key, value in (
        (state, [account.pw_uid, account.pw_gid], "Last", "Session",
         "/usr/share/wayland-sessions/hyprland.desktop"),
        (root / "etc/sddm.conf", [0, 0], "Theme", "Current", "cerelac-glyph"),
    ):
        if not approved(path, root):
            raise RuntimeError(f"Unsafe SDDM path: {path}")
        before = snapshot(path)
        if before is None and path != state:
            continue
        if before and "data" not in before:
            raise RuntimeError(f"Expected a regular SDDM file at {path}")
        text = path.read_text() if before else ""
        changes[path] = image(set_ini(text, section, key, value).encode(),
                              before["mode"] if before else 0o600,
                              before["owner"] if before else owner)
    return changes


def files(mode, root, greetd_user="greeter"):
    changes = {}
    for font in sorted(FONTS.iterdir()):
        if font.suffix in (".ttf", ".otf", ".txt"):
            changes[root / "usr/share/fonts/cerelac-glyph" / font.name] = source(font)
    if mode == "sddm":
        theme = root / "usr/share/sddm/themes/cerelac-glyph"
        fonts = root / "usr/share/fonts/cerelac-glyph"
        for part in ("Main.qml", "VirtualKeyboard.qml", "metadata.desktop", "theme.conf"):
            changes[theme / part] = source(THEMES / mode / part)
        changes[theme / "fonts"] = {"link": os.path.relpath(fonts, theme),
                                    "owner": [os.geteuid(), os.getegid()]}
        changes[root / "etc/sddm.conf.d/90-cerelac-glyph.conf"] = image(
            b"[General]\nInputMethod=qtvirtualkeyboard\n\n[Theme]\nCurrent=cerelac-glyph\n", 0o644)
        return changes

    share = root / "usr/share/cerelac-greeter"
    shell = share / mode
    changes[shell / "greeter.qml"] = source(THEMES / mode / "greeter.qml")
    if mode == "lock":
        for name in ("Theme.qml", "schemes.js", "settings/Rules.qml", "settings/sizes.js"):
            changes[shell / name] = source(GLYPH / name)
        for subdir in ("components", "services"):
            for path in sorted((GLYPH / subdir).rglob("*")):
                if path.is_file():
                    changes[shell / path.relative_to(GLYPH)] = source(path)
        view = lock_view((GLYPH / "lock/LockSurface.qml").read_text(encoding="utf-8"))
        changes[shell / "lock/LockView.qml"] = image(view.encode(), 0o644)
        for name in ("glyph.json", "glyph-rules.json"):
            changes[share / "state/rice" / name] = image(b"{}\n", 0o644)

    command = (
        "env HOME=/var/lib/cerelac-greeter XDG_STATE_HOME=/usr/share/cerelac-greeter/state "
        "CERELAC_GREETER=1 QT_WAYLAND_DISABLE_WINDOWDECORATION=1 "
        f"cage -s -- qs -p /usr/share/cerelac-greeter/{mode}/greeter.qml"
    )
    config = f'[terminal]\nvt = 1\n\n[default_session]\ncommand = "{command}"\nuser = "{greetd_user}"\n'
    assert tomllib.loads(config)["default_session"]["user"] == greetd_user
    changes[root / "etc/greetd/config.toml"] = image(config.encode(), 0o644)
    return changes


def greetd_account(root):
    config = root / "etc/greetd/config.toml"
    name = "greeter"
    if config.is_file():
        name = tomllib.loads(config.read_text()).get("default_session", {}).get("user", name)
    if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_-]*", name):
        raise RuntimeError("The greetd configuration does not identify a valid greeter account.")
    try:
        account = pwd.getpwnam(name)
    except KeyError as exc:
        raise RuntimeError(f"The greetd account {name!r} is unavailable. Install greetd first.") from exc
    if account.pw_uid == 0:
        raise RuntimeError("The greeter requires a non-root account.")
    return account


def configure(mode, root=Path("/"), *, select_hyprland=False):
    state = root / "var/lib/cerelac-rice/login"
    manifest = state / "installation.json"
    journal = state / "journal.json"
    if state.resolve() != state:
        raise RuntimeError(f"Unsafe login state directory {state}.")
    with locked(state):
        if journal.exists():
            if mode != "restore":
                raise RuntimeError("Restore the interrupted login operation first.")
            if any(not approved(Path(row["path"]), root) for row in read_json(journal)):
                raise RuntimeError("The login journal contains an unexpected path.")
            rollback(journal)
            return
        previous = read_json(manifest, {})
        for name, item in previous.items():
            path = Path(name)
            if not approved(path, root) or snapshot(path) != item["active"]:
                raise RuntimeError(f"Login file changed outside cerelac-rice: {path}")
        if mode == "restore" and not previous:
            raise RuntimeError("There is no previous login configuration to restore.")

        changes = {}
        if mode in ("lock", "dial"):
            account = greetd_account(root)
            changes = files(mode, root, account.pw_name)
            home = root / "var/lib/cerelac-greeter"
            if home.resolve() != home:
                raise RuntimeError(f"Unsafe greeter home {home}.")
            if not home.exists():
                home.mkdir(mode=0o700)
                os.chown(home, account.pw_uid, account.pw_gid)
            if home.stat().st_uid != account.pw_uid or not home.is_dir():
                raise RuntimeError(f"The greeter account does not own {home}.")
        elif mode == "sddm":
            changes = files(mode, root)
            if select_hyprland:
                changes.update(sddm_session_files(root))

        managed = {}
        for path, after in changes.items():
            if not approved(path, root):
                raise RuntimeError(f"Unsafe login destination {path}.")
            if path == root / "var/lib/sddm/state.conf":
                continue
            original = previous[str(path)]["original"] if str(path) in previous else snapshot(path)
            managed[str(path)] = {"original": original, "active": after}
        for name, item in previous.items():
            changes.setdefault(Path(name), item["original"])
        manifest_after = image(json.dumps(managed).encode()) if managed else None
        final, = entries({manifest: manifest_after})
        transact(journal, changes, final=final)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("mode", nargs="?", choices=CHOICES)
    opts = args.parse_args()
    try:
        if os.geteuid() == 0:
            if not opts.mode:
                args.error("choose lock, dial, sddm or restore")
            configure(opts.mode)
            print("Login files updated. They take effect the next time the selected manager starts.")
            return 0
        if not opts.mode:
            print("\n".join(f"  {i}. {mode}" for i, mode in enumerate(CHOICES, 1)))
            chosen = input("Select a login theme or press Enter to cancel [1–4] ").strip()
            if not chosen:
                return 0
            if chosen not in ("1", "2", "3", "4"):
                raise ValueError("Choose a number from 1 to 4.")
            opts.mode = CHOICES[int(chosen) - 1]
        print(f"Configure Glyph login mode {opts.mode}. Current login services keep their enablement.")
        if input("Apply system login files? [y/N] ").strip().lower() not in ("y", "yes"):
            return 0
        packages = {"sddm": ("sddm", "qt6-svg", "qt6-virtualkeyboard"), "lock": ("greetd", "cage", "quickshell"),
                    "dial": ("greetd", "cage", "quickshell")}.get(opts.mode, ())
        if packages and subprocess.run(["pacman", "-Q", *packages], capture_output=True).returncode:
            subprocess.run(["sudo", "pacman", "-Syu", "--needed", *packages], check=True)
        subprocess.run(["sudo", str(ROOT / "scripts/glyph-login"), opts.mode], check=True)
        return 0
    except (OSError, RuntimeError, ValueError, EOFError, subprocess.SubprocessError) as error:
        print(f"glyph-login: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
