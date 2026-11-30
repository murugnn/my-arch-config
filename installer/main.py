"""Build and apply a faithful, reversible Arch installation plan for the captured desktop."""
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

from backend import hypr
from backend.common import (
    NAME, ROOT, command, config_home, data_home, locked, project_config, read_json, state_home, xdg,
)
from backend.transaction import entries, image, rollback, snapshot, transact
from installer import ui

MARK = "cerelac-rice managed loader"


def install_home():
    """Return home root matching XDG_CONFIG_HOME in tests or real HOME on host."""
    cfg = config_home()
    real_home = Path.home()
    if cfg.parent == real_home:
        return real_home
    return cfg.parent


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
        "rofi", "awww", "swww", "wallust", "wpctl", "nmcli", "lspci", "systemctl", "gum", "git", "fc-cache",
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
        "drmOutputs": connected_drm_outputs(),
        "virt": detect_virt(),
        "laptop": any(Path("/sys/class/power_supply").glob("BAT*")),
        "displayManager": Path("/etc/systemd/system/display-manager.service").resolve().stem
            if Path("/etc/systemd/system/display-manager.service").is_symlink() else None,
        "packageLock": Path("/var/lib/pacman/db.lck").exists(),
    }


def release_files():
    for folder in ("backend", "themes"):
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
    if syntax == "lua":
        load = f"do\n    local path = {hypr.lua_string(str(overlay))}\n    local file = io.open(path)\n    if file then file:close(); dofile(path) end\nend"
    else:
        if any(char in str(overlay) for char in "\n\r#\\ "):
            raise RuntimeError("The Hyprlang generated source requires an XDG path without spaces or special characters")
        load = f"source = {overlay}"
    return f"{source.rstrip()}\n\n{start}\n{load}\n{end}\n"


def _add_tree(changes, src_root, dst_root, preserve_exec=True):
    if not src_root.is_dir():
        return
    for path in sorted(src_root.rglob("*")):
        rel = path.relative_to(src_root)
        dest = dst_root / rel
        if path.is_symlink():
            changes[dest] = {"link": os.readlink(path), "owner": [os.geteuid(), os.getegid()]}
        elif path.is_file():
            mode = 0o755 if (preserve_exec and os.access(path, os.X_OK)) else 0o644
            changes[dest] = image(path.read_bytes(), mode)


def _portable_hardware_overrides(changes, env, config):
    """Apply monitor/VM/GPU adaptations strictly when target hardware differs from physical host."""
    hypr_dir = config.parent
    outputs = env.get("drmOutputs") or []
    virt = env.get("virt")
    gpu = env.get("gpu") or []

    # 1. Monitor adaptation when host 'eDP-1' is absent (e.g., VirtualBox Virtual-1 or desktop display)
    if outputs and "eDP-1" not in outputs:
        primary = outputs[0]
        monitors_lua = (
            "-- Portable monitor configuration adapted for detected display output.\n"
            f'hl.monitor({{\n    output = "{primary}",\n    mode = "preferred",\n    position = "auto",\n    scale = "1",\n}})\n'
        )
        workspaces_lua = (
            "-- Portable workspace rule adapted for detected display output.\n"
            f'hl.workspace_rule({{ workspace = "2", monitor = "{primary}", layout = "master" }})\n'
        )
        changes[hypr_dir / "UserConfigs/monitors.lua"] = image(monitors_lua.encode("utf-8"), 0o644)
        changes[hypr_dir / "UserConfigs/workspaces.lua"] = image(workspaces_lua.encode("utf-8"), 0o644)

    extra_loads = []
    # 2. Isolated VM compatibility overrides (never deployed on physical hardware)
    if virt in ("oracle", "virtualbox", "kvm", "qemu", "vmware"):
        vm_lua = (
            f"-- Isolated VM compatibility overrides (detected: {virt}). Never active on physical hardware.\n"
            'hl.env("WLR_NO_HARDWARE_CURSORS", "1")\n'
            'hl.env("WLR_RENDERER_ALLOW_SOFTWARE", "1")\n'
            "hl.config({\n"
            "  cursor = {\n"
            "    no_hardware_cursors = 1,\n"
            "  },\n"
            "})\n"
        )
        vm_path = hypr_dir / "UserConfigs/vm_overrides.lua"
        changes[vm_path] = image(vm_lua.encode("utf-8"), 0o644)
        extra_loads.append(f'pcall(dofile, {hypr.lua_string(str(vm_path))})')

    # 3. Isolated NVIDIA environment overrides when NVIDIA GPU is detected
    if "NVIDIA" in gpu:
        nv_lua = (
            "-- Isolated NVIDIA overrides.\n"
            'hl.env("LIBVA_DRIVER_NAME", "nvidia")\n'
            'hl.env("__GLX_VENDOR_LIBRARY_NAME", "nvidia")\n'
            'hl.env("NVD_BACKEND", "direct")\n'
            'hl.env("GSK_RENDERER", "ngl")\n'
        )
        nv_path = hypr_dir / "UserConfigs/nvidia_overrides.lua"
        changes[nv_path] = image(nv_lua.encode("utf-8"), 0o644)
        extra_loads.append(f'pcall(dofile, {hypr.lua_string(str(nv_path))})')

    if extra_loads and config in changes:
        existing_entry = base64.b64decode(changes[config]["data"]).decode("utf-8")
        changes[config] = image((existing_entry.rstrip() + "\n" + "\n".join(extra_loads) + "\n").encode("utf-8"), 0o644)


def _stage_captured_desktop(changes, env, config):
    classic_root = ROOT / "config/classic"
    if not classic_root.is_dir():
        return False
    cfg_base = config_home()
    home_root = install_home()
    state_base = xdg("XDG_STATE_HOME", ".local/state")

    # 1. Exact ~/.config/* directories
    cfg_folders = (
        "hypr", "quickshell", "swaync", "wallust", "wlogout", "kitty", "ghostty",
        "gtk-3.0", "gtk-4.0", "qt5ct", "qt6ct", "Kvantum", "starship", "nwg-look",
        "nwg-displays", "nwg-dock-hyprland", "fastfetch", "cava", "btop", "swappy", "Thunar",
    )
    for folder in cfg_folders:
        _add_tree(changes, classic_root / folder, cfg_base / folder)

    # 2. Exact ~/.config/systemd/user/*.d drop-ins
    _add_tree(changes, classic_root / "systemd-user", cfg_base / "systemd/user")

    # 3. Exact ~/.local/state/rice/{bar-mode,glyph.json,glyph-rules.json}
    _add_tree(changes, classic_root / "local-state-rice", state_base / "rice", preserve_exec=False)

    # 4. Portable shell config (.zprofile, .zshrc) if absent or in real fresh install
    for src_name, dst_name in (("zprofile", ".zprofile"), ("zshrc", ".zshrc")):
        src = classic_root / src_name
        dst = home_root / dst_name
        if src.is_file() and not dst.exists():
            changes[dst] = image(src.read_bytes(), 0o644)

    # 5. Bundled host fonts -> $XDG_DATA_HOME/fonts/cerelac
    _add_tree(changes, ROOT / "assets/fonts", data_home() / "fonts/cerelac", preserve_exec=False)

    # 6. Bundled Flat-Remix GTK themes -> $HOME/.themes & $XDG_DATA_HOME/themes
    _add_tree(changes, ROOT / "assets/themes", home_root / ".themes", preserve_exec=False)

    # 7. Cursor fallback default -> $HOME/.icons/default/index.theme
    cursor_default = home_root / ".icons/default/index.theme"
    if not cursor_default.exists():
        changes[cursor_default] = image(b"[Icon Theme]\nName=Default\nComment=Default Cursor Theme\nInherits=Bibata-Modern-Ice\n", 0o644)

    # 8. Bundled redistributable wallpapers + active wallpaper baseline link
    walls_src = ROOT / "assets/wallpapers"
    walls_dst = home_root / "Pictures/wallpapers"
    if walls_src.is_dir():
        for w in sorted(walls_src.iterdir()):
            if w.is_file():
                changes[walls_dst / w.name] = image(w.read_bytes(), 0o644)
        default_wall = walls_dst / "Night monochrome.jpg"
        if not (walls_src / "Night monochrome.jpg").is_file():
            first = next((w for w in sorted(walls_src.iterdir()) if w.is_file()), None)
            if first:
                default_wall = walls_dst / first.name
        rofi_link = cfg_base / "hypr/rofi/.current_wallpaper"
        if not rofi_link.exists() and not rofi_link.is_symlink():
            changes[rofi_link] = {"link": str(default_wall), "owner": [os.geteuid(), os.getegid()]}
        wall_current = cfg_base / "hypr/wallpaper_effects/.wallpaper_current"
        if not wall_current.exists() and (walls_src / default_wall.name).is_file():
            changes[wall_current] = image((walls_src / default_wall.name).read_bytes(), 0o644)

    # 9. Usable TTY Hyprland launch helper
    launcher_bin = home_root / ".local/bin/start-cerelac-hyprland"
    launch_script = (
        "#!/usr/bin/env sh\n"
        "set -eu\n"
        'export XDG_CURRENT_DESKTOP=Hyprland\n'
        'export XDG_SESSION_DESKTOP=Hyprland\n'
        'export XDG_SESSION_TYPE=wayland\n'
        'if command -v start-hyprland >/dev/null 2>&1; then\n'
        '  exec dbus-run-session start-hyprland "$@"\n'
        'fi\n'
        'exec dbus-run-session Hyprland "$@"\n'
    )
    changes[launcher_bin] = image(launch_script.encode("utf-8"), 0o755)

    # 10. Apply isolated hardware/VM adaptations if needed (never overwrites physical defaults)
    _portable_hardware_overrides(changes, env, config)
    return True


def plan_files(env, mode, installed, style_choice="classic"):
    data = data_home() / NAME
    config = env["config"]
    previous = installed.get("files", {}) if installed else {}
    fresh = mode in ("fresh", "minimal") if installed is None else installed["fresh"]
    is_full_fresh = (mode == "fresh") or (installed is not None and installed.get("fullFresh", False))
    changes = {}
    for source, relative in release_files():
        changes[data / relative] = image(source.read_bytes(), 0o700 if relative.parts[0] == "bin" else 0o600)

    overlay = project_config() / f"override.{env['syntax']}"
    if not overlay.exists():
        changes[overlay] = image(b"-- Managed by cerelac-rice.\n" if env["syntax"] == "lua" else b"# Managed by cerelac-rice.\n")
    settings = project_config() / "install.json"
    which_settings = "portable" if fresh else env.get("detectedRice", "external")

    if fresh:
        if is_full_fresh and _stage_captured_desktop(changes, env, config):
            which_settings = "kooldots"
        else:
            binary = shlex.quote(str(data / "bin/cerelac-rice"))
            source = (ROOT / "config/hypr/fresh.lua").read_text()
            source += (ROOT / "config/hypr/animations.lua").read_text()
            source += f'\nhl.bind("SUPER + Return", hl.dsp.exec_cmd("kitty"), {{ description = "Open terminal" }})\n'
            source += f'hl.bind("SUPER + SHIFT + E", hl.dsp.exec_cmd({hypr.lua_string(binary + " settings")}), {{ description = "Desktop settings" }})\n'
            changes[config] = image(hook(source, "lua").encode())
            for basename in ("hyprlock.conf", "hypridle.conf"):
                path = config.parent / basename
                if str(path) in previous or not (path.exists() or path.is_symlink()):
                    changes[path] = image((ROOT / "config/hypr" / basename).read_bytes())
    else:
        if config.is_symlink():
            raise RuntimeError(f"Entrypoint is a symlink. A managed loader needs a regular file: {config}")
        source = config.read_text()
        current = snapshot(config)
        # Preserve existing desktop untouched during --migrate (add safe loader hook only, do not hijack SUPER+SHIFT+E).
        changes[config] = image(hook(source, env["syntax"]).encode(), current["mode"], current["owner"])

    metadata = {"mode": mode, "profile": which_settings, "syntax": env["syntax"], "fullFresh": is_full_fresh, "style": style_choice}
    changes[settings] = image((json.dumps(metadata, indent=2) + "\n").encode())
    return changes, fresh, is_full_fresh, which_settings


def ensure_safe_paths(changes):
    home_root = install_home().resolve()
    roots = [
        config_home().resolve(),
        data_home().resolve(),
        xdg("XDG_STATE_HOME", ".local/state").resolve(),
        (home_root / ".themes").resolve(),
        (home_root / ".icons").resolve(),
        (home_root / ".local/bin").resolve(),
        (home_root / "Pictures/wallpapers").resolve(),
    ]
    direct_home_files = {(home_root / ".zshrc").resolve(), (home_root / ".zprofile").resolve()}
    for path in changes:
        resolved_parent = path.parent.resolve()
        if path.resolve() in direct_home_files:
            continue
        if not any(resolved_parent == root or resolved_parent.is_relative_to(root) for root in roots):
            raise RuntimeError(f"A managed path resolves outside permitted locations: {path}")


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
    if env.get("virt") in ("oracle", "virtualbox"):
        wanted.extend(["mesa", "virtualbox-guest-utils"])
    return [pkg for pkg in dict.fromkeys(wanted) if pkg not in installed_packages]


def post_install_setup(env, full_fresh, yes=False):
    """Install non-package upstream themes/zsh plugins and configure user services on fresh installs."""
    home_root = install_home()
    if home_root != Path.home():
        return
    if shutil.which("fc-cache"):
        command("fc-cache", "-f", str(data_home() / "fonts/cerelac"), check=False, timeout=20)
    if not full_fresh:
        return
    icons_dir = home_root / ".icons"
    # Install Flat-Remix icons & Bibata cursor via JaKooLit/GTK-themes-icons when missing
    if not (icons_dir / "Flat-Remix-Blue-Dark").is_dir() or not (icons_dir / "Bibata-Modern-Ice").is_dir():
        if env["programs"].get("git"):
            with tempfile.TemporaryDirectory(prefix="cerelac-gtk-icons-") as tmp:
                clone_dir = Path(tmp) / "GTK-themes-icons"
                res = command("git", "clone", "--depth=1", "https://github.com/JaKooLit/GTK-themes-icons.git",
                              str(clone_dir), check=False, timeout=180)
                if res.returncode == 0 and (clone_dir / "auto-extract.sh").is_file():
                    sub_env = {**os.environ, "HOME": str(home_root)}
                    subprocess.run(["bash", str(clone_dir / "auto-extract.sh")], cwd=str(clone_dir), env=sub_env, check=False)

    # Install Oh-My-Zsh + plugins if missing so .zshrc runs cleanly
    omz_dir = home_root / ".oh-my-zsh"
    if not omz_dir.is_dir() and env["programs"].get("git"):
        command("git", "clone", "--depth=1", "https://github.com/ohmyzsh/ohmyzsh.git", str(omz_dir), check=False, timeout=120)
        custom_plugins = omz_dir / "custom/plugins"
        custom_plugins.mkdir(parents=True, exist_ok=True)
        for repo_url, name in (
            ("https://github.com/zsh-users/zsh-autosuggestions.git", "zsh-autosuggestions"),
            ("https://github.com/zsh-users/zsh-syntax-highlighting.git", "zsh-syntax-highlighting"),
        ):
            target = custom_plugins / name
            if not target.is_dir():
                command("git", "clone", "--depth=1", repo_url, str(target), check=False, timeout=90)

    # Configure user systemd units matching host physical desktop (real home installs only)
    if env["programs"].get("systemctl"):
        command("systemctl", "--user", "daemon-reload", check=False, timeout=10)
        for unit in ("pipewire.socket", "pipewire-pulse.socket", "wireplumber.service", "hyprpolkitagent.service"):
            command("systemctl", "--user", "enable", unit, check=False, timeout=10)
        # Mask swaync & waybar in systemd when bar-mode=glyph (GlyphShell.sh --waybar unmasks them when toggled)
        for masked in ("waybar.service", "swaync.service"):
            command("systemctl", "--user", "mask", masked, check=False, timeout=10)


def print_plan(env, mode, packages, aur_packages, files, profile):
    print(f"cerelac-rice  |  {mode}  |  profile: {profile}")
    print(f"Host: {env['cpu']}, GPU: {', '.join(env['gpu']) or 'undetected'}, "
          f"virt: {env.get('virt') or 'physical'}, "
          f"{'laptop' if env['laptop'] else 'desktop/VM'}")
    print(f"Hyprland: {env['syntax']} configuration at {env['config']} (detected rice: {env.get('detectedRice', 'none')})")
    print(f"DRM outputs: {', '.join(env.get('drmOutputs') or []) or 'none'}; display manager: {env['displayManager'] or 'tty'}")
    print("Official packages: " + (", ".join(packages) if packages else "dependencies already installed"))
    if aur_packages:
        helper = env["programs"].get("yay") or env["programs"].get("paru")
        print(f"AUR packages ({helper or 'missing yay/paru'}): {', '.join(aur_packages)}")
    print(f"Managed files: {len(files)}; recovery journal: {state_home() / 'install-journal.json'}")
    shown = 0
    for path in files:
        if not path.is_relative_to(data_home() / NAME):
            if shown < 18:
                print(f"  {path}")
            shown += 1
    if shown > 18:
        print(f"  … and {shown - 18} more configuration files")


def parser():
    args = argparse.ArgumentParser(description="Install or recover cerelac-rice on Arch Linux.")
    modes = args.add_mutually_exclusive_group()
    for name in ("fresh", "migrate", "minimal", "repair", "update", "restore", "uninstall"):
        modes.add_argument(f"--{name}", dest="mode", action="store_const", const=name)
    args.add_argument("--style", choices=("classic", "nothing"), default="classic",
                      help="initial desktop style (default: classic)")
    args.add_argument("--dry-run", action="store_true", help="print the installation plan without writing it")
    args.add_argument("--yes", action="store_true", help="approve the displayed installation plan")
    args.add_argument("--skip-aur", action="store_true", help="skip AUR package installation")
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
        return args.mode
    ui.banner("Arch Linux · Hyprland · Exact Host Classic Rice")
    ui.note(f"Detected: Arch={env['arch']}, Rice={env['detectedRice']}, Outputs={env['drmOutputs']}, Virt={env['virt'] or 'physical'}")
    if installed:
        return ui.choose("Select installation action:", ["update", "repair", "uninstall"], default="update")
    if env["existing"]:
        choice = ui.choose(
            f"Existing {env['detectedRice']} Hyprland setup detected:",
            ["migrate", "dry-run"], default="migrate",
        )
        if choice == "dry-run":
            args.dry_run = True
            return "migrate"
        return choice
    return ui.choose("No existing Hyprland setup found. Choose install profile:", ["fresh", "minimal"], default="fresh")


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
    chosen_mode = interactive_choices(args, env, installed)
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

    changes, fresh, full_fresh, profile = plan_files(env, mode, installed, args.style)
    ensure_safe_paths(changes)
    inventory = package_inventory()
    installed_packages = {line.split()[0] for line in inventory}
    optional = list(dict.fromkeys(args.optional))

    aur_wanted = (names("aur.txt") if (full_fresh and not args.skip_aur) else []) + [
        name for name in optional if name in names("aur.txt")
    ]
    aur = [name for name in dict.fromkeys(aur_wanted) if name not in installed_packages]
    explicit_aur = any(name in names("aur.txt") for name in optional)
    helper = env["programs"]["yay"] or env["programs"]["paru"]

    wanted = names("required.txt") + (names("desktop.txt") if full_fresh else []) + [
        name for name in optional if name not in names("aur.txt")
    ]
    if full_fresh:
        wanted.extend(hardware_packages(env, installed_packages))
    missing = [package for package in dict.fromkeys(wanted) if package not in installed_packages]

    print_plan(env, mode, missing, aur, changes, profile)
    if args.dry_run:
        return

    data_target = xdg("XDG_DATA_HOME", ".local/share")
    while not data_target.exists():
        data_target = data_target.parent
    usage = shutil.disk_usage(data_target)
    if usage.free < 64 * 1024**2:
        raise RuntimeError("At least 64 MiB of free space is required for staging and backups.")
    if explicit_aur and aur and not helper:
        raise RuntimeError("The selected AUR packages require an installed yay or paru helper.")
    if (missing or (aur and helper)) and (env["packageLock"] or not env["programs"]["sudo"]):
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
        nonlocal helper
        if missing:
            option = ["--noconfirm"] if args.yes else []
            subprocess.run(["sudo", "pacman", "-Syu", "--needed", *option, *missing], check=True)
        if aur and not helper and install_home() == Path.home() and shutil.which("git"):
            option = ["--noconfirm"] if args.yes else []
            subprocess.run(["sudo", "pacman", "-S", "--needed", *option, "base-devel", "git"], check=True)
            with tempfile.TemporaryDirectory(prefix="cerelac-yay-") as tmp_yay:
                yay_repo = Path(tmp_yay) / "yay-bin"
                subprocess.run(["git", "clone", "--depth=1", "https://aur.archlinux.org/yay-bin.git", str(yay_repo)], check=True)
                subprocess.run(["makepkg", "-si", *option], cwd=str(yay_repo), check=True)
            helper = shutil.which("yay") or shutil.which("paru")
        if aur and helper:
            option = ["--noconfirm"] if args.yes else []
            subprocess.run([helper, "-S", "--needed", *option, *aur], check=True)
        elif aur:
            print(f"Notice: AUR helper (yay/paru) not found. Install AUR packages separately: {' '.join(aur)}")
        check_stage(env, changes, fresh)

    def health():
        for path, value in changes.items():
            if snapshot(path) != value:
                raise RuntimeError(f"Deployment verification failed for {path}")

    transact(journal, changes, health, prepare, rows)
    post_install_setup(env, full_fresh, yes=args.yes)
    print("Installation complete.")
    print("Launch Hyprland from TTY with: start-cerelac-hyprland  (or Hyprland / start-hyprland)")
    print("Customization menu: SUPER+SHIFT+E (original Kool_Quick_Settings.sh)")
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
