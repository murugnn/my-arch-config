"""Resolve Arch packages and run the reviewed package operations."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from backend.common import ROOT, command


POWER_SERVICES = ("tlp.service", "tlp-pd.service")


def names(filename):
    return (ROOT / "packages" / filename).read_text().split()


def inventory():
    return command("pacman", "-Q", timeout=20).stdout.splitlines()


def pending_power_services():
    if not Path("/run/systemd/system").is_dir() or not shutil.which("systemctl"):
        return []
    return [
        unit for unit in POWER_SERVICES
        if command("systemctl", "is-enabled", "--quiet", unit, check=False).returncode
        or command("systemctl", "is-active", "--quiet", unit, check=False).returncode
    ]


def plan(args, env, installed):
    official = names("required.txt") + names("desktop.txt")
    required_aur = names("aur.txt")
    aur_names = required_aur + names("aur-optional.txt")
    aur = ([] if args.skip_aur else required_aur) + [p for p in args.optional if p in aur_names]
    official += [p for p in args.optional if p not in aur_names]
    if "sddm" in args.optional:
        official.append("qt6-virtualkeyboard")
    helper = env["programs"]["yay"] or env["programs"]["paru"]
    pending = [pkg for pkg in dict.fromkeys(aur) if pkg not in installed]
    if pending:
        official += names("build.txt")
    return {
        "missing": [p for p in dict.fromkeys(official) if p not in installed],
        "already": [p for p in dict.fromkeys(official + aur) if p in installed],
        "aur": pending, "helper": helper,
        "enableServices": pending_power_services(),
    }


def run_process(argv, *, env=None, cwd=None, log=None):
    if log is None:
        subprocess.run(argv, cwd=cwd, env=env, check=True)
        return
    with subprocess.Popen(
        argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace", bufsize=1,
    ) as process:
        try:
            for line in process.stdout:
                log(line.rstrip())
            if process.wait():
                raise subprocess.CalledProcessError(process.returncode, argv)
        except BaseException:
            if process.poll() is None:
                process.terminate()
            raise


def apply(plan, *, yes, askpass=None, emit, log):
    missing, aur, helper = plan["missing"], plan["aur"], plan["helper"]
    services = plan.get("enableServices", [])
    if not (missing or aur or services):
        emit("Required packages are already installed.")
        return
    if os.geteuid() == 0:
        raise RuntimeError("Package installation must be started by a regular user.")
    options = ["--noconfirm"] if yes else []
    env = dict(os.environ)
    sudo = ["sudo"]
    if askpass:
        sudo.append("-A")
        env.update(SUDO_ASKPASS=str(askpass), PACMAN_AUTH=str(Path(askpass).with_name("pacman-auth")))
    # Refresh and upgrade as one transaction before building AUR packages,
    # including the case where the official set is already complete.
    if missing or aur:
        emit("Synchronizing Arch and installing official packages…")
        run_process([*sudo, "pacman", "-Syu", "--needed", *options, *missing], env=env, log=log)
    if aur and not helper:
        emit("Building the yay-bin helper as the installing user…")
        with tempfile.TemporaryDirectory(prefix="cerelac-aur-") as tmp:
            run_process(["git", "clone", "--depth", "1", "https://aur.archlinux.org/yay-bin.git", tmp],
                        env=env, log=log)
            run_process(["makepkg", "-si", *options], env=env, cwd=tmp, log=log)
        helper = shutil.which("yay") or shutil.which("paru")
        if not helper:
            raise RuntimeError("The AUR bootstrap finished without providing yay or paru.")
    if aur:
        emit("Installing the selected AUR packages…")
        auth = ["--sudoflags=-A"] if askpass else []
        run_process([helper, "-S", "--needed", *auth, *options, *aur], env=env, log=log)
    if missing or aur:
        have = {line.split()[0] for line in inventory()}
        if absent := set(missing + aur) - have:
            raise RuntimeError("Required packages missing after installation: " + ", ".join(sorted(absent)))
    if services:
        emit("Enabling the TLP power profile services…")
        run_process([*sudo, "systemctl", "enable", "--now", *services], env=env, log=log)
