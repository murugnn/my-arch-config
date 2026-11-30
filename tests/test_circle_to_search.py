import contextlib
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.common import read_json, state_home
from installer import main, payload

REPO_ROOT = Path(__file__).resolve().parent.parent
CTS_PY = REPO_ROOT / "scripts/circle-to-search/cts.py"


def load_cts():
    spec = importlib.util.spec_from_file_location("cerelac_cts", CTS_PY)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cts = load_cts()


class GeometryTests(unittest.TestCase):
    def test_clamp_region_respects_bounds(self):
        box = cts.clamp_region(-10.4, -5.2, 120.7, 80.6, 100, 70)
        self.assertEqual(box, {"x": 0, "y": 0, "width": 100, "height": 70})

    def test_circle_bounding_box(self):
        box = cts.circle_bounding_box(100, 100, 40, 1920, 1080)
        self.assertEqual(box, {"x": 60, "y": 60, "width": 80, "height": 80})

    def test_freehand_bounding_box_handles_points(self):
        pts = [{"x": 50, "y": 60}, {"x": 150, "y": 60}, {"x": 110, "y": 140}]
        box = cts.freehand_bounding_box(pts, 1920, 1080, padding=2.0)
        self.assertEqual(box, {"x": 48, "y": 58, "width": 104, "height": 84})

    def test_logical_to_physical_scales(self):
        for scale in (1.0, 1.25, 1.5, 2.0):
            stage_w = 1920 / scale
            stage_h = 1080 / scale
            geom = cts.logical_to_physical_crop(
                100 / scale, 200 / scale, 300 / scale, 400 / scale,
                1920, 1080, stage_w, stage_h,
                mask_mode="freehand",
                mask_points=[[100 / scale, 200 / scale], [400 / scale, 200 / scale], [400 / scale, 600 / scale]],
            )
            self.assertEqual(geom["x"], 100)
            self.assertEqual(geom["y"], 200)
            self.assertEqual(geom["width"], 300)
            self.assertEqual(geom["height"], 400)
            self.assertEqual(geom["shape"], "freehand")
            self.assertEqual(len(geom["polygon"]), 3)


@unittest.skipUnless(shutil.which("magick"), "ImageMagick (magick) is required")
class SyntheticImageCropTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.src = self.root / "synthetic.png"
        res = subprocess.run(
            ["magick", "-size", "240x180", "xc:#336699", "-fill", "#ffcc00", "-draw", "rectangle 60,40 180,140", str(self.src)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_rectangle_circle_and_freehand_crops(self):
        rect_dst = self.root / "rect.png"
        geom_rect = cts.logical_to_physical_crop(60, 40, 120, 100, 240, 180, 240, 180, mask_mode="rectangle")
        cts.crop_image(self.src, rect_dst, geom_rect)
        self.assertEqual(stat.S_IMODE(rect_dst.stat().st_mode), 0o600)
        ident = subprocess.check_output(["magick", "identify", "-format", "%w %h", str(rect_dst)], text=True).strip()
        self.assertEqual(ident, "120 100")

        circle_dst = self.root / "circle.png"
        geom_circle = cts.logical_to_physical_crop(60, 40, 100, 100, 240, 180, 240, 180, mask_mode="circle")
        cts.crop_image(self.src, circle_dst, geom_circle)
        channels = subprocess.check_output(["magick", "identify", "-format", "%[channels]", str(circle_dst)], text=True).strip()
        self.assertIn("a", channels)

        poly_dst = self.root / "poly.png"
        pts = [[60, 40], [180, 40], [150, 140], [80, 120]]
        geom_poly = cts.logical_to_physical_crop(60, 40, 120, 100, 240, 180, 240, 180, mask_mode="freehand", mask_points=pts)
        cts.crop_image(self.src, poly_dst, geom_poly, flatten_white=True)
        ident_poly = subprocess.check_output(["magick", "identify", "-format", "%w %h", str(poly_dst)], text=True).strip()
        self.assertEqual(ident_poly, "120 100")


class SettingsAndUrlTests(unittest.TestCase):
    def test_settings_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
            cfg = cts.load_settings()
            self.assertEqual(cfg["selectionMode"], "circle")
            self.assertTrue(cfg["autoSearch"])
            cfg["selectionMode"] = "freehand"
            cfg["outlineColor"] = "#7aa2f7"
            cfg["backgroundDim"] = 0.6
            saved = cts.save_settings(cfg)
            self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
            loaded = cts.load_settings()
            self.assertEqual(loaded["selectionMode"], "freehand")
            self.assertEqual(loaded["outlineColor"], "#7AA2F7")
            self.assertEqual(loaded["backgroundDim"], 0.6)

            with self.assertRaises(ValueError):
                cts.validate_setting("backgroundDim", 0.99)
            with self.assertRaises(ValueError):
                cts.validate_setting("outlineColor", "not-a-color")

    def test_corrupt_settings_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
            path = cts.settings_path()
            path.parent.mkdir(parents=True)
            path.write_text("{broken json", encoding="utf-8")
            cfg = cts.load_settings()
            self.assertEqual(cfg, cts.DEFAULT_SETTINGS)

    def test_text_urls_and_normalization(self):
        raw = "  Hello   world  \n\n\n  café & 100%  "
        self.assertEqual(cts.normalize_ocr_text(raw), "Hello world\n\ncafé & 100%")
        search_url = cts.build_text_search_url(raw, "duckduckgo")
        self.assertTrue(search_url.startswith("https://duckduckgo.com/?q="))
        self.assertIn("caf%C3%A9", search_url)
        tr_url = cts.build_translate_url("Bonjour", "en")
        self.assertEqual(tr_url, "https://translate.google.com/?sl=auto&tl=en&text=Bonjour&op=translate")


class SearchOcrAndPrivacyTests(unittest.TestCase):
    def test_build_lens_html_uses_direct_endpoint_and_escapes(self):
        doc = cts.build_lens_html("QUJDRA==", 120, 80, endpoint='https://lens.google.com/v3/upload?x="1"')
        self.assertIn("https://lens.google.com/v3/upload", doc)
        self.assertIn("&quot;1&quot;", doc)
        self.assertIn('atob("QUJDRA==")', doc)
        self.assertNotIn("imgur", doc.lower())
        self.assertNotIn("0x0.st", doc.lower())

    def test_visual_search_direct_and_offline_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp)
            os.chmod(sdir, 0o700)
            png = sdir / "crop.png"
            png.write_bytes(b"fake-png-bytes")

            def fake_runner(cmd, **kwargs):
                if cmd[0] == "magick" and cmd[1] == "identify":
                    return subprocess.CompletedProcess(cmd, 0, stdout="100 80\n", stderr="")
                if cmd[0] == "magick":
                    Path(cmd[-1]).write_bytes(b"fake-jpeg-bytes")
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            opened = []
            direct = cts.run_visual_search(
                png,
                settings=dict(cts.DEFAULT_SETTINGS),
                session_dir=sdir,
                probe_fn=lambda _: True,
                open_fn=lambda target: opened.append(target) or True,
                copy_fn=lambda _: True,
                notify_fn=lambda *_: None,
                runner=fake_runner,
            )
            self.assertTrue(direct["ok"])
            self.assertEqual(direct["mode"], "direct_lens")
            html_file = sdir / "lens-submit.html"
            self.assertTrue(html_file.is_file())
            self.assertEqual(stat.S_IMODE(html_file.stat().st_mode), 0o600)
            self.assertEqual(opened[0], str(html_file))

            opened.clear()
            offline = cts.run_visual_search(
                png,
                settings=dict(cts.DEFAULT_SETTINGS),
                session_dir=sdir,
                probe_fn=lambda _: False,
                open_fn=lambda target: opened.append(target) or True,
                copy_fn=lambda _: True,
                notify_fn=lambda *_: None,
                runner=fake_runner,
            )
            self.assertFalse(offline["ok"])
            self.assertEqual(offline["mode"], "network_fallback")
            self.assertTrue(offline["clipboard"])
            self.assertEqual(opened[0], "https://lens.google.com/")

    def test_ocr_missing_traineddata_and_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "ocr.png"
            img.write_bytes(b"png")

            def missing_lang_runner(cmd, **kwargs):
                if "--list-langs" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout="List of available languages:\nosd\n", stderr="")
                raise AssertionError("tesseract OCR should not run when language is missing")

            with patch("shutil.which", return_value="/usr/bin/mock"):
                res = cts.run_ocr(img, lang="eng", runner=missing_lang_runner)
            self.assertFalse(res["ok"])
            self.assertIn("tesseract-data-eng", res["error"])

            def ok_runner(cmd, **kwargs):
                if "--list-langs" in cmd:
                    return subprocess.CompletedProcess(cmd, 0, stdout="List of available languages:\neng\n", stderr="")
                if cmd[0] == "magick":
                    Path(cmd[-1]).write_bytes(b"prep")
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
                if cmd[0] == "tesseract":
                    return subprocess.CompletedProcess(cmd, 0, stdout="Line 1   text\n\nLine 2\n", stderr="")
                if cmd[0] == "wl-copy":
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
                raise AssertionError(cmd)

            with patch("shutil.which", return_value="/usr/bin/mock"):
                res_ok = cts.run_ocr(img, lang="eng", runner=ok_runner)
            self.assertTrue(res_ok["ok"])
            self.assertEqual(res_ok["text"], "Line 1 text\n\nLine 2")
            self.assertFalse(img.with_suffix(".ocr.png").exists())

    def test_privacy_cleanup_and_single_instance_lock(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"XDG_RUNTIME_DIR": tmp}):
            root = cts.private_runtime_root()
            self.assertEqual(stat.S_IMODE(root.stat().st_mode), 0o700)
            s1 = cts.create_session_dir(root)
            s2 = cts.create_session_dir(root)
            self.assertEqual(stat.S_IMODE(s1.stat().st_mode), 0o700)

            outside = Path(tmp) / "outside.txt"
            outside.write_text("keep")
            escape_link = root / "escape"
            escape_link.symlink_to(outside)
            self.assertFalse(cts.cleanup_path(escape_link, root))
            self.assertTrue(outside.exists())

            old_mtime = os.path.getmtime(s1) - 7200
            os.utime(s1, (old_mtime, old_mtime))
            removed = cts.cleanup_stale_sessions(max_age_seconds=3600, root=root)
            self.assertGreaterEqual(removed, 1)
            self.assertFalse(s1.exists())
            self.assertTrue(s2.exists())
            self.assertTrue(cts.cleanup_path(s2, root))
            self.assertFalse(s2.exists())

            lock1 = cts.acquire_single_instance(root / "overlay.lock")
            self.assertIsNotNone(lock1)
            lock2 = cts.acquire_single_instance(root / "overlay.lock")
            self.assertIsNone(lock2)
            lock1.close()


class RepoAndInstallerIntegrationTests(unittest.TestCase):
    def test_repo_wiring_and_no_keybind_conflicts(self):
        user_binds = (REPO_ROOT / "config/classic/hypr/UserConfigs/user_keybinds.lua").read_text(encoding="utf-8")
        sys_binds = (REPO_ROOT / "config/classic/hypr/configs/system_keybinds.lua").read_text(encoding="utf-8")
        layer_rules = (REPO_ROOT / "config/classic/hypr/UserConfigs/user_layer_rules.lua").read_text(encoding="utf-8")
        quick_settings = (REPO_ROOT / "config/classic/hypr/scripts/Kool_Quick_Settings.sh").read_text(encoding="utf-8")
        packages = (REPO_ROOT / "packages/desktop.txt").read_text(encoding="utf-8").splitlines()

        self.assertIn('bind(\n  "SUPER SHIFT",\n  "X",\n  exec_cmd("$HOME/.config/hypr/scripts/CircleToSearch.sh"),\n  { description = "Circle to Search" }\n)', user_binds)
        self.assertIn('"G"', sys_binds)
        self.assertIn("GameMode.sh", sys_binds)
        self.assertIn('namespace = "^circle-to-search$"', layer_rules)
        self.assertIn("Circle to Search Settings", quick_settings)
        self.assertIn("tesseract", packages)
        self.assertIn("tesseract-data-eng", packages)

        for rel in (
            "scripts/circle-to-search/launch",
            "scripts/circle-to-search/capture",
            "scripts/circle-to-search/crop",
            "scripts/circle-to-search/visual-search",
            "scripts/circle-to-search/ocr",
            "scripts/circle-to-search/cleanup",
            "scripts/circle-to-search/cts.py",
            "config/classic/hypr/scripts/CircleToSearch.sh",
            "config/classic/hypr/scripts/CircleToSearchSettings.sh",
        ):
            self.assertTrue(os.access(REPO_ROOT / rel, os.X_OK), f"Expected executable bit on {rel}")

    def test_installer_deploys_and_uninstalls_circle_to_search(self):
        with contextlib.ExitStack() as stack:
            home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            stack.enter_context(patch.dict(os.environ, {
                "HOME": str(home), "XDG_CONFIG_HOME": "", "XDG_DATA_HOME": "", "XDG_STATE_HOME": "",
                "DISPLAY": "", "WAYLAND_DISPLAY": "",
            }))
            entry = home / ".config/hypr/hyprland.lua"
            manifest = state_home() / "installation.json"
            journal = state_home() / "install-journal.json"
            env = {
                "config": entry, "existing": False, "detectedRice": "none", "drmOutputs": ["eDP-1"],
                "packageLock": False, "programs": {"sudo": "sudo", "yay": None, "paru": None},
            }
            stack.enter_context(patch("installer.main.package_inventory", return_value=["installed 1"]))
            stack.enter_context(patch("installer.main.package_manager.apply"))
            stack.enter_context(patch("installer.main.payload.verify_config"))
            stack.enter_context(patch("installer.main.os.geteuid", return_value=os.getuid() or 1000))

            args = main.parser().parse_args(["--fresh", "--yes", "--tui"])
            plan = main.make_plan(args, env, read_json(manifest), manifest, journal)
            main.execute(args, env, manifest, journal, reviewed=main.fingerprint(plan), log=lambda _: None)

            cts_bin = home / ".local/bin/cerelac-circle-to-search"
            cts_launch = home / ".local/share/cerelac-rice/scripts/circle-to-search/launch"
            qs_shell = home / ".config/quickshell/circle-to-search/shell.qml"
            self.assertTrue(cts_launch.is_file())
            self.assertEqual(cts_bin.resolve(), cts_launch.resolve())
            self.assertTrue(os.access(cts_launch, os.X_OK))
            self.assertTrue(qs_shell.is_file())
            self.assertTrue((home / ".config/hypr/scripts/CircleToSearch.sh").is_file())
            self.assertTrue((home / ".config/hypr/scripts/CircleToSearchSettings.sh").is_file())

            uargs = main.parser().parse_args(["--uninstall", "--yes", "--tui"])
            uplan = main.make_plan(uargs, {**env, "existing": True}, read_json(manifest), manifest, journal)
            main.execute(uargs, {**env, "existing": True}, manifest, journal, reviewed=main.fingerprint(uplan), log=lambda _: None)
            self.assertFalse(cts_bin.exists() or cts_bin.is_symlink())
            self.assertFalse(cts_launch.exists())
            self.assertFalse(qs_shell.exists())
