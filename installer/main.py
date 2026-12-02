"""Build and apply a faithful, reversible Arch installation plan for the captured desktop."""
import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

from backend import hypr
from backend.common import (
    NAME, command, config_home, data_home, locked, read_json, state_home, xdg,
)
from backend.transaction import entries, image, rollback, snapshot, transact
from installer import log as install_log, package_manager, payload, recovery, system_setup, ui

names = package_manager.names
package_inventory = package_manager.inventory


def detect_rice(config):
    cfg = config_home()
    if (config.parent / "scripts/Kool_Quick_Settings.sh").is_file():
        return "kooldots"
    if (cfg / "hyde").is_dir() or (data_home() / "hyde").is_dir():
        return "hyde"
    if (cfg / "quickshell/ii").is_dir() or (cfg / "ags").is_dir():
        return "end-4"
    if config.exists() and config.is_file():
        text = config.read_text(errors="ignore")
        if "HyDE" in text or "hyde" in text:
            return "hyde"
        if "illogical-impulse" in text or "end-4" in text:
            return "end-4"
        return "custom"
    return "none"


def migration_startup(config):
    if not config.is_file():
        return []
    providers = ("waybar", "swaync", "quickshell", "qs", "hypridle", "swww", "awww")
    notes = []
    for path in (config, config.parent / "UserConfigs/user_startup.lua"):
        if path.is_file():
            for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                if line.lstrip().startswith(("#", "--")):
                    continue
                if any(word in line.replace('"', " ").replace("'", " ").split() for word in providers):
                    notes.append(f"{path}:{number}")
    return notes


def connected_drm_outputs():
    outputs = []
    for status in sorted(Path("/sys/class/drm").glob("card[0-9]-*/status")):
        try:
            if status.read_text().strip().startswith("connected"):
                name = status.parent.name.split("-", 1)[1]
                if name not in outputs:
                    outputs.append(name)
        except OSError:
            continue
    return outputs


def detect_virt():
    if shutil.which("systemd-detect-virt"):
        res = command("systemd-detect-virt", check=False, timeout=3)
        val = res.stdout.strip()
        if res.returncode == 0 and val and val != "none":
            return val
    return None


def environment():
    release = Path("/etc/os-release").read_text().splitlines()
    config, syntax = hypr.entrypoint()
    programs = {program: shutil.which(program) for program in (
        "pacman", "sudo", "yay", "paru", "Hyprland", "start-hyprland", "qs", "waybar", "swaync",
        "rofi", "awww", "swww", "wallust", "wpctl", "nmcli", "lspci", "systemctl", "git", "fc-cache",
        "pacman-conf",
    )}
    gpu = []
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]")):
        vendor = card / "device/vendor"
        if vendor.is_file():
            code = vendor.read_text().strip()
            gpu.append({"0x1002": "AMD", "0x8086": "Intel", "0x10de": "NVIDIA"}.get(code, code))
    rice = detect_rice(config)
    data = dict(line.split("=", 1) for line in release if "=" in line)
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")), os.uname().machine)
    ram = int(Path("/proc/meminfo").read_text().split()[1]) // 1024
    version = "not installed"
    if programs["Hyprland"]:
        result = command("Hyprland", "--version-json", check=False, timeout=10)
        try:
            version = json.loads(result.stdout).get("version", "unknown")
        except ValueError:
            version = "unknown"
    return {
        "os": data.get("PRETTY_NAME", "Linux").strip('"'), "cpuModel": cpu, "ramMiB": ram, "hyprVersion": version,
        "arch": any(line in ('ID=arch', 'ID="arch"') or
                    line.startswith("ID_LIKE=") and "arch" in line.split("=", 1)[1].strip('"').split()
                    for line in release),
        "config": config, "syntax": syntax, "existing": config.exists(),
        "kooldots": rice == "kooldots", "detectedRice": rice,
        "programs": programs, "gpu": gpu, "cpu": os.uname().machine,
        "drmOutputs": connected_drm_outputs(),
        "virt": detect_virt(),
        "laptop": any(Path("/sys/class/power_supply").glob("BAT*")),
        "displayManager": Path("/etc/systemd/system/display-manager.service").resolve().stem
            if Path("/etc/systemd/system/display-manager.service").is_symlink() else None,
        "packageLock": Path("/var/lib/pacman/db.lck").exists(),
        "repos": command("pacman-conf", "--repo-list", timeout=5).stdout.split()
            if programs["pacman-conf"] else [],
    }


def parser():
    args = argparse.ArgumentParser(description="Install or recover the captured cerelac-rice desktop on Arch Linux.")
    modes = args.add_mutually_exclusive_group()
    for name in ("fresh", "migrate", "repair", "update", "restore", "uninstall", "backup", "list-backups"):
        modes.add_argument(f"--{name}", dest="mode", action="store_const", const=name)
    modes.add_argument("--minimal", dest="mode", action="store_const", const="fresh",
                       help="install the full captured desktop on minimal Arch")
    modes.add_argument("--restore-backup", dest="backup_id", metavar="ID")
    interface = args.add_mutually_exclusive_group()
    interface.add_argument("--gui", action="store_true", help="open the GTK4 installer")
    interface.add_argument("--tui", "--no-gui", action="store_true", help="use the terminal installer (default)")
    args.add_argument("--dry-run", action="store_true")
    args.add_argument("--yes", action="store_true", help="approve the reviewed plan without a second prompt")
    args.add_argument("--replace-existing", action="store_true", help="allow backed-up migration of conflicting files")
    args.add_argument("--no-preserve", action="store_true", help="use captured defaults for compatible unowned settings")
    args.add_argument("--skip-aur", action="store_true", help="omit AUR packages and report the resulting feature limitations")
    args.add_argument("--desktop-only", action="store_true", help="skip additional workstation applications")
    args.add_argument("--no-login", action="store_true", help="keep the existing login manager and shell")
    args.add_argument("--no-reboot", action="store_true", help="keep the system running after installing")
    args.add_argument("--wallpaper", metavar="LOCAL_FILE")
    args.add_argument("--lock-wallpaper", metavar="LOCAL_FILE")
    choices = names("optional.txt") + names("aur.txt") + names("aur-optional.txt") + names("workstation-aur.txt")
    args.add_argument("--with", dest="optional", nargs="+", choices=choices, default=[], metavar="PACKAGE")
    return args


def permitted(paths, manifest=None):
    home = Path.home()
    roots = [config_home(), data_home(), xdg("XDG_STATE_HOME", ".local/state"),
             home / ".themes", home / ".icons", home / ".local/bin", home / "Pictures/wallpapers"]
    roots = [Path(os.path.abspath(root)) for root in roots]
    home_files = {home / ".zshrc", home / ".zprofile", home / ".gtkrc-2.0"}
    for path in paths:
        if not path.is_absolute() or ".." in path.parts:
            raise RuntimeError(f"Invalid managed path: {path}")
        if path == manifest or path in home_files:
            continue
        # Check the actual parent is under a recognized root. Also require the
        # lexical target to belong to that root so a symlink cannot redirect it.
        if path.parent.resolve() != path.parent or not any(path.is_relative_to(root) for root in roots):
            raise RuntimeError(f"Managed path crosses a symlink or leaves the installation roots: {path}")


def installed_mode(args, env, installed):
    if args.backup_id:
        return "restore-backup"
    return args.mode or ("update" if installed else "migrate" if env["existing"] else "fresh")


def build_plan(args, env, installed):
    mode = installed_mode(args, env, installed)
    if mode in ("update", "repair") and not installed:
        raise RuntimeError("Install first to use update or repair.")
    if mode == "fresh" and (installed or env["existing"]):
        raise RuntimeError("An existing desktop or installation was found. Select migration or update.")
    if mode == "migrate" and (installed or not env["existing"]):
        raise RuntimeError("Migration requires an existing, unmanaged Hyprland configuration.")
    default_xdg = {
        "XDG_CONFIG_HOME": ".config", "XDG_DATA_HOME": ".local/share", "XDG_STATE_HOME": ".local/state",
    }
    for key, default in default_xdg.items():
        if xdg(key, default) != Path.home() / default:
            raise RuntimeError(f"The captured KoolDots scripts require {key} to use its default ~/.{default.lstrip('.')}.")
    changes = payload.files(env, args)
    managed = (installed or {}).get("files", {})
    permitted(changes)
    previous_entry = env["config"]
    target_entry = config_home() / "hypr/hyprland.lua"
    if previous_entry != target_entry and previous_entry.exists() and (
            mode == "migrate" or str(previous_entry) in managed):
        changes[previous_entry] = None
    if mode == "migrate" and not args.no_preserve:
        changes[config_home() / "hypr/.initial_startup_done"] = image(b"", 0o644)

    blockers, collisions, kept = [], [], []
    records = []
    preserved_lua = {}
    same_rice = env["detectedRice"] == "kooldots"
    retired = {
        Path.home() / ".local/bin/cerelac-rice",
        data_home() / "applications/cerelac-rice-settings.desktop",
        config_home() / "cerelac-rice/install.json",
        config_home() / "cerelac-rice/override.lua",
        config_home() / "cerelac-rice/override.conf",
        config_home() / "hypr/UserConfigs/vm_overrides.lua",
        config_home() / "hypr/UserConfigs/nvidia_overrides.lua",
    }
    release = data_home() / NAME
    retired_fonts = data_home() / "fonts/cerelac"
    retired_search_overlay = config_home() / "quickshell/circle-to-search"
    for item, record in managed.items():
        path = Path(item)
        if path not in changes and (path.is_relative_to(release) or path.is_relative_to(retired_fonts)
                                    or path.is_relative_to(retired_search_overlay) or path in retired):
            changes[path] = record["original"]
    changes.update(payload.pruned_managed_files(changes, managed))
    permitted(changes)
    payload.verify_links({p: v for p, v in changes.items() if str(p) not in managed or v != managed[str(p)]["original"]})
    glyph_state = xdg("XDG_STATE_HOME", ".local/state") / "rice/glyph.json"
    imports = set()
    if args.wallpaper:
        imported = payload.wallpaper_target(args.wallpaper)
        imports.update((glyph_state, imported, config_home() / "hypr/wallpaper_effects/.wallpaper_current"))
    if args.lock_wallpaper:
        imports.add(config_home() / "hypr/wallpaper_effects/.hyprlock_current")
    for path, desired in changes.items():
        prior = managed.get(str(path))
        try:
            before = snapshot(path)
        except RuntimeError as error:
            blockers.append(str(error))
            continue
        custom = payload.personal_path(path, config_home(), same_rice)
        retired_binding = False
        if same_rice and not args.no_preserve and path == target_entry.parent / "UserConfigs/user_keybinds.lua":
            adapted = payload.remove_retired_binding(before)
            if adapted != before:
                desired = adapted
                retired_binding = True
        imported_wallpaper = path in imports
        if path == glyph_state and args.wallpaper and before and not args.no_preserve:
            desired = payload.wallpaper_state(before, imported)
        if before is not None and not prior and custom and not args.no_preserve and not (
                imported_wallpaper or retired_binding):
            kept.append(str(path))
            if path.suffix == ".lua":
                preserved_lua[str(path)] = before
            continue
        if retired_binding or imported_wallpaper and before is not None and before != desired:
            collisions.append(str(path))
        elif prior and before != prior["deployed"] and before != desired and before is not None:
            if (custom and not args.no_preserve) or mode == "update":
                kept.append(str(path))
                if path.suffix == ".lua":
                    preserved_lua[str(path)] = before
                continue
            if mode != "repair":
                blockers.append(f"Managed file changed: {path}. Use repair after reviewing it.")
        if prior is None and not (imported_wallpaper or retired_binding) and before is not None and before != desired:
            collisions.append(str(path))
        records.append({"path": str(path), "before": before, "after": desired})
    if collisions and not args.replace_existing:
        blockers.append("Existing files would change. Review the list and select Replace existing files to allow the backed-up operation.")
    inventory = package_inventory()
    first_install = mode in ("fresh", "migrate")
    boot = {"setupLogin": first_install and not args.no_login, "reboot": first_install and not args.no_reboot,
            "displayManager": env.get("displayManager")}
    packages = package_manager.plan(args, {**env, **boot}, {line.split()[0] for line in inventory})
    package_changes = packages["missing"] or packages["aur"] or packages.get("removePowerConflicts")
    if package_changes and (env["packageLock"] or not env["programs"]["sudo"]):
        blockers.append("Package installation needs sudo and an unlocked pacman database.")
    if packages.get("enableServices") and not env["programs"]["sudo"]:
        blockers.append("Enabling system services needs sudo.")
    if (boot["setupLogin"] or boot["reboot"]) and not env["programs"]["sudo"]:
        blockers.append("Setting up the login session and rebooting needs sudo.")
    service_paths = [r["path"] for r in records if "/systemd/user/" in r["path"] and r["before"] != r["after"]]
    backup_bytes = sum(len(r["before"].get("data", "")) * 3 // 4 for r in records if r["before"])
    data_bytes = sum(len(r["after"].get("data", "")) * 3 // 4 for r in records if r["after"])
    return {"mode": mode, "records": records, "inventory": inventory, "packages": packages, "kept": kept,
            "collisions": collisions, "blockers": blockers, "services": service_paths,
            "backupBytes": backup_bytes, "dataBytes": data_bytes, "preservedLua": preserved_lua,
            "startup": migration_startup(previous_entry) if mode == "migrate" else [], **boot}


def pending_journal(journal):
    return next((path for path in (journal, journal.parent / "settings-journal.json") if path.exists()), None)


def recovery_plan(args, env, installed, manifest, journal):
    mode = installed_mode(args, {}, installed) if args.mode or args.backup_id else "restore"
    blockers = []
    if mode == "restore":
        pending = pending_journal(journal)
        if pending:
            rows = read_json(pending)
            permitted((Path(row["path"]) for row in rows), manifest)
            return {"mode": mode, "records": rows, "blockers": [], "pending": str(pending)}
    backup_id = args.backup_id or ((installed or {}).get("lastBackup") if mode == "restore" else None)
    if backup_id:
        files = recovery.read_backup(backup_id)["files"]
        permitted((Path(path) for path in files), manifest)
        rows = entries({Path(path): value for path, value in files.items()})
        if mode == "restore" and not args.replace_existing:
            managed = installed.get("files", {})
            for row in rows:
                prior = managed.get(row["path"])
                if prior and row["before"] not in (prior["deployed"], row["after"], None):
                    blockers.append(f"Edited managed file: {row['path']}. Review it before allowing replacement.")
    elif installed:
        files = installed["files"]
        permitted((Path(path) for path in files), manifest)
        if mode == "backup":
            rows = recovery.managed_rows(manifest, installed)
        else:
            changes = {}
            for path, row in files.items():
                if row.get("mutable"):
                    continue
                current = snapshot(Path(path))
                if current != row["deployed"] and current is not None and not args.replace_existing:
                    blockers.append(f"Edited managed file: {path}. Review it before allowing replacement.")
                changes[Path(path)] = row["original"]
            rows = entries({**changes, manifest: None})
    elif mode == "backup" and env["existing"]:
        paths = [*payload.files(env, args), env["config"]]
        permitted(paths)
        rows = [{"path": str(path), "before": before} for path in dict.fromkeys(paths)
                if (before := snapshot(path)) is not None]
    else:
        rows = []
        blockers.append("No managed installation or interrupted transaction was found.")
    affected = [row["path"] for row in rows if row["before"] is not None and row["before"] != row.get("after")]
    return {"mode": mode, "records": rows, "blockers": blockers, "collisions": affected,
            "services": [path for path in affected if "/systemd/user/" in path],
            "backupBytes": sum(len(row["before"].get("data", "")) * 3 // 4 for row in rows if row["before"])}


def make_plan(args, env, installed, manifest, journal):
    mode = installed_mode(args, env, installed)
    pending = pending_journal(journal)
    if mode in ("restore", "uninstall", "backup", "restore-backup"):
        if pending and mode != "restore":
            raise RuntimeError("Recover the interrupted transaction with --restore first.")
        return recovery_plan(args, env, installed, manifest, journal)
    if pending:
        raise RuntimeError("Recover the interrupted transaction with --restore first.")
    return build_plan(args, env, installed)


def fingerprint(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def describe(plan, manifest, journal):
    package = plan.get("packages", {})
    affected = [row for row in plan["records"] if row["before"] is not None and row["before"] != row.get("after")]
    directories = sorted({str(Path(row["path"]).parent) for row in affected})
    lines = [
        f"Operation: {plan['mode']}",
        f"Files in plan: {len(plan['records'])}",
        f"Backup directory: {state_home() / 'backups'}",
        f"Recovery manifest: {manifest}",
        f"Journal: {journal}",
        f"Existing file data: {plan.get('backupBytes', 0) / 1024**2:.1f} MiB",
        "Official packages to install: " + (", ".join(package.get("missing", [])) or "none"),
        "Selected packages already installed: " + (", ".join(package.get("already", [])) or "none"),
        "AUR packages to install: " + (", ".join(package.get("aur", [])) or "none"),
        "System services to enable and start: " + (", ".join(package.get("enableServices", [])) or "none"),
    ]
    if package.get("removePowerConflicts"):
        lines.append("Power-profile packages to replace with TLP: " + ", ".join(package["removePowerConflicts"]))
    user_tools = package.get("userTools", {})
    if user_tools.get("npm"):
        lines.append("Per-user npm tools to restore: " + ", ".join(user_tools["npm"]))
    if user_tools.get("python"):
        lines.append(f"Python packages to restore in an isolated environment: {len(user_tools['python'])}")
    if package.get("aur") and not package.get("helper"):
        lines.append("AUR helper bootstrap: yay-bin")
    if package.get("enableMultilib"):
        lines.append("Enable the Arch multilib repository for 32-bit packages.")
    if plan.get("setupLogin"):
        lines.append("Set up the Nothing SDDM login, select Hyprland and use Zsh for the installing user.")
        if plan["displayManager"] and plan["displayManager"] != "sddm":
            lines.append(f"Switch the enabled display manager from {plan['displayManager']} to SDDM.")
    if plan.get("reboot"):
        lines.append("Reboot after the installation and login setup succeed.")
    if package.get("missing") or package.get("aur"):
        lines.append("Permissions: sudo for a full Arch package transaction. AUR builds use the regular account.")
    if "waybar-weather" in package.get("aur", []):
        lines.append("The waybar-weather package sets CAP_NET_ADMIN on its executable.")
    if directories:
        lines += ["Backup source directories (affected files only)", *["  " + path for path in directories]]
    for key, label in (("services", "User service files affected"),
                       ("collisions", "Existing paths affected"), ("kept", "Local files preserved"),
                       ("startup", "Existing startup entries to review"),
                       ("blockers", "Conflicts to resolve")):
        if plan.get(key):
            lines += [label, *["  " + item for item in plan[key]]]
    return lines


def execute(args, env, manifest, journal, *, reviewed=None, askpass=None, log=print):
    state = manifest.parent
    output = log
    if args.dry_run:
        return make_plan(args, env, read_json(manifest), manifest, journal)
    if os.geteuid() == 0:
        raise RuntimeError("Run cerelac-rice as the installing user.")
    if state.resolve() != state:
        raise RuntimeError(f"Installation state directory crosses a symlink: {state}")
    with locked(state), install_log.progress(state, log) as log:
        installed = read_json(manifest)
        plan = make_plan(args, env, installed, manifest, journal)
        if reviewed is not None and fingerprint(plan) != reviewed:
            raise RuntimeError("The installation plan changed since review. Review it again.")
        if plan["blockers"]:
            raise RuntimeError("\n".join(plan["blockers"]))
        mode = plan["mode"]
        if "pending" in plan:
            rollback(Path(plan["pending"]))
            log("Interrupted transaction restored.")
            return plan
        rows = plan["records"]
        if mode in ("backup", "restore-backup", "uninstall", "restore"):
            backup = recovery.make_backup(rows, [], mode)
            log(f"Backup saved at {backup}")
            if mode != "backup":
                transact(journal, {}, records=rows)
            log("Managed file operation completed. System packages are retained.")
            return plan
        if shutil.disk_usage(state).free < 64 * 1024**2 + 3 * (plan["dataBytes"] + plan["backupBytes"]):
            raise RuntimeError("Insufficient free space for the plan, journal and recovery backup.")
        managed = dict((installed or {}).get("files", {}))
        backup_rows = [row for row in rows if row["before"] != row["after"]]
        backup_rows += entries({manifest: None})
        backup = recovery.make_backup(backup_rows, plan["inventory"], mode)
        log(f"Backup saved at {backup}")
        for row in rows:
            path = row["path"]
            original = managed.get(path, {}).get("original", row["before"])
            if row["after"] == original and path in managed:
                managed.pop(path)
            else:
                managed[path] = {"original": original, "deployed": row["after"], "mutable": False}
        record = {"schema": 2, "fresh": mode == "fresh", "files": managed,
                  "packageInventory": (installed or {}).get("packageInventory", plan["inventory"]),
                  "lastBackup": backup.stem}
        manifest_before = backup_rows[-1]["before"]
        changes = {Path(row["path"]): row["after"] for row in rows}

        def stage():
            package_manager.apply(plan["packages"], yes=True, askpass=askpass, emit=log, log=log)
            log("Validating the captured Lua desktop in an isolated staging home…")
            payload.verify_config({**changes, **{Path(p): data for p, data in plan["preservedLua"].items()}})
            log("Deploying reviewed file changes…")

        def health():
            for path, value in changes.items():
                if snapshot(path) != value:
                    raise RuntimeError(f"Deployment verification failed for {path}")
            log("Deployed files match the planned contents, permissions and link targets.")
            system_setup.configure_login(plan, askpass=askpass, log=log)

        manifest_after = image((json.dumps(record) + "\n").encode())
        # The final journal row participates in rollback. Commit it after the
        # payload health check by treating it as a finalization operation.
        manifest_row = {"path": str(manifest), "before": manifest_before, "after": manifest_after}
        transact(journal, changes, health, stage, backup_rows[:-1], final=manifest_row)
        if args.skip_aur:
            log("AUR installation was skipped. Wallust, Wlogout and the listed AUR assets depend on local availability.")
        log("Installation complete.")
        if not plan["setupLogin"]:
            log("Start from a local TTY with ~/.local/bin/start-cerelac-hyprland")
        log("Original customization menu: Super+Shift+E")
        log("TTY recovery: ./restore.sh")
        log(f"Installation log: {state / 'installation.log'}")
    if plan["reboot"]:
        with install_log.progress(state, output) as reboot_log:
            system_setup.reboot(askpass=askpass, log=reboot_log)
    return plan


def system_summary(env):
    return [
        f"OS: {env['os']} · kernel {os.uname().release}",
        f"CPU: {env['cpuModel']} · RAM {env['ramMiB']} MiB",
        f"GPU: {', '.join(env['gpu']) or 'undetected'} · disk available {shutil.disk_usage(Path.home()).free // 1024**2} MiB",
        f"Hyprland: {env['hyprVersion']} · current desktop {os.environ.get('XDG_CURRENT_DESKTOP', 'TTY')}",
        f"Existing config: {env['config']} ({env['detectedRice']})",
        f"Display manager: {env['displayManager'] or 'none'} · pacman: {env['programs']['pacman'] or 'unavailable'}",
    ]


def run(args):
    if os.geteuid() == 0:
        raise RuntimeError("Run cerelac-rice as a regular user.")
    env = environment()
    manifest = state_home() / "installation.json"
    journal = state_home() / "install-journal.json"
    if args.mode == "list-backups":
        print("\n".join(recovery.list_backups()) or "No backups.")
        return
    installed = read_json(manifest)
    if not env["arch"] and installed_mode(args, env, installed) not in ("restore", "uninstall", "backup", "restore-backup"):
        raise RuntimeError("The installer targets Arch Linux.")
    if args.gui and not (args.dry_run or args.backup_id):
        if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
            raise RuntimeError("GTK4 requires a Wayland or X11 session. Use --tui from a TTY.")
        from installer import gui
        if not gui.available():
            raise RuntimeError("Install gtk4 and python-gobject, or use --tui.")
        return gui.run_installer(args, env, manifest, journal)
    interactive = not (args.yes or args.dry_run) and ui.interactive()
    if interactive and not (args.mode or args.backup_id):
        choices = (["restore"] if pending_journal(journal) else
                   ["update", "repair", "restore", "uninstall", "backup"] if installed else
                   ["migrate"] if env["existing"] else ["fresh"])
        args.mode = ui.choose_operation(choices) if len(choices) > 1 else choices[0]
    mode = installed_mode(args, env, installed)
    if interactive and mode in ui.INSTALL_MODES:
        ui.choose_components(args, mode)

    def show_plan(plan):
        summary = describe(plan, manifest, journal)
        if interactive:
            ui.review("Installation plan", [
                *summary, "", "Detected system", *system_summary(env), "",
                "Configuration paths", *(row["path"] for row in plan["records"]),
            ])
        else:
            print("\n".join(summary), flush=True)

    plan = make_plan(args, env, installed, manifest, journal)
    show_plan(plan)
    if args.dry_run:
        for row in plan["records"]:
            print(row["path"])
        return
    if plan["blockers"]:
        if interactive and plan.get("collisions") and not args.replace_existing:
            if not ui.confirm("Back up and replace the conflicting files?"):
                raise ui.Cancelled
            args.replace_existing = True
            plan = make_plan(args, env, installed, manifest, journal)
            show_plan(plan)
        if plan["blockers"]:
            raise RuntimeError("\n".join(plan["blockers"]))
    if interactive:
        if not ui.confirm("Apply the reviewed operation?"):
            raise ui.Cancelled
    elif not args.yes:
        raise RuntimeError("Run in a terminal to review and confirm, or pass --yes.")
    execute(args, env, manifest, journal, reviewed=fingerprint(plan),
            log=lambda line: print(line, flush=True))


def main():
    def interrupted(signum, _frame):
        raise KeyboardInterrupt(f"signal {signum}")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    try:
        return run(parser().parse_args()) or 0
    except ui.Cancelled:
        print("Operation cancelled.")
        return 0
    except (KeyboardInterrupt, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"cerelac-rice: {error or 'interrupted'}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
