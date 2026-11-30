"""Apply wallpapers with the available daemon (awww/swww) and maintain local history."""
import json
import random
import shutil
import subprocess
from pathlib import Path

from .common import ROOT, command, config_home, locked, read_json, state_home, write_json

EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".avif"}
TRANSITIONS = ("none", "simple", "fade", "wipe", "grow", "outer", "random")


def available_backends():
    found = []
    for tool in ("awww", "swww"):
        if shutil.which(tool):
            running = command(tool, "query", check=False, timeout=3).returncode == 0
            found.append({"name": tool, "running": running})
    return found


def backend():
    for tool in ("awww", "swww"):
        if shutil.which(tool):
            if command(tool, "query", check=False, timeout=3).returncode == 0:
                return tool
            daemon = f"{tool}-daemon"
            if shutil.which(daemon):
                subprocess.Popen([daemon], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                for _ in range(15):
                    if command(tool, "query", check=False, timeout=2).returncode == 0:
                        return tool
    raise RuntimeError("No supported awww or swww wallpaper daemon was detected")


def history():
    return read_json(state_home() / "wallpapers.json", [])


def bundled_wallpapers():
    folders = [ROOT / "assets/wallpapers/nothing", Path.home() / "Pictures/Wallpapers", Path.home() / "Pictures/wallpapers"]
    seen = set()
    items = []
    for directory in folders:
        if directory.is_dir():
            for path in sorted(directory.iterdir()):
                if path.is_file() and path.suffix.lower() in EXTENSIONS and str(path) not in seen:
                    seen.add(str(path))
                    items.append(str(path))
    return items[:1000]


def apply(value, monitor="", transition="fade", sync_wallust=False):
    path = Path(value).expanduser().resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
        raise ValueError("Choose a supported image file")
    if transition not in TRANSITIONS:
        raise ValueError("Unknown wallpaper transition")
    from .hypr import query
    if monitor and monitor not in {output["name"] for output in query("monitors")}:
        raise ValueError("The wallpaper monitor is disconnected")
    with locked(state_home()):
        parts = ["--outputs", monitor] if monitor else []
        command(backend(), "img", "--transition-type", transition, *parts, path, timeout=20)
        record = {"path": str(path), "monitor": monitor}
        write_json(state_home() / "wallpapers.json", [record, *[row for row in history() if row != record][:39]])
        # Update KoolDots current wallpaper symlink if present
        rofi_link = config_home() / "hypr/rofi/.current_wallpaper"
        if rofi_link.parent.is_dir():
            if rofi_link.is_symlink() or rofi_link.exists():
                rofi_link.unlink()
            rofi_link.symlink_to(path)
        if sync_wallust:
            wallust_script = config_home() / "hypr/scripts/WallustSwww.sh"
            if wallust_script.is_file() and shutil.which("wallust"):
                subprocess.Popen(["bash", str(wallust_script), str(path)], start_new_session=True,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return record


def collection(value):
    directory = Path(value).expanduser().resolve(strict=True)
    if not directory.is_dir():
        raise ValueError("Choose a wallpaper directory")
    return sorted(str(path) for path in directory.iterdir()
                  if path.is_file() and path.suffix.lower() in EXTENSIONS)[:1000]


def random_wallpaper(directory, monitor="", transition="fade"):
    candidates = collection(directory)
    if not candidates:
        raise ValueError("The collection contains no supported wallpaper files")
    recent = next((entry["path"] for entry in history() if entry["monitor"] == monitor), None)
    alternatives = [path for path in candidates if path != recent]
    return apply(random.choice(alternatives or candidates), monitor, transition)


def generate(path):
    image_path = Path(path).expanduser().resolve(strict=True)
    if not shutil.which("wallust"):
        raise RuntimeError("Wallust is required for wallpaper color generation")
    state = state_home()
    with locked(state):
        folder = state / "wallust"
        folder.mkdir(mode=0o700, exist_ok=True)
        template = folder / "palette.json"
        template.write_text('{"background":"{{background}}","surface":"{{color0}}",'
                            '"foreground":"{{foreground}}","muted":"{{color7}}","accent":"{{color1}}"}\n')
        config = folder / "wallust.toml"
        output = folder / "generated.json"
        config.write_text(
            'backend = "fastresize"\ncolor_space = "lab"\npalette = "dark"\n'
            '[templates.palette]\n'
            f'template = {json.dumps(str(template))}\ntarget = {json.dumps(str(output))}\n'
        )
        output.unlink(missing_ok=True)
        command("wallust", "-C", config, "run", "-q", "-s", image_path, timeout=30)
        return {**read_json(output), "label": "Wallpaper colors"}
