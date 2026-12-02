"""Resolve Arch packages and run the reviewed package operations."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from backend.common import ROOT, command
from installer import user_packages


POWER_SERVICES = ("tlp.service", "tlp-pd.service", "bluetooth.service")
POWER_CONFLICTS = ("power-profiles-daemon", "tuned-ppd")


def names(filename):
    return (ROOT / "packages" / filename).read_text().split()


def inventory():
    return command("pacman", "-Q", timeout=20).stdout.splitlines()


def pending_services(units):
    if not Path("/run/systemd/system").is_dir() or not shutil.which("systemctl"):
        return []
    return [
        unit for unit in units
        if command("systemctl", "is-enabled", "--quiet", unit, check=False).returncode
        or command("systemctl", "is-active", "--quiet", unit, check=False).returncode
    ]


def plan(args, env, installed):
    official = names("required.txt") + names("desktop.txt")
    services = POWER_SERVICES
    if env.get("virt") == "oracle":
        official += names("workstation-virtualbox.txt")
        services += ("vboxservice.service",)
    required_aur = names("aur.txt")
    workstation_aur = names("workstation-aur.txt")
    if not getattr(args, "desktop_only", False):
        official += names("workstation.txt")
        required_aur += workstation_aur
        official += [f"{kernel}-headers" for kernel in ("linux", "linux-lts", "linux-zen", "linux-hardened")
                     if kernel in installed]
        if "AMD" in env.get("gpu", []):
            official += names("workstation-amd.txt")
    aur_names = required_aur + workstation_aur + names("aur-optional.txt")
    aur = ([] if args.skip_aur else required_aur) + [p for p in args.optional if p in aur_names]
    official += [p for p in args.optional if p not in aur_names]
    if "sddm" in args.optional or env.get("setupLogin"):
        official += ["sddm", "qt6-virtualkeyboard"]
    helper = env["programs"]["yay"] or env["programs"]["paru"]
    pending = [pkg for pkg in dict.fromkeys(aur)
               if pkg not in installed and not (pkg == "yay-bin" and env["programs"].get("yay"))]
    if pending:
        official += names("build.txt")
    return {
        "missing": [p for p in dict.fromkeys(official) if p not in installed],
        "already": [p for p in dict.fromkeys(official + aur) if p in installed],
        "aur": pending, "helper": helper,
        "enableServices": pending_services(services),
        "userTools": {} if getattr(args, "desktop_only", False) else user_packages.plan(),
        "removePowerConflicts": [p for p in POWER_CONFLICTS if p in installed and "tlp-pd" in official],
        "enableMultilib": bool(pending or set(official) - installed)
        and any(p.startswith("lib32-") for p in official)
        and "multilib" not in env.get("repos", ("multilib",)),
    }


def admin_command(askpass=None):
    env = dict(os.environ)
    sudo = ["sudo"]
    if askpass:
        sudo.append("-A")
        env.update(SUDO_ASKPASS=str(askpass), PACMAN_AUTH=str(Path(askpass).with_name("pacman-auth")))
    return sudo, env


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
    conflicts = plan.get("removePowerConflicts", [])
    if not (missing or aur or services or conflicts):
        emit("Required packages are already installed.")
        user_packages.apply(plan.get("userTools", {}), run_process=run_process, emit=emit, log=log)
        return
    if os.geteuid() == 0:
        raise RuntimeError("Package installation must be started by a regular user.")
    options = ["--noconfirm"] if yes else []
    sudo, env = admin_command(askpass)
    if plan.get("enableMultilib"):
        emit("Enabling Arch's multilib repository for the captured 32-bit packages…")
        run_process([*sudo, "/usr/bin/python3", "-Es", "-m", "installer.system_setup", "multilib"],
                    cwd=ROOT, env=env, log=log)
    if conflicts:
        if any(p not in POWER_CONFLICTS for p in conflicts):
            raise RuntimeError("The plan contains an unknown power-profile package.")
        # Ask pacman to validate dependencies before changing the competing provider.
        run_process(["pacman", "-R", "--print", *conflicts], env=env, log=log)
        emit("Replacing the existing power-profile provider with TLP…")
        run_process([*sudo, "pacman", "-R", *options, *conflicts], env=env, log=log)
    # Refresh and upgrade as one transaction before building AUR packages,
    # including the case where the official set is already complete.
    if missing or aur:
        emit("Synchronizing Arch and installing official packages…")
        run_process([*sudo, "pacman", "-Syu", "--needed", *options, *missing], env=env, log=log)
    bootstrapped_yay = False
    if aur and not helper:
        emit("Building the yay-bin helper as the installing user…")
        with tempfile.TemporaryDirectory(prefix="cerelac-aur-") as tmp:
            run_process(["git", "clone", "--depth", "1", "https://aur.archlinux.org/yay-bin.git", tmp],
                        env=env, log=log)
            run_process(["makepkg", "-si", *options], env=env, cwd=tmp, log=log)
        helper = shutil.which("yay") or shutil.which("paru")
        if not helper:
            raise RuntimeError("The AUR bootstrap finished without providing yay or paru.")
        bootstrapped_yay = Path(helper).name == "yay"
    aur_to_install = [pkg for pkg in aur if not (bootstrapped_yay and pkg == "yay-bin")]
    if aur_to_install:
        emit("Installing the selected AUR packages…")
        auth = ["--sudoflags=-A"] if askpass else []
        run_process([helper, "-S", "--needed", *auth, *options, *aur_to_install], env=env, log=log)
    if missing or aur:
        have = {line.split()[0] for line in inventory()}
        if absent := set(missing + aur) - have:
            raise RuntimeError("Required packages missing after installation: " + ", ".join(sorted(absent)))
    if services:
        emit("Enabling the required system services…")
        run_process([*sudo, "systemctl", "enable", "--now", *services], env=env, log=log)
    user_packages.apply(plan.get("userTools", {}), run_process=run_process, emit=emit, log=log)
