"""Enable the Arch package sources and boot session used by cerelac-rice."""
import argparse
import os
import pwd
import re
import subprocess
import sys
from pathlib import Path

from backend.common import ROOT, command, locked
from backend.transaction import image, snapshot, transact
from installer import login, package_manager


def multilib_config(text):
    block = re.compile(
        r"(?m)^([ \t]*)#[ \t]*\[multilib\][ \t]*\n"
        r"(?:[ \t]*#[ \t]*\n)*[ \t]*#[ \t]*Include[ \t]*=[ \t]*/etc/pacman\.d/mirrorlist[ \t]*$"
    )
    settings = "[multilib]\nInclude = /etc/pacman.d/mirrorlist"
    updated, count = block.subn(settings, text, count=1)
    return updated if count else text.rstrip() + "\n\n" + settings + "\n"


def enable_multilib():
    path = Path("/etc/pacman.conf")
    state = Path("/var/lib/cerelac-rice/system")

    def repos():
        return command("/usr/bin/pacman-conf", "--repo-list").stdout.split()

    with locked(state):
        if "multilib" in repos():
            return
        if not Path("/etc/pacman.d/mirrorlist").is_file():
            raise RuntimeError("Arch's mirror list is required to enable multilib.")
        original = snapshot(path)
        if not original or "data" not in original:
            raise RuntimeError("Expected a regular /etc/pacman.conf file.")
        updated = image(multilib_config(path.read_text()).encode(), original["mode"], original["owner"])

        def validate():
            if "multilib" not in repos() or not command(
                "/usr/bin/pacman-conf", "--repo", "multilib", "Server"
            ).stdout.strip():
                raise RuntimeError("The multilib repository has no configured mirrors.")

        transact(state / "multilib-journal.json", {path: updated}, validate=validate)


def configure_boot(username, previous_manager):
    account = pwd.getpwnam(username)
    if account.pw_uid == 0:
        raise RuntimeError("The desktop session requires a regular user.")
    if not Path("/usr/share/wayland-sessions/hyprland.desktop").is_file():
        raise RuntimeError("The Hyprland login session is missing.")
    manager = Path("/etc/systemd/system/display-manager.service")
    active = manager.resolve().stem if manager.is_symlink() else ""
    if active not in (previous_manager, "sddm"):
        raise RuntimeError("The installed display manager changed since review.")
    login.configure("sddm", select_hyprland=True)
    switch = ["--force"] if active and active != "sddm" else []
    subprocess.run(["/usr/bin/systemctl", "enable", *switch, "sddm.service"], check=True)
    subprocess.run(["/usr/bin/systemctl", "enable", "NetworkManager.service"], check=True)
    subprocess.run(["/usr/bin/systemctl", "set-default", "graphical.target"], check=True)
    if account.pw_shell != "/usr/bin/zsh":
        subprocess.run(["/usr/bin/chsh", "-s", "/usr/bin/zsh", username], check=True)


def configure_login(plan, *, askpass, log):
    if not plan["setupLogin"]:
        return
    sudo, env = package_manager.admin_command(askpass)
    log("Setting up the Nothing SDDM greeter, Hyprland session and Zsh login shell…")
    package_manager.run_process(
        [*sudo, "/usr/bin/python3", "-Es", "-m", "installer.system_setup", "boot",
         pwd.getpwuid(os.getuid()).pw_name, plan["displayManager"] or ""],
        cwd=ROOT, env=env, log=log,
    )


def reboot(*, askpass, log):
    sudo, env = package_manager.admin_command(askpass)
    log("Rebooting into the configured login screen…")
    package_manager.run_process([*sudo, "/usr/bin/systemctl", "reboot"], env=env, log=log)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("multilib")
    boot = actions.add_parser("boot")
    boot.add_argument("username")
    boot.add_argument("previous_manager")
    args = parser.parse_args()
    try:
        if os.geteuid() != 0:
            raise RuntimeError("System setup requires administrator privileges.")
        if args.action == "multilib":
            enable_multilib()
        else:
            configure_boot(args.username, args.previous_manager)
    except (OSError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"cerelac-rice system setup: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
