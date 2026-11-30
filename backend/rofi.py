"""Run the licensed upstream Rofi themes from a project-owned cache."""
import json
import re
import shutil
import subprocess
from pathlib import Path

from .common import ROOT, atomic_write, config_home, xdg
from .wallpaper import history

LIBRARY = ROOT / "themes/kooldots/rofi"


def catalog():
    return [path.stem for path in sorted(LIBRARY.glob("*.rasi"))]


def rasi_path(path):
    return json.dumps(str(path), ensure_ascii=False)


def style(name):
    if not isinstance(name, str) or name not in catalog():
        raise ValueError("Unknown upstream Rofi theme")
    original = (LIBRARY / (name + ".rasi")).read_text()
    external = config_home() / "rofi/wallust/colors-rofi.rasi"
    default = LIBRARY.parent / "rofi-palette.rasi"
    palette = external if external.is_file() else default
    content = original.replace('"~/.config/rofi/wallust/colors-rofi.rasi"', rasi_path(palette))
    walls = history()
    active = Path(walls[0]["path"]) if walls else config_home() / "rofi/.current_wallpaper"
    if active.is_file():
        return content.replace('"~/.config/rofi/.current_wallpaper"', rasi_path(active))
    return re.sub(r'(?m)^\s*background-image\s*:\s*url\("~/.config/rofi/\.current_wallpaper",\s*width\);\n', "\n", content)


def launch(name):
    if not shutil.which("rofi"):
        raise RuntimeError("The Rofi launcher is unavailable")
    content = style(name)
    folder = xdg("XDG_CACHE_HOME", ".cache") / "cerelac-rice"
    target = folder / (name + ".rasi")
    atomic_write(target, content.encode())
    subprocess.Popen(["rofi", "-config", target, "-show", "drun"], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
