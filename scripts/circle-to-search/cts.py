#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Attribution: Direct Google Lens browser form concept adapted from
# Ronin-CK/QuickSnip (MIT) and lonerOrz/nshot (BSD-3-Clause); irregular
# ImageMagick polygon masking adapted from thesleepingsage/hypr-lens (GPLv3).
"""Core geometry, privacy, cropping, OCR, and search utilities for Circle to Search."""

from __future__ import annotations

import argparse
import base64
import fcntl
import json
import math
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Callable, Iterable, Sequence

APP_NAME = "cerelac-circle-to-search"
DEFAULT_LENS_UPLOAD_URL = "https://lens.google.com/v3/upload"
DEFAULT_LENS_FALLBACK_URL = "https://images.google.com/"

DEFAULT_SETTINGS: dict[str, object] = {
    "selectionMode": "circle",          # circle | freehand | rectangle
    "autoSearch": True,
    "showToolbar": True,
    "searchProvider": "google_lens",    # google_lens | bing_visual | yandex_images
    "textSearchEngine": "google",       # google | duckduckgo | bing | brave
    "ocrLanguage": "eng",
    "translateLanguage": "en",
    "outlineColor": "wallust",          # "wallust" or #RRGGBB / #AARRGGBB
    "backgroundDim": 0.45,
    "animationSpeed": "normal",         # fast | normal | slow | off
    "saveDirectory": "~/Pictures/Screenshots/CircleToSearch",
    "browserBehavior": "default",       # default | clipboard_only
    "imageRetention": "ephemeral",      # ephemeral | retain_120s | manual
}

TEXT_SEARCH_TEMPLATES = {
    "google": "https://www.google.com/search?q={q}",
    "duckduckgo": "https://duckduckgo.com/?q={q}",
    "bing": "https://www.bing.com/search?q={q}",
    "brave": "https://search.brave.com/search?q={q}",
}

IMAGE_PROVIDER_FALLBACK_URLS = {
    "google_lens": DEFAULT_LENS_FALLBACK_URL,
    "bing_visual": "https://www.bing.com/visualsearch",
    "yandex_images": "https://yandex.com/images/",
}

VALID_MODES = {"circle", "freehand", "rectangle"}
VALID_PROVIDERS = set(IMAGE_PROVIDER_FALLBACK_URLS)
VALID_ENGINES = set(TEXT_SEARCH_TEMPLATES)
VALID_SPEEDS = {"fast", "normal", "slow", "off"}
VALID_BROWSERS = {"default", "clipboard_only"}
VALID_RETENTIONS = {"ephemeral", "retain_120s", "manual"}


def xdg_dir(env_var: str, fallback_rel: str) -> Path:
    raw = os.environ.get(env_var, "").strip()
    if raw:
        return Path(raw).expanduser()
    return Path.home() / fallback_rel


def settings_path() -> Path:
    return xdg_dir("XDG_CONFIG_HOME", ".config") / APP_NAME / "settings.json"


def validate_setting(key: str, value: object) -> object:
    if key not in DEFAULT_SETTINGS:
        raise ValueError(f"Unknown Circle to Search setting: {key}")
    if key == "selectionMode":
        text = str(value).strip().lower()
        if text not in VALID_MODES:
            raise ValueError(f"Invalid selectionMode: {value}")
        return text
    if key in ("autoSearch", "showToolbar"):
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in ("true", "1", "yes", "on"):
            return True
        if text in ("false", "0", "no", "off"):
            return False
        raise ValueError(f"Invalid boolean for {key}: {value}")
    if key == "searchProvider":
        text = str(value).strip().lower()
        if text not in VALID_PROVIDERS:
            raise ValueError(f"Invalid searchProvider: {value}")
        return text
    if key == "textSearchEngine":
        text = str(value).strip().lower()
        if text not in VALID_ENGINES:
            raise ValueError(f"Invalid textSearchEngine: {value}")
        return text
    if key == "ocrLanguage":
        text = str(value).strip()
        if not re.fullmatch(r"[A-Za-z0-9_+]{2,32}", text):
            raise ValueError(f"Invalid OCR language code: {value}")
        return text
    if key == "translateLanguage":
        text = str(value).strip()
        if not re.fullmatch(r"[A-Za-z-]{2,16}", text):
            raise ValueError(f"Invalid translation language code: {value}")
        return text
    if key == "outlineColor":
        text = str(value).strip()
        if text.lower() == "wallust":
            return "wallust"
        if re.fullmatch(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})", text):
            return text.upper()
        raise ValueError(f"Invalid outlineColor: {value}")
    if key == "backgroundDim":
        dim = float(value)
        if not (0.0 <= dim <= 0.90):
            raise ValueError("backgroundDim must be between 0.0 and 0.90")
        return round(dim, 2)
    if key == "animationSpeed":
        text = str(value).strip().lower()
        if text not in VALID_SPEEDS:
            raise ValueError(f"Invalid animationSpeed: {value}")
        return text
    if key == "saveDirectory":
        text = str(value).strip()
        if not text:
            raise ValueError("saveDirectory cannot be empty")
        return text
    if key == "browserBehavior":
        text = str(value).strip().lower()
        if text not in VALID_BROWSERS:
            raise ValueError(f"Invalid browserBehavior: {value}")
        return text
    if key == "imageRetention":
        text = str(value).strip().lower()
        if text not in VALID_RETENTIONS:
            raise ValueError(f"Invalid imageRetention: {value}")
        return text
    return value


def load_settings(path: Path | None = None) -> dict[str, object]:
    target = path or settings_path()
    merged = dict(DEFAULT_SETTINGS)
    if target.is_file():
        try:
            raw = json.loads(target.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raw = {}
        if isinstance(raw, dict):
            for key, val in raw.items():
                if key in DEFAULT_SETTINGS:
                    try:
                        merged[key] = validate_setting(key, val)
                    except (TypeError, ValueError):
                        pass
    return merged


def save_settings(data: dict[str, object], path: Path | None = None) -> Path:
    target = path or settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    clean = {k: validate_setting(k, data.get(k, v)) for k, v in DEFAULT_SETTINGS.items()}
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".cts-settings-", dir=str(target.parent))
    try:
        os.fchmod(tmp_fd, 0o600)
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as handle:
            json.dump(clean, handle, indent=2)
            handle.write("\n")
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def private_runtime_root() -> Path:
    """Return a user-owned, mode-0700 runtime workspace root."""
    runtime = os.environ.get("XDG_RUNTIME_DIR", "").strip()
    if runtime:
        base = Path(runtime)
        if base.is_dir() and not base.is_symlink() and os.stat(base).st_uid == os.geteuid():
            root = base / APP_NAME
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
            if root.is_symlink() or os.stat(root).st_uid != os.geteuid():
                raise RuntimeError(f"Unsafe Circle to Search runtime directory: {root}")
            os.chmod(root, 0o700)
            return root
    fallback = Path(tempfile.gettempdir()) / f"{APP_NAME}-{os.geteuid()}"
    fallback.mkdir(mode=0o700, parents=True, exist_ok=True)
    if fallback.is_symlink() or os.stat(fallback).st_uid != os.geteuid():
        raise RuntimeError(f"Unsafe temporary directory: {fallback}")
    os.chmod(fallback, 0o700)
    return fallback


def create_session_dir(root: Path | None = None) -> Path:
    base = root or private_runtime_root()
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(base, 0o700)
    session = Path(tempfile.mkdtemp(prefix=f"session-{int(time.time())}-", dir=str(base)))
    os.chmod(session, 0o700)
    return session


def cleanup_path(target: Path, allowed_root: Path | None = None) -> bool:
    """Safely remove temporary capture artifacts without crossing symlinks or escaping root."""
    root = (allowed_root or private_runtime_root()).resolve()
    try:
        resolved = target.resolve()
    except OSError:
        return False
    if resolved == root or not resolved.is_relative_to(root):
        return False
    if target.is_symlink() or target.is_file():
        target.unlink(missing_ok=True)
        return True
    if target.is_dir():
        shutil.rmtree(target, ignore_errors=True)
        return True
    return False


def cleanup_stale_sessions(max_age_seconds: int = 3600, root: Path | None = None) -> int:
    base = root or private_runtime_root()
    if not base.is_dir():
        return 0
    now = time.time()
    removed = 0
    for child in base.glob("session-*"):
        if child.is_symlink() or not child.is_dir():
            continue
        try:
            age = now - child.stat().st_mtime
        except OSError:
            continue
        if age >= max_age_seconds and cleanup_path(child, base):
            removed += 1
    return removed


def acquire_single_instance(lock_path: Path | None = None):
    target = lock_path or (private_runtime_root() / "overlay.lock")
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(target, os.O_CREAT | os.O_RDWR, 0o600)
    handle = os.fdopen(fd, "r+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return None
    handle.seek(0)
    handle.truncate()
    handle.write(f"{os.getpid()}\n")
    handle.flush()
    return handle


def clamp_region(x: float, y: float, w: float, h: float, max_w: float, max_h: float) -> dict[str, int]:
    """Clamp rectangle to [0, max_w] x [0, max_h] preserving positive integer extents."""
    max_wi = max(0, int(round(max_w)))
    max_hi = max(0, int(round(max_h)))
    x1 = max(0, min(int(math.floor(x)), max_wi))
    y1 = max(0, min(int(math.floor(y)), max_hi))
    x2 = max(0, min(int(math.ceil(x + w)), max_wi))
    y2 = max(0, min(int(math.ceil(y + h)), max_hi))
    return {"x": x1, "y": y1, "width": max(0, x2 - x1), "height": max(0, y2 - y1)}


def circle_bounding_box(cx: float, cy: float, radius: float, max_w: float, max_h: float) -> dict[str, int]:
    r = max(0.0, float(radius))
    return clamp_region(cx - r, cy - r, r * 2.0, r * 2.0, max_w, max_h)


def freehand_bounding_box(
    points: Sequence[Sequence[float] | dict[str, float]],
    max_w: float,
    max_h: float,
    padding: float = 2.0,
) -> dict[str, int]:
    coords = _normalize_points(points)
    if not coords:
        return {"x": 0, "y": 0, "width": 0, "height": 0}
    xs = [p[0] for p in coords]
    ys = [p[1] for p in coords]
    min_x = min(xs) - padding
    min_y = min(ys) - padding
    width = (max(xs) - min(xs)) + padding * 2.0
    height = (max(ys) - min(ys)) + padding * 2.0
    return clamp_region(min_x, min_y, width, height, max_w, max_h)


def _normalize_points(points: Sequence[Sequence[float] | dict[str, float]] | None) -> list[tuple[float, float]]:
    if not points:
        return []
    out: list[tuple[float, float]] = []
    for item in points:
        if isinstance(item, dict) and "x" in item and "y" in item:
            out.append((float(item["x"]), float(item["y"])))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            out.append((float(item[0]), float(item[1])))
    return out


def logical_to_physical_crop(
    rx: float,
    ry: float,
    rw: float,
    rh: float,
    img_w: int,
    img_h: int,
    stage_w: float,
    stage_h: float,
    mask_mode: str = "rectangle",
    mask_points: Sequence[Sequence[float] | dict[str, float]] | None = None,
) -> dict[str, object]:
    """Map stage-space selection geometry into clamped physical pixel crop & local mask coordinates."""
    if img_w <= 0 or img_h <= 0 or stage_w <= 0 or stage_h <= 0:
        raise ValueError("Screen and image dimensions must be positive")
    sx = img_w / float(stage_w)
    sy = img_h / float(stage_h)
    box = clamp_region(rx * sx, ry * sy, rw * sx, rh * sy, img_w, img_h)
    if box["width"] < 4 or box["height"] < 4:
        raise ValueError("Selection is too small")

    local_polygon: list[tuple[int, int]] = []
    if mask_mode == "freehand" and mask_points:
        for px, py in _normalize_points(mask_points):
            lx = max(0, min(box["width"] - 1, int(round(px * sx - box["x"]))))
            ly = max(0, min(box["height"] - 1, int(round(py * sy - box["y"]))))
            local_polygon.append((lx, ly))
    return {
        "x": box["x"],
        "y": box["y"],
        "width": box["width"],
        "height": box["height"],
        "shape": mask_mode if mask_mode in VALID_MODES else "rectangle",
        "polygon": local_polygon,
    }


def build_magick_crop_command(
    src: str | Path,
    dst: str | Path,
    crop: dict[str, object],
    *,
    mask_shape: bool = True,
    flatten_white: bool = False,
) -> list[str]:
    w = int(crop["width"])
    h = int(crop["height"])
    x = int(crop["x"])
    y = int(crop["y"])
    shape = str(crop.get("shape", "rectangle"))
    polygon = crop.get("polygon") or []

    cmd = ["magick", str(src), "-crop", f"{w}x{h}+{x}+{y}", "+repage"]
    if mask_shape and shape == "circle":
        cx = w / 2.0
        cy = h / 2.0
        rx = max(1.0, cx - 1.0)
        ry = max(1.0, cy - 1.0)
        cmd.extend([
            "(", "-size", f"{w}x{h}", "xc:black", "-fill", "white",
            "-draw", f"ellipse {cx:.1f},{cy:.1f} {rx:.1f},{ry:.1f} 0,360", ")",
            "-alpha", "off", "-compose", "CopyOpacity", "-composite",
        ])
    elif mask_shape and shape == "freehand" and len(polygon) >= 3:
        pts = " ".join(f"{int(px)},{int(py)}" for px, py in polygon)
        cmd.extend([
            "(", "-size", f"{w}x{h}", "xc:black", "-fill", "white",
            "-draw", f"polygon {pts}", ")",
            "-alpha", "off", "-compose", "CopyOpacity", "-composite",
        ])
    if flatten_white:
        cmd.extend(["-background", "white", "-alpha", "remove", "-alpha", "off"])
    cmd.append(str(dst))
    return cmd


def crop_image(
    src: Path,
    dst: Path,
    crop: dict[str, object],
    *,
    mask_shape: bool = True,
    flatten_white: bool = False,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> Path:
    if not src.is_file():
        raise FileNotFoundError(f"Captured frame missing: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = build_magick_crop_command(src, dst, crop, mask_shape=mask_shape, flatten_white=flatten_white)
    res = runner(cmd, check=False, capture_output=True, text=True, timeout=12)
    if res.returncode != 0 or not dst.is_file() or dst.stat().st_size == 0:
        raise RuntimeError(res.stderr.strip() or "Image crop failed")
    os.chmod(dst, 0o600)
    return dst


def build_text_search_url(text: str, engine: str = "google") -> str:
    clean = normalize_ocr_text(text)
    if not clean:
        raise ValueError("Cannot build search URL from empty text")
    template = TEXT_SEARCH_TEMPLATES.get(engine.strip().lower(), TEXT_SEARCH_TEMPLATES["google"])
    return template.format(q=urllib.parse.quote_plus(clean))


def build_translate_url(text: str, target_lang: str = "en") -> str:
    clean = normalize_ocr_text(text)
    if not clean:
        raise ValueError("Cannot build translation URL from empty text")
    lang = target_lang.strip() or "en"
    return (
        "https://translate.google.com/?sl=auto"
        f"&tl={urllib.parse.quote(lang)}"
        f"&text={urllib.parse.quote(clean)}&op=translate"
    )


def normalize_ocr_text(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    collapsed = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", collapsed).strip()


def tessdata_flags(lang: str) -> list[str]:
    bundled = Path(__file__).parent / "tessdata"
    if all((bundled / f"{part}.traineddata").is_file() for part in lang.split("+")):
        return ["--tessdata-dir", str(bundled)]
    return []


def detect_dependencies() -> dict[str, object]:
    binaries = {
        name: shutil.which(name)
        for name in ("quickshell", "qs", "grim", "slurp", "magick", "wl-copy", "curl", "xdg-open", "notify-send", "tesseract")
    }
    langs: list[str] = []
    if binaries["tesseract"]:
        res = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True)
        if res.returncode == 0:
            langs = [line.strip() for line in res.stdout.splitlines()[1:] if line.strip()]
    langs = sorted(set(langs) | {p.stem for p in (Path(__file__).parent / "tessdata").glob("*.traineddata")})
    return {
        "binaries": binaries,
        "tesseractLanguages": langs,
        "hasEnglishOcr": "eng" in langs,
    }


def run_ocr(
    image_path: Path,
    lang: str = "eng",
    *,
    copy_to_clipboard: bool = True,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> dict[str, object]:
    """Run local Tesseract OCR on cropped selection without logging recognized text."""
    if not image_path.is_file():
        return {"ok": False, "text": "", "error": "Cropped image does not exist"}
    if not shutil.which("tesseract"):
        return {"ok": False, "text": "", "error": "tesseract is not installed"}

    td = tessdata_flags(lang)
    langs_proc = runner(["tesseract", *td, "--list-langs"], capture_output=True, text=True, timeout=5)
    if langs_proc.returncode == 0:
        available = {ln.strip() for ln in langs_proc.stdout.splitlines()[1:] if ln.strip()}
        for part in lang.split("+"):
            if available and part not in available:
                return {"ok": False, "text": "", "error": f"Missing OCR traineddata for '{part}' (install tesseract-data-{part})"}

    prep_path = image_path.with_suffix(".ocr.png")
    prep = runner(
        ["magick", str(image_path), "-background", "white", "-alpha", "remove", "-alpha", "off",
         "-colorspace", "Gray", "-filter", "Lanczos", "-resize", "200%", str(prep_path)],
        capture_output=True,
        text=True, timeout=12,
    )
    ocr_input = prep_path if prep.returncode == 0 and prep_path.is_file() else image_path
    try:
        res = runner(
            ["tesseract", str(ocr_input), "stdout", *td, "-l", lang, "--psm", "6", "--oem", "1"],
            capture_output=True,
            text=True, timeout=20,
        )
        if res.returncode != 0:
            return {"ok": False, "text": "", "error": res.stderr.strip() or "Tesseract OCR failed"}
        extracted = normalize_ocr_text(res.stdout)
        if copy_to_clipboard and extracted:
            if not shutil.which("wl-copy") or runner(
                ["wl-copy"], input=extracted, text=True, capture_output=True, timeout=5
            ).returncode:
                return {"ok": False, "text": "", "error": "Could not copy text to the clipboard"}
        return {"ok": True, "text": extracted, "error": ""}
    finally:
        prep_path.unlink(missing_ok=True)


def lens_upload_page(image: Path) -> Path:
    """Hand the crop to the browser for a same-session Lens form submission."""
    payload = base64.b64encode(image.read_bytes()).decode("ascii")
    nonce = secrets.token_urlsafe(18)
    fd, filename = tempfile.mkstemp(prefix="lens-upload-", suffix=".html", dir=image.parent)
    page = Path(filename)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(f'''<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="color-scheme" content="light dark">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; script-src 'nonce-{nonce}';
               form-action https://lens.google.com https://www.google.com https://consent.google.com; base-uri 'none'">
<title>Google Lens</title>
<form id="upload" method="post" enctype="multipart/form-data" hidden>
    <input type="file" id="crop" name="encoded_image">
</form>
<script nonce="{nonce}">
    if (!history.state?.submitted) {{
        const image = atob("{payload}");
        const bytes = new Uint8Array(image.length);
        for (let i = 0; i < bytes.length; i++) bytes[i] = image.charCodeAt(i);
        const files = new DataTransfer();
        files.items.add(new File([bytes], "selection.png", {{type: "image/png"}}));
        document.getElementById("crop").files = files.files;
        const form = document.getElementById("upload");
        form.action = "{DEFAULT_LENS_UPLOAD_URL}?ep=ccm&s=&st=" + Date.now();
        history.replaceState({{submitted: true}}, "");
        form.submit();
    }}
</script>
</html>
''')
    except BaseException:
        page.unlink(missing_ok=True)
        raise
    return page


def open_in_default_browser(target: str) -> bool:
    if not shutil.which("xdg-open"):
        return False
    try:
        browser = subprocess.Popen(["xdg-open", target], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        return browser.wait(timeout=0.5) == 0
    except subprocess.TimeoutExpired:
        return True
    except OSError:
        return False


def copy_image_to_clipboard(image_path: Path, runner=subprocess.run) -> bool:
    if not image_path.is_file() or not shutil.which("wl-copy"):
        return False
    with image_path.open("rb") as image:
        return runner(["wl-copy", "--type", "image/png"], stdin=image, stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL, timeout=5).returncode == 0


def notify(title: str, body: str, runner=subprocess.run) -> None:
    if shutil.which("notify-send"):
        try:
            runner(["notify-send", "-a", "Visual Search", title, body], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass


def run_visual_search(
    cropped_png: Path, *, settings=None, session_dir=None,
    open_fn=None, copy_fn=None, notify_fn=None, runner=subprocess.run,
) -> dict[str, object]:
    cfg = settings or load_settings()
    if not cropped_png.is_file():
        return {"ok": False, "mode": "error", "error": "Selected image file missing"}
    do_copy = copy_fn or (lambda path: copy_image_to_clipboard(path, runner))
    do_open = open_fn or open_in_default_browser
    do_notify = notify_fn or (lambda title, body: notify(title, body, runner))
    if cfg["browserBehavior"] == "clipboard_only":
        copied = do_copy(cropped_png)
        do_notify("Visual Search", "Selection copied." if copied else "Could not copy the selection.")
        return {"ok": copied, "mode": "clipboard_only",
                "error": "" if copied else "Could not copy the selection"}

    provider = str(cfg["searchProvider"])
    delay = {"ephemeral": 60, "retain_120s": 120, "manual": 300}[cfg["imageRetention"]]
    retained = session_dir is not None and cropped_png.parent == session_dir
    if retained:
        (session_dir / ".keep-delay").write_text(str(delay), encoding="utf-8")

    if provider == "google_lens" and retained:
        page = None
        try:
            page = lens_upload_page(cropped_png)
            if do_open(page.resolve().as_uri()):
                return {"ok": True, "mode": "browser_lens"}
        except (OSError, ValueError):
            pass
        if page is not None:
            page.unlink(missing_ok=True)

    try:
        copied = do_copy(cropped_png)
    except (OSError, subprocess.TimeoutExpired):
        copied = False
    fallback = IMAGE_PROVIDER_FALLBACK_URLS[provider]
    opened = do_open(fallback)
    guide = f"Upload {cropped_png} within {delay} seconds." if retained else f"Upload {cropped_png} manually."
    if provider == "google_lens":
        guide = "Choose Search by image, then Upload a file. " + guide
    if copied:
        guide = "Selection copied. Paste it in the browser if supported. " + guide
    if not opened:
        guide = f"Open {fallback} when available. " + guide
    do_notify("Manual visual search", guide)
    return {"ok": opened or copied, "mode": "manual_fallback"}


def ocr_action(image: Path, action: str) -> bool:
    cfg = load_settings()
    copy = action == "copy" or cfg["browserBehavior"] == "clipboard_only"
    result = run_ocr(image, str(cfg["ocrLanguage"]), copy_to_clipboard=copy)
    text = result["text"]
    if not result["ok"] or not text:
        print(str(result.get("error") or "No text detected in this selection."), file=sys.stderr)
        return False
    if copy:
        notify("Visual Search", "Text copied to the clipboard.")
        return True
    target = (build_translate_url(text, str(cfg["translateLanguage"])) if action == "translate"
              else build_text_search_url(text, str(cfg["textSearchEngine"])))
    if not open_in_default_browser(target):
        print("Could not open the default browser.", file=sys.stderr)
        return False
    return True


def save_image(image: Path) -> Path:
    folder = Path(str(load_settings()["saveDirectory"])).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=time.strftime("CTS_%Y-%m-%d_%H-%M-%S_"), suffix=".png", dir=folder)
    with os.fdopen(fd, "wb") as dest, image.open("rb") as source:
        shutil.copyfileobj(source, dest)
    return Path(name)


def cli(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cerelac Circle to Search helper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("deps")
    sub.add_parser("config-get")
    sub.add_parser("cleanup-stale")

    cfg_set = sub.add_parser("config-set")
    cfg_set.add_argument("key")
    cfg_set.add_argument("value")

    crop_p = sub.add_parser("crop")
    crop_p.add_argument("--src", required=True, type=Path)
    crop_p.add_argument("--dst", required=True, type=Path)
    crop_p.add_argument("--rx", required=True, type=float)
    crop_p.add_argument("--ry", required=True, type=float)
    crop_p.add_argument("--rw", required=True, type=float)
    crop_p.add_argument("--rh", required=True, type=float)
    crop_p.add_argument("--img-w", required=True, type=int)
    crop_p.add_argument("--img-h", required=True, type=int)
    crop_p.add_argument("--stage-w", required=True, type=float)
    crop_p.add_argument("--stage-h", required=True, type=float)
    crop_p.add_argument("--mode", default="rectangle")
    crop_p.add_argument("--points", default="[]")
    crop_p.add_argument("--flatten-white", action="store_true")

    ocr_p = sub.add_parser("ocr")
    ocr_p.add_argument("--image", required=True, type=Path)
    ocr_p.add_argument("--lang", default=None)
    ocr_p.add_argument("--no-copy", action="store_true")

    action_p = sub.add_parser("ocr-action")
    action_p.add_argument("--image", required=True, type=Path)
    action_p.add_argument("--action", choices=("copy", "search", "translate"), required=True)
    save_p = sub.add_parser("save")
    save_p.add_argument("image", type=Path)
    sub.add_parser("runtime-root")
    lens_p = sub.add_parser("visual-search")
    lens_p.add_argument("--image", required=True, type=Path)
    lens_p.add_argument("--session-dir", type=Path, default=None)

    url_p = sub.add_parser("text-url")
    url_p.add_argument("--kind", choices=("search", "translate"), required=True)
    url_p.add_argument("--text", required=True)
    url_p.add_argument("--engine", default=None)
    url_p.add_argument("--lang", default=None)

    cln_p = sub.add_parser("cleanup")
    cln_p.add_argument("path", type=Path)

    args = parser.parse_args(argv)
    if args.cmd == "deps":
        print(json.dumps(detect_dependencies()))
        return 0
    if args.cmd == "config-get":
        print(json.dumps(load_settings()))
        return 0
    if args.cmd == "config-set":
        cfg = load_settings()
        cfg[args.key] = validate_setting(args.key, args.value)
        save_settings(cfg)
        print(json.dumps(cfg))
        return 0
    if args.cmd == "crop":
        points = json.loads(args.points) if args.points else []
        geom = logical_to_physical_crop(
            args.rx, args.ry, args.rw, args.rh,
            args.img_w, args.img_h, args.stage_w, args.stage_h,
            mask_mode=args.mode, mask_points=points,
        )
        out = crop_image(args.src, args.dst, geom, flatten_white=args.flatten_white)
        print(json.dumps({"path": str(out), "crop": geom}))
        return 0
    if args.cmd == "ocr":
        cfg = load_settings()
        lang = args.lang or str(cfg.get("ocrLanguage", "eng"))
        result = run_ocr(args.image, lang=lang, copy_to_clipboard=not args.no_copy)
        print(json.dumps(result))
        return 0 if result["ok"] else 1
    if args.cmd == "runtime-root":
        print(private_runtime_root())
        return 0
    if args.cmd == "ocr-action":
        return 0 if ocr_action(args.image, args.action) else 1
    if args.cmd == "save":
        name = save_image(args.image)
        notify("Visual Search", f"Saved {name}")
        return 0
    if args.cmd == "visual-search":
        result = run_visual_search(args.image, session_dir=args.session_dir)
        print(json.dumps(result))
        return 0 if result["ok"] else 1
    if args.cmd == "cleanup-stale":
        print(json.dumps({"removed": cleanup_stale_sessions()}))
        return 0
    if args.cmd == "text-url":
        cfg = load_settings()
        if args.kind == "search":
            print(build_text_search_url(args.text, args.engine or str(cfg.get("textSearchEngine", "google"))))
        else:
            print(build_translate_url(args.text, args.lang or str(cfg.get("translateLanguage", "en"))))
        return 0
    if args.cmd == "cleanup":
        ok = cleanup_path(args.path)
        return 0 if ok else 1
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(cli())
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        reason = "The operation timed out." if isinstance(error, subprocess.TimeoutExpired) else str(error)
        print(reason, file=sys.stderr)
        raise SystemExit(1)
