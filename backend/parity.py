"""Compare the repository payload with the source workstation."""
import hashlib
import json
import os
import re
import stat
from pathlib import Path

from .common import ROOT

CLASSIC = ROOT / "config/classic"

EXCLUDED_HOST_SUBPATHS = {
    "hypr": lambda rel: (
        rel.parts[0] in ("v2.3.28.3", "LegacyConfigs")
        or rel.name in ("dots-tui", "dots-tui-ubuntu-2404", "UserKeybinds.conf", ".initial_startup_done")
        or rel.suffix == ".bak" or "LegacyConfigs" in rel.parts
        or "tests" in rel.parts
        or rel.parts[0] == "wallpaper_effects"
        or (rel.parts[0] == "rofi" and rel.name.startswith(".current_wallpaper"))
    ),
    "quickshell": lambda rel: rel.parts[0] == "glyph-launcher.pre-bar.bak",
    "gtk-3.0": lambda rel: rel.name == "bookmarks",
}


def _digest(path):
    if path.is_symlink():
        return {"link": os.readlink(path)}
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "mode": stat.S_IMODE(path.stat().st_mode)}


def compare_tree(host_dir, pkg_dir, skip=lambda _rel: False):
    if not host_dir.exists() and not pkg_dir.exists():
        return {"missingInPkg": [], "extraInPkg": [], "modified": [], "identicalCount": 0}

    host_files = {}
    if host_dir.is_dir():
        for p in sorted(host_dir.rglob("*")):
            if not (p.is_file() or p.is_symlink()):
                continue
            rel = p.relative_to(host_dir)
            if skip(rel):
                continue
            host_files[str(rel)] = _digest(p)

    pkg_files = {}
    if pkg_dir.is_dir():
        for p in sorted(pkg_dir.rglob("*")):
            if not (p.is_file() or p.is_symlink()):
                continue
            rel = p.relative_to(pkg_dir)
            pkg_files[str(rel)] = _digest(p)

    missing = sorted(set(host_files) - set(pkg_files))
    extra = sorted(set(pkg_files) - set(host_files))
    modified = []
    identical = 0
    for key in sorted(set(host_files) & set(pkg_files)):
        if host_files[key] != pkg_files[key]:
            modified.append({"path": key, "host": host_files[key], "pkg": pkg_files[key]})
        else:
            identical += 1
    return {
        "identicalCount": identical,
        "missingInPkg": missing,
        "extraInPkg": extra,
        "modified": modified,
    }


def _lua_includes_resolve(hypr_root):
    entry = hypr_root / "hyprland.lua"
    unresolved = []
    if not entry.is_file():
        return ["missing hyprland.lua"]
    for name in re.findall(r'load_module\(\s*"([^"]+)"\s*\)', entry.read_text()):
        if not (hypr_root / "lua" / f"{name}.lua").is_file():
            unresolved.append(f"lua/{name}.lua")
    for folder in ("configs", "UserConfigs", "lua"):
        d = hypr_root / folder
        if not d.is_dir():
            continue
        for lua_file in sorted(d.glob("*.lua")):
            text = lua_file.read_text(errors="ignore")
            for sub in re.findall(r'hyprDir\s*\.\.\s*"/([^"]+\.lua)"', text):
                if not (hypr_root / sub).is_file():
                    unresolved.append(sub)
    return sorted(set(unresolved))


def _script_references_resolve(hypr_root):
    text_sources = []
    for folder in ("configs", "UserConfigs", "lua"):
        d = hypr_root / folder
        if d.is_dir():
            for f in d.glob("*.lua"):
                text_sources.append(f.read_text(errors="ignore"))
    missing = []
    for text in text_sources:
        for rel in re.findall(r'\$HOME/\.config/hypr/([A-Za-z0-9_./-]+)', text):
            target = hypr_root / rel
            if not target.exists():
                missing.append(rel)
    return sorted(set(missing))


def report():
    home = Path.home()
    cfg = home / ".config"
    folders = (
        "hypr", "quickshell", "swaync", "wallust", "wlogout", "kitty", "ghostty",
        "gtk-3.0", "gtk-4.0", "qt5ct", "qt6ct", "Kvantum", "starship", "nwg-look",
        "nwg-displays", "nwg-dock-hyprland", "fastfetch", "cava", "btop", "swappy", "Thunar", "rofi",
    )
    tree_diffs = {}
    for name in folders:
        tree_diffs[name] = compare_tree(cfg / name, CLASSIC / name, EXCLUDED_HOST_SUBPATHS.get(name, lambda _r: False))

    tree_diffs["local-state-rice"] = compare_tree(home / ".local/state/rice", CLASSIC / "local-state-rice")
    tree_diffs["systemd-user"] = compare_tree(cfg / "systemd/user", CLASSIC / "systemd-user")
    roots = ROOT / "assets/themes"
    for name in ("Flat-Remix-GTK-Blue-Dark", "Flat-Remix-GTK-Blue-Light"):
        tree_diffs[name] = compare_tree(home / ".themes" / name, roots / name)
    shell = ("zshrc", "zprofile")
    home_files = {name: {
        "source": _digest(home / f".{name}") if (home / f".{name}").is_file() else None,
        "payload": _digest(CLASSIC / name),
    } for name in shell}
    scripts = CLASSIC / "hypr/scripts"
    menu = scripts / "Kool_Quick_Settings.sh"
    viewer = scripts / "KeyBinds.sh"
    system_binds = (CLASSIC / "hypr/configs/system_keybinds.lua").read_text()

    return {
        "treeParity": tree_diffs,
        "homeFiles": home_files,
        "unresolvedLuaIncludes": _lua_includes_resolve(CLASSIC / "hypr"),
        "unresolvedScriptRefs": _script_references_resolve(CLASSIC / "hypr"),
        "waybarConfigTarget": os.readlink(CLASSIC / "hypr/waybar/config") if (CLASSIC / "hypr/waybar/config").is_symlink() else None,
        "waybarStyleTarget": os.readlink(CLASSIC / "hypr/waybar/style.css") if (CLASSIC / "hypr/waybar/style.css").is_symlink() else None,
        "rofiConfigTarget": os.readlink(CLASSIC / "hypr/rofi/config.rasi") if (CLASSIC / "hypr/rofi/config.rasi").is_symlink() else None,
        "customizationMenu": menu.is_file() and os.access(menu, os.X_OK) and
        bool(re.search(r'"SUPER SHIFT",\s*"E",\s*exec_cmd\("\$HOME/\.config/hypr/scripts/Kool_Quick_Settings\.sh"\)',
                       system_binds)),
        "keybindingViewer": viewer.is_file() and os.access(viewer, os.X_OK) and "KeyBinds.sh" in system_binds,
    }


def main():
    print(json.dumps(report(), indent=2))


if __name__ == "__main__":
    main()
