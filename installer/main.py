"""Build and apply an Arch installation plan cleanly, transactionally, and reversibly."""
import argparse
import base64
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from backend import hypr, preferences, styles
from backend.common import (
    NAME, ROOT, command, config_home, data_home, locked, project_config, read_json, state_home, xdg,
)
from backend.transaction import entries, image, rollback, snapshot, transact
from installer import ui

MARK = "cerelac-rice managed loader"


def binary_command():
    return shlex.quote(str(data_home() / NAME / "bin/cerelac-rice"))


def names(file):
    return (ROOT / "packages" / file).read_text().split()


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


def environment():
    release = Path("/etc/os-release").read_text().splitlines()
    config, syntax = hypr.entrypoint()
    programs = {program: shutil.which(program) for program in (
        "pacman", "sudo", "yay", "paru", "Hyprland", "qs", "waybar", "swaync",
        "rofi", "awww", "swww", "wallust", "wpctl", "nmcli", "lspci", "systemctl", "gum",
    )}
    gpu = []
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]")):
        vendor = card / "device/vendor"
        if vendor.is_file():
            code = vendor.read_text().strip()
            gpu.append({"0x1002": "AMD", "0x8086": "Intel", "0x10de": "NVIDIA"}.get(code, code))
    rice = detect_rice(config)
    return {
        "arch": any(line in ('ID=arch', 'ID="arch"') or
                    line.startswith("ID_LIKE=") and "arch" in line.split("=", 1)[1].strip('"').split()
                    for line in release),
        "config": config, "syntax": syntax, "existing": config.exists(),
        "kooldots": rice == "kooldots", "detectedRice": rice,
        "programs": programs, "gpu": gpu, "cpu": os.uname().machine,
        "laptop": any(Path("/sys/class/power_supply").glob("BAT*")),
        "displayManager": Path("/etc/systemd/system/display-manager.service").resolve().stem
            if Path("/etc/systemd/system/display-manager.service").is_symlink() else None,
        "packageLock": Path("/var/lib/pacman/db.lck").exists(),
    }


def release_files():
    folders = ("backend", "config/quickshell", "themes", "assets/wallpapers/nothing")
    for folder in folders:
        base = ROOT / folder
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and not path.is_symlink() and "__pycache__" not in path.parts:
                yield path, path.relative_to(ROOT)
    for filename in ("LICENSE", "CREDITS.md"):
        yield ROOT / filename, Path(filename)
    yield ROOT / "scripts/cerelac-rice", Path("bin/cerelac-rice")


def package_inventory():
    result = command("pacman", "-Q", timeout=20)
    return result.stdout.splitlines()


def hook(source, syntax):
    prefix = "--" if syntax == "lua" else "#"
    start, end = f"{prefix} {MARK} start", f"{prefix} {MARK} end"
    if start in source or end in source:
        pattern = re.escape("\n" + start) + r"\n.*?" + re.escape(end + "\n")
        source, count = re.subn(pattern, "", source, flags=re.S)
        if count != 1 or start in source or end in source:
            raise RuntimeError("The existing generated configuration loader has unexpected markers")
    overlay = project_config() / f"override.{syntax}"
    launch = binary_command() + " session-start"
    if syntax == "lua":
        load = f"do\n    local path = {hypr.lua_string(str(overlay))}\n    local file = io.open(path)\n    if file then file:close(); dofile(path) end\nend"
    else:
        if any(char in str(overlay) for char in "\n\r#\\ "):
            raise RuntimeError("The Hyprlang generated source requires an XDG path without spaces or special characters")
        load = f"source = {overlay}"
    if syntax == "lua":
        load += f'\nhl.on("hyprland.start", function() hl.exec_cmd({hypr.lua_string(launch)}) end)'
    else:
        load += f"\nexec-once = {launch}"
    return f"{source.rstrip()}\n\n{start}\n{load}\n{end}\n"


def _rewrite_quick_settings_bind(bind_source, hypr_dir):
    match = list(hypr.LUA_QUICK.finditer(bind_source))
    if len(match) != 1:
        return None
    start, end = match[0].span("command")
    app = binary_command()
    legacy = shlex.quote(str(hypr_dir / "scripts/Kool_Quick_Settings.sh"))
    fallback = f"if [ -x {app} ] && {app} settings; then exit 0; fi; exec {legacy}"
    replacement = "sh -c " + shlex.quote(fallback)
    return bind_source[:start - 1] + hypr.lua_string(replacement) + bind_source[end + 1:]


def _bundle_fonts_and_themes(changes, include_gtk_themes):
    fonts_src = ROOT / "assets/fonts/nothing"
    if fonts_src.is_dir():
        for path in sorted(fonts_src.iterdir()):
            if path.is_file():
                changes[data_home() / "fonts/cerelac-nothing" / path.name] = image(path.read_bytes(), 0o644)
    if include_gtk_themes:
        themes_src = ROOT / "assets/themes"
        if themes_src.is_dir():
            for path in sorted(themes_src.rglob("*")):
                if path.is_symlink():
                    changes[data_home() / "themes" / path.relative_to(themes_src)] = {
                        "link": os.readlink(path), "owner": [os.geteuid(), os.getegid()],
                    }
                elif path.is_file():
                    changes[data_home() / "themes" / path.relative_to(themes_src)] = image(path.read_bytes(), 0o644)


def _stage_classic_tree(changes, config):
    classic_root = ROOT / "config/classic"
    if not classic_root.is_dir():
        return False
    cfg_base = config_home()
    for path in sorted(classic_root.rglob("*")):
        rel = path.relative_to(classic_root)
        dest = cfg_base / rel
        if path.is_symlink():
            changes[dest] = {"link": os.readlink(path), "owner": [os.geteuid(), os.getegid()]}
        elif path.is_file():
            mode = 0o755 if os.access(path, os.X_OK) else 0o644
            data = path.read_bytes()
            if dest == config:
                data = hook(data.decode("utf-8"), "lua").encode("utf-8")
            elif dest == config.parent / "configs/system_keybinds.lua":
                updated = _rewrite_quick_settings_bind(data.decode("utf-8"), config.parent)
                if updated:
                    data = updated.encode("utf-8")
            changes[dest] = image(data, mode)
    return True


def _seed_style_preferences(changes, style_choice):
    pref_file = preferences.path()
    if not pref_file.exists():
        seeded = preferences.read_defaults()
        seeded["style"] = style_choice
        seeded["components"] = dict(styles.STYLES[style_choice])
        changes[pref_file] = preferences.json_image(seeded)
        changes[preferences.runtime_path()] = preferences.json_image(preferences.runtime_state(seeded))


def plan_files(env, mode, installed, style_choice="classic"):
    data = data_home() / NAME
    config = env["config"]
    previous = installed.get("files", {}) if installed else {}
    fresh = mode in ("fresh", "minimal") if installed is None else installed["fresh"]
    is_full_fresh = (mode == "fresh") or (installed is not None and installed.get("fullFresh", False))
    changes = {}
    for source, relative in release_files():
        changes[data / relative] = image(source.read_bytes(), 0o700 if relative.parts[0] == "bin" else 0o600)
    _bundle_fonts_and_themes(changes, include_gtk_themes=is_full_fresh)

    overlay = project_config() / f"override.{env['syntax']}"
    if not overlay.exists():
        changes[overlay] = image(b"-- Managed by cerelac-rice.\n" if env["syntax"] == "lua" else b"# Managed by cerelac-rice.\n")
    settings = project_config() / "install.json"
    which_settings = "portable" if fresh else env.get("detectedRice", "external")

    if fresh:
        if is_full_fresh and _stage_classic_tree(changes, config):
            which_settings = "kooldots"
        else:
            binary = binary_command()
            source = (ROOT / "config/hypr/fresh.lua").read_text()
            source += (ROOT / "config/hypr/animations.lua").read_text()
            source += f'\nhl.bind("SUPER + SHIFT + E", hl.dsp.exec_cmd({hypr.lua_string(binary + " settings")}), {{ description = "Desktop settings" }})\n'
            source += f'hl.bind("SUPER + Space", hl.dsp.exec_cmd({hypr.lua_string(binary + " launcher")}), {{ description = "Application launcher" }})\n'
            hardware_keys = {
                "XF86AudioRaiseVolume": "volume-up", "XF86AudioLowerVolume": "volume-down",
                "XF86AudioMute": "mute", "XF86AudioMicMute": "mic", "XF86MonBrightnessUp": "bright-up",
                "XF86MonBrightnessDown": "bright-down",
            }
            for key, action in hardware_keys.items():
                cmd = hypr.lua_string(binary + " desktop " + action)
                repeat = "false" if action in {"mute", "mic"} else "true"
                source += f'hl.bind("{key}", hl.dsp.exec_cmd({cmd}), {{ description = "{action}", locked = true, repeating = {repeat} }})\n'
            startup = (
                "awww-daemon >/dev/null 2>&1 & hypridle >/dev/null 2>&1 & "
                "systemctl --user start pipewire.socket pipewire-pulse.socket wireplumber.service hyprpolkitagent.service"
            )
            source += f'hl.on("hyprland.start", function() hl.exec_cmd({hypr.lua_string(startup)}) end)\n'
            changes[config] = image(hook(source, "lua").encode())
            for basename in ("hyprlock.conf", "hypridle.conf"):
                path = config.parent / basename
                if str(path) in previous or not (path.exists() or path.is_symlink()):
                    changes[path] = image((ROOT / "config/hypr" / basename).read_bytes())
        _seed_style_preferences(changes, style_choice)
    else:
        if config.is_symlink():
            raise RuntimeError(f"Entrypoint is a symlink. A managed loader needs a regular file: {config}")
        source = config.read_text()
        current = snapshot(config)
        changes[config] = image(hook(source, env["syntax"]).encode(), current["mode"], current["owner"])
        if env["kooldots"] and env["syntax"] == "lua":
            bindfile = config.parent / "configs/system_keybinds.lua"
            if bindfile.is_file() and not bindfile.is_symlink():
                bind_source = bindfile.read_text()
                updated = _rewrite_quick_settings_bind(bind_source, config.parent)
                if updated is not None:
                    original = snapshot(bindfile)
                    changes[bindfile] = image(updated.encode(), original["mode"], original["owner"])
                    which_settings = "kooldots"
                elif installed and str(bindfile) in previous:
                    which_settings = "kooldots"
        _seed_style_preferences(changes, style_choice)

    metadata = {"mode": mode, "profile": which_settings, "syntax": env["syntax"], "fullFresh": is_full_fresh}
    changes[settings] = image((json.dumps(metadata, indent=2) + "\n").encode())
    desktop = data_home() / "applications" / f"{NAME}.desktop"
    binary = str(data / "bin/cerelac-rice")
    if any(char in binary for char in "\r\n"):
        raise RuntimeError("The application path cannot contain newlines")
    for char in ('\\', '"', "`", "$"):
        binary = binary.replace(char, ("\\" * (4 if char == "\\" else 2)) + char.lstrip("\\"))
    binary = binary.replace("%", "%%")
    changes[desktop] = image((
        '[Desktop Entry]\nType=Application\nName=cerelac-rice Customization Centre\n'
        'Comment=Manage styles, themes, keybindings, and Hyprland settings\n'
        f'Exec="{binary}" settings\n'
        'Icon=preferences-desktop\nCategories=Settings;DesktopSettings;\n'
    ).encode(), 0o644)
    return changes, fresh, is_full_fresh, which_settings


def ensure_safe_paths(changes):
    roots = [base.resolve() for base in (config_home(), data_home())]
    for path in changes:
        parent = path.parent.resolve()
        if not any(parent.is_relative_to(root) for root in roots):
            raise RuntimeError(f"A managed path resolves outside the XDG locations: {path}")


def check_stage(env, changes, fresh):
    cfg_root = config_home()
    with tempfile.TemporaryDirectory(prefix="cerelac-rice-stage-") as tmp:
        tmpdir = Path(tmp)
        staged_cfg = tmpdir / "config"
        staged_runtime = tmpdir / "runtime"
        staged_cfg.mkdir(parents=True, exist_ok=True)
        staged_runtime.mkdir(parents=True, exist_ok=True)
        staged_entry = None
        for path, value in changes.items():
            if value is None or not path.is_relative_to(cfg_root):
                continue
            target = staged_cfg / path.relative_to(cfg_root)
            target.parent.mkdir(parents=True, exist_ok=True)
            if "link" in value:
                target.symlink_to(value["link"])
                continue
            raw = base64.b64decode(value["data"])
            target.write_bytes(raw)
            if target.suffix == ".lua" and shutil.which("luac"):
                command("luac", "-p", target, timeout=10)
            if path == env["config"]:
                staged_entry = target
        if fresh and staged_entry is not None and shutil.which("Hyprland"):
            verify_env = dict(os.environ, XDG_CONFIG_HOME=str(staged_cfg), XDG_RUNTIME_DIR=str(staged_runtime))
            verify_env.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
            hypr.verify_config(staged_entry, verify_env)


def hardware_packages(env, installed_packages):
    wanted = []
    if "AMD" in env["gpu"]:
        wanted.extend(["mesa", "vulkan-radeon"])
    if "Intel" in env["gpu"]:
        wanted.extend(["mesa", "vulkan-intel"])
    if "NVIDIA" in env["gpu"]:
        wanted.append("nvidia-utils")
    return [pkg for pkg in dict.fromkeys(wanted) if pkg not in installed_packages]


def print_plan(env, mode, packages, files, profile, style_choice="classic"):
    print(f"cerelac-rice  |  {mode}  |  default style: {style_choice}")
    print(f"Host: {env['cpu']}, GPU: {', '.join(env['gpu']) or 'undetected'}, "
          f"{'laptop' if env['laptop'] else 'desktop or virtual machine'}")
    print(f"Hyprland: {env['syntax']} configuration at {env['config']} (detected rice: {env.get('detectedRice', 'unknown')})")
    print(f"Integration: {profile}; display manager: {env['displayManager'] or 'undetected'}")
    print("Package transaction: " + (", ".join(packages) if packages else "dependencies already installed"))
    if packages:
        print("Pacman will synchronize and upgrade Arch packages as part of installing dependencies.")
    print(f"Managed files: {len(files)}; recovery journal: {state_home() / 'install-journal.json'}")
    shown = 0
    for path in files:
        if not path.is_relative_to(data_home() / NAME):
            if shown < 18:
                print(f"  {path}")
            shown += 1
    if shown > 18:
        print(f"  … and {shown - 18} more configuration files")
    if profile not in ("portable", "kooldots"):
        print("Existing shortcut ownership is preserved. Open cerelac-rice from the applications menu or bind SUPER+SHIFT+E.")


def parser():
    args = argparse.ArgumentParser(description="Install or recover cerelac-rice on Arch Linux.")
    modes = args.add_mutually_exclusive_group()
    for name in ("fresh", "migrate", "minimal", "repair", "update", "restore", "uninstall"):
        modes.add_argument(f"--{name}", dest="mode", action="store_const", const=name)
    args.add_argument("--style", choices=("classic", "nothing"), default="classic",
                      help="initial desktop style (default: classic)")
    args.add_argument("--dry-run", action="store_true", help="print the installation plan without writing it")
    args.add_argument("--yes", action="store_true", help="approve the displayed installation plan")
    args.add_argument("--with", dest="optional", nargs="+", choices=names("optional.txt") + names("aur.txt"),
                      default=[], metavar="PACKAGE", help="include a supported optional package")
    return args


def approve(options):
    if options.yes:
        return
    if not sys.stdin.isatty() or not ui.confirm("Apply this installation plan?", default=False):
        raise RuntimeError("Installation plan was declined. Use --yes to approve a non-interactive install.")


def removal(installed, manifest, journal, args):
    if not installed:
        print("No managed installation found.")
        return
    changes = {Path(path): row["original"] for path, row in installed["files"].items()}
    ensure_safe_paths(changes)
    for path, row in installed["files"].items():
        if row["mutable"]:
            changes.pop(Path(path))
        elif snapshot(Path(path)) != row["deployed"]:
            raise RuntimeError(f"File was changed outside the installer: {path}. The original remains in {manifest}.")
    print(f"Restore {len(changes)} managed files. Packages and desktop preferences are retained.")
    if not args.dry_run:
        approve(args)
        transact(journal, {**changes, manifest: None})


def interactive_choices(args, env, installed):
    if args.yes or args.dry_run or not sys.stdin.isatty() or args.mode is not None:
        return args.mode, args.style
    ui.banner()
    ui.note(f"Detected: Arch={env['arch']}, Rice={env['detectedRice']}, Syntax={env['syntax']}")
    if installed:
        mode = ui.choose("Select installation action:", ["update", "repair", "uninstall"], default="update")
    elif env["existing"]:
        mode = ui.choose(
            f"Existing {env['detectedRice']} Hyprland setup detected:",
            ["migrate", "dry-run"], default="migrate",
        )
        if mode == "dry-run":
            args.dry_run = True
            mode = "migrate"
    else:
        mode = ui.choose("No existing Hyprland setup found. Choose install profile:", ["fresh", "minimal"], default="fresh")
    style_choice = ui.choose("Select default desktop style:", ["classic", "nothing"], default=args.style)
    return mode, style_choice


def run(args):
    env = environment()
    state = state_home()
    manifest = state / "installation.json"
    journal = state / "install-journal.json"
    if args.mode in ("restore", "uninstall") and os.geteuid() == 0:
        raise RuntimeError("Run recovery as the user who installed cerelac-rice.")
    if args.mode == "restore":
        if args.dry_run:
            print(f"Recovery journal: {journal}; installed files: {manifest}")
        else:
            with locked(state):
                if rollback(journal) or rollback(state / "settings-journal.json"):
                    print("Interrupted managed changes restored.")
                else:
                    removal(read_json(manifest), manifest, journal, args)
        return
    if args.mode == "uninstall":
        if args.dry_run:
            removal(read_json(manifest), manifest, journal, args)
        else:
            with locked(state):
                removal(read_json(manifest), manifest, journal, args)
        return
    if os.geteuid() == 0 or not env["arch"] or not env["programs"]["pacman"]:
        raise RuntimeError("Run as a regular user on Arch Linux with pacman.")
    if args.dry_run:
        install(args, env, manifest, journal)
    else:
        with locked(state):
            install(args, env, manifest, journal)


def install(args, env, manifest, journal):
    if journal.exists():
        raise RuntimeError("An installation was interrupted. Run ./restore.sh first.")
    installed = read_json(manifest)
    chosen_mode, style_choice = interactive_choices(args, env, installed)
    if chosen_mode == "uninstall":
        removal(installed, manifest, journal, args)
        return
    mode = chosen_mode or ("update" if installed else "migrate" if env["existing"] else "fresh")
    if mode in ("update", "repair") and not installed:
        raise RuntimeError("Install first to use repair or update.")
    if mode == "migrate" and not env["existing"]:
        raise RuntimeError("No existing Hyprland configuration to migrate.")
    if mode in ("fresh", "minimal") and env["existing"] and not (installed and installed["fresh"]):
        raise RuntimeError("An existing configuration was found. Use --migrate.")

    changes, fresh, full_fresh, profile = plan_files(env, mode, installed, style_choice)
    ensure_safe_paths(changes)
    inventory = package_inventory()
    installed_packages = {line.split()[0] for line in inventory}
    optional = list(dict.fromkeys(args.optional))
    aur = [name for name in optional if name in names("aur.txt") and name not in installed_packages]
    helper = env["programs"]["yay"] or env["programs"]["paru"]
    wanted = names("required.txt") + (names("desktop.txt") if full_fresh else []) + [
        name for name in optional if name not in names("aur.txt")
    ]
    if full_fresh:
        wanted.extend(hardware_packages(env, installed_packages))
    missing = [package for package in dict.fromkeys(wanted) if package not in installed_packages]
    print_plan(env, mode, missing, changes, profile, style_choice)
    if aur:
        print(f"AUR packages: {', '.join(aur)} via {helper or 'missing yay or paru'}")
    if args.dry_run:
        return

    data_target = xdg("XDG_DATA_HOME", ".local/share")
    while not data_target.exists():
        data_target = data_target.parent
    usage = shutil.disk_usage(data_target)
    if usage.free < 64 * 1024**2:
        raise RuntimeError("At least 64 MiB of free space is required for staging and backups.")
    if aur and not helper:
        raise RuntimeError("The selected AUR packages require an installed yay or paru helper.")
    if (missing or aur) and (env["packageLock"] or not env["programs"]["sudo"]):
        raise RuntimeError("Package installation needs an unlocked pacman database and sudo.")
    approve(args)

    managed = dict(installed["files"]) if installed else {}
    rows = entries(changes)
    for path, entry in managed.items():
        destination = Path(path)
        if destination not in changes and destination.is_relative_to(data_home() / NAME):
            if snapshot(destination) != entry["deployed"]:
                raise RuntimeError(f"Old release file was modified: {destination}")
            changes[destination] = entry["original"]
            rows.extend(entries({destination: entry["original"]}))
    for row in rows:
        path = Path(row["path"])
        previous = managed.get(str(path))
        mutable = (path.parent == project_config() and (path.name.startswith("override.") or path.name in ("preferences.json", "desktop.json")))
        if previous and not previous["mutable"] and row["before"] != previous["deployed"]:
            if mode != "repair" or not path.is_relative_to(data_home() / NAME):
                raise RuntimeError(f"Managed file was edited externally: {path}. Back up the edit before repair.")
        if previous and path.is_relative_to(data_home() / NAME) and row["after"] == previous["original"]:
            managed.pop(str(path))
            continue
        managed[str(path)] = {"original": previous["original"] if previous else row["before"],
                              "deployed": row["after"], "mutable": mutable}
    next_manifest = {
        "schema": 1, "fresh": fresh, "fullFresh": full_fresh, "files": managed,
        "packageInventory": (installed["packageInventory"] if installed else inventory),
    }
    manifest_image = image((json.dumps(next_manifest) + "\n").encode())
    rows.extend(entries({manifest: manifest_image}))

    def prepare():
        if missing:
            option = ["--noconfirm"] if args.yes else []
            subprocess.run(["sudo", "pacman", "-Syu", "--needed", *option, *missing], check=True)
        if aur:
            subprocess.run([helper, "-S", "--needed", *aur], check=True)
        check_stage(env, changes, fresh)

    def health():
        for path, value in changes.items():
            if snapshot(path) != value:
                raise RuntimeError(f"Deployment verification failed for {path}")
        if shutil.which("fc-cache"):
            command("fc-cache", "-f", str(data_home() / "fonts/cerelac-nothing"), check=False, timeout=15)

    transact(journal, changes, health, prepare, rows)
    print("Installation complete. Press SUPER+SHIFT+E or launch cerelac-rice Customization Centre.")
    print("TTY recovery: ./restore.sh   Uninstall: ./uninstall.sh")


def main():
    def interrupted(signum, _frame):
        raise KeyboardInterrupt(f"signal {signum}")

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    try:
        run(parser().parse_args())
    except (KeyboardInterrupt, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"cerelac-rice: {error or 'interrupted'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
