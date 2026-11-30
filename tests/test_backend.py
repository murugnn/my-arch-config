import json
import os
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from backend import audit, bindings, hypr, preferences, rofi, styles, wallpaper
from backend.common import project_config, read_json, state_home
from backend.transaction import entries, image, rollback, snapshot, transact
from installer import main as installer


class Paths(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        overrides = {f"XDG_{kind.upper()}_HOME": str(self.root / kind) for kind in ("config", "data", "state")}
        patcher = patch.dict(os.environ, overrides)
        patcher.start()
        self.addCleanup(patcher.stop)

    def path(self, name, text=None):
        path = self.root / name
        if text is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return path


class TransactionTests(Paths):
    def test_failed_health_restores_bytes_mode_and_symlink(self):
        one = self.path("config/file", "original")
        one.chmod(0o640)
        two = self.path("config/link")
        two.symlink_to("file")
        journal = self.path("state/journal.json")
        original = snapshot(one), snapshot(two)
        with self.assertRaisesRegex(RuntimeError, "health failure"):
            transact(journal, {one: image(b"changed"), two: image(b"changed")}, lambda: self.fail_health())
        self.assertEqual((snapshot(one), snapshot(two)), original)
        self.assertFalse(journal.exists())

    @staticmethod
    def fail_health():
        raise RuntimeError("health failure")

    def test_staged_concurrent_edit_is_preserved(self):
        one = self.path("config/one", "one")
        two = self.path("config/two", "two")
        journal = self.path("state/journal.json")
        changes = {one: image(b"next"), two: image(b"next")}
        records = entries(changes)
        two.write_text("outside edit")
        with self.assertRaisesRegex(RuntimeError, "changed"):
            transact(journal, changes, records=records)
        self.assertEqual(two.read_text(), "outside edit")
        self.assertTrue(journal.exists())
        two.write_text("two")
        self.assertTrue(rollback(journal))
        self.assertEqual(one.read_text(), "one")

    def test_prepare_failure_never_deploys(self):
        path = self.path("config/new")
        journal = self.path("state/journal.json")
        with self.assertRaisesRegex(RuntimeError, "health failure"):
            transact(journal, {path: image(b"changed")}, prepare=self.fail_health)
        self.assertFalse(path.exists())
        self.assertFalse(journal.exists())

    def test_interrupt_rolls_back_already_written_file(self):
        path = self.path("config/file", "old")
        journal = self.path("state/journal.json")

        def interrupt():
            raise KeyboardInterrupt("test interrupt")

        with self.assertRaises(KeyboardInterrupt):
            transact(journal, {path: image(b"new")}, interrupt)
        self.assertEqual(path.read_text(), "old")

    def test_symlink_restore_creates_missing_parent_dir(self):
        target = self.path("config/nested/dir/link")
        journal = self.path("state/journal.json")
        transact(journal, {target: {"link": "sibling", "owner": [os.geteuid(), os.getegid()]}})
        self.assertTrue(target.is_symlink())
        self.assertEqual(os.readlink(target), "sibling")


class BindingTests(unittest.TestCase):
    def custom(self, chord, duplicate=False, **extra):
        return {"id": "custom", "chord": chord, "description": "Action",
                "command": "printf %s ok", "enabled": True, "duplicate": duplicate, **extra}

    def test_normalization_preserves_mouse_and_submap(self):
        row = bindings.normalize_live({
            "key": "mouse:272", "modmask": 64, "mouse": True, "release": True, "submap": "resize",
            "arg": "12", "dispatcher": "HL.Dispatcher(move)",
        })
        self.assertEqual(row["chord"], "SUPER + mouse:272")
        self.assertEqual(row["flags"], ["mouse", "release"])
        self.assertTrue(row["opaque"])
        self.assertEqual(row["submap"], "resize")

    def test_lua_function_addresses_are_normalized_across_reloads(self):
        original = {"key": "Q", "modmask": 64, "description": "Close window"}
        first = {**original, "dispatcher": "function: 0x555aaaa"}
        second = {**original, "dispatcher": "function: 0x566bbbc"}
        self.assertEqual(bindings.normalized_baseline([first]), bindings.normalized_baseline([second]))
        self.assertEqual(bindings.normalize_live(first)["dispatcher"], "Lua callback")

    def test_protected_recovery_keys(self):
        for chord in ("control + win + Return", "SHIFT + MOD4 + e", "WIN + Return"):
            if chord.startswith("control"):
                self.assertEqual(bindings.parse(chord)[0], 68)
            else:
                with self.assertRaisesRegex(ValueError, "reserved"):
                    bindings.validate(self.custom(chord))

    def test_conflict_with_universal_submap_and_intentional_duplicate(self):
        runtime = [bindings.normalize_live({
            "key": "F2", "modmask": 64, "submap": "resize", "submap_universal": "true",
            "description": "Resize",
        })]
        with self.assertRaisesRegex(ValueError, "Resize"):
            bindings.conflicts([self.custom("SUPER + f2")], runtime)
        bindings.conflicts([self.custom("SUPER + f2", True)], runtime)
        # Unbinding the conflicting chord resolves the conflict cleanly.
        bindings.conflicts([self.custom("SUPER + f2")], runtime, unbinds=["SUPER + F2"])

    def test_release_submaps_and_flags_render_in_both_formats(self):
        runtime = [bindings.normalize_live(row) for row in [
            {"key": "F2", "modmask": 64, "release": True},
            {"key": "F2", "modmask": 64, "submap": "resize"},
        ]]
        bindings.conflicts([self.custom("SUPER + F2")], runtime)
        prefs = deepcopy(preferences.DEFAULT)
        prefs["unbinds"] = ["SUPER + K"]
        prefs["bindings"] = [self.custom("SUPER + F2", flags=["locked", "repeat"], submap="resize")]
        lua_out = preferences.render(preferences.validate(prefs), "lua").decode()
        conf_out = preferences.render(preferences.validate(prefs), "conf").decode()
        self.assertIn('pcall(hl.unbind, "SUPER + K")', lua_out)
        self.assertIn('hl.define_submap("resize", "reset"', lua_out)
        self.assertIn("locked = true", lua_out)
        self.assertIn("unbind = SUPER, K", conf_out)

    def test_raw_argument_is_escaped_in_lua(self):
        prefs = deepcopy(preferences.DEFAULT)
        prefs["bindings"] = [self.custom("SUPER + F2")]
        prefs["bindings"][0]["command"] = 'printf "%s" "$HOME"'
        rendered = preferences.render(preferences.validate(prefs), "lua").decode()
        self.assertIn('printf \\034%s\\034 \\034$HOME\\034', rendered)


class PreferencesTests(Paths):
    def setUp(self):
        super().setUp()
        self.path("config/hypr/hyprland.lua", "-- cerelac-rice managed loader")

    def test_apply_and_undo_redo_restore_persistent_override(self):
        old = preferences.read()
        new = deepcopy(old)
        new["options"] = {"border": 11}
        with patch.object(hypr, "connected", return_value=False):
            self.assertEqual(preferences.commit(lambda _: new, expected=old), new)
            self.assertEqual(preferences.read(), new)
            self.assertIn(b"border_size", (project_config() / "override.lua").read_bytes())
            self.assertEqual(preferences.commit(lambda _: None, history_move="undo"), old)
            self.assertEqual(preferences.commit(lambda _: None, history_move="redo"), new)

    def test_live_apply_failure_rolls_back_and_reloads_old_values(self):
        old = preferences.read()
        new = deepcopy(old)
        new["options"] = {"border": 11}
        with patch.object(hypr, "connected", return_value=True), patch.object(
            hypr, "config_errors", return_value=[]
        ), patch.object(hypr, "reload_config", side_effect=[RuntimeError("invalid"), None]) as reload:
            with self.assertRaisesRegex(RuntimeError, "invalid"):
                preferences.commit(lambda _: new, expected=old)
        self.assertEqual(preferences.read(), old)
        self.assertEqual(reload.call_count, 2)

    def test_invalid_types_ranges_and_stale_edit(self):
        old = preferences.read()
        for value in (True, -1, 16, "2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                hypr.validate_option("border", value)
        stale = {**old, "barSize": 42}
        with self.assertRaisesRegex(RuntimeError, "another window"):
            preferences.commit(lambda _: old, expected=stale)

    def test_animation_curves_rules_and_gestures_render_both_formats(self):
        old = preferences.read()
        old["curves"] = {"snappy": {"p1x": 0.05, "p1y": 0.9, "p2x": 0.1, "p2y": 1.0}}
        old["motion"] = {"windowsIn": {"speed": 3.2, "curve": "snappy", "style": "slide", "enabled": True}}
        old["windowRules"] = [{"id": "wr1", "matchClass": "^(kitty)$", "float": True, "enabled": True}]
        old["workspaceRules"] = [{"id": "ws1", "workspace": "2", "monitor": "eDP-1", "layout": "master", "enabled": True}]
        old["gestures"] = [{"id": "g1", "fingers": 3, "direction": "horizontal", "action": "workspace", "enabled": True}]
        valid = preferences.validate(old)
        lua_out = preferences.render(valid, "lua")
        conf_out = preferences.render(valid, "conf")
        self.assertIn(b'hl.curve("snappy"', lua_out)
        self.assertIn(b'hl.window_rule(', lua_out)
        self.assertIn(b'hl.workspace_rule(', lua_out)
        self.assertIn(b'hl.gesture(', lua_out)
        self.assertIn(b"animation = windowsIn, 1, 3.2, snappy, slide", conf_out)
        self.assertIn(b"gesture = 3, horizontal, workspace", conf_out)
        old["motion"]["windowsIn"]["curve"] = 'invalid; config'
        with self.assertRaisesRegex(ValueError, "curve"):
            preferences.validate(old)

    def test_custom_style_keeps_settings_and_roundtrips(self):
        old = preferences.read()
        desired = {**old, "style": "custom", "reducedMotion": True}
        desired["components"] = {**old["components"], "glyph": "nothing", "bar": "classic"}
        desired["presets"] = {"test": deepcopy(desired["components"])}
        desired["customThemes"] = {"favorite": {"label": "Favorite", **dict.fromkeys(preferences.PALETTE, "#771122")}}
        desired["themes"]["custom"] = "favorite"
        with patch.object(hypr, "connected", return_value=False):
            preferences.commit(lambda _: desired)
        result = read_json(preferences.path())
        self.assertEqual(result["presets"]["test"], desired["components"])
        self.assertTrue(result["reducedMotion"])
        self.assertEqual(preferences.runtime_state(result)["palette"]["label"], "Favorite")

    def test_missing_dependency_blocks_live_style_activation(self):
        prefs = preferences.read()
        prefs["style"] = "nothing"
        with patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "quickshell"):
                styles.require_compatible(prefs)

    def test_style_failed_activation_restores_preferences_and_provider(self):
        old = preferences.read()
        with patch.object(hypr, "connected", return_value=True), patch.object(
            styles, "reconcile", side_effect=[RuntimeError("start failed"), None]
        ) as reconcile:
            with self.assertRaisesRegex(RuntimeError, "start failed"):
                preferences.commit(lambda value: {**value, "style": "nothing"})
        self.assertEqual(preferences.read(), old)
        self.assertEqual(reconcile.call_args_list[-1].args, (old,))


class InstallerTests(Paths):
    def setUp(self):
        super().setUp()
        self.env = installer.environment()
        self.env["programs"]["sudo"] = "/usr/bin/sudo"
        self.manifest = state_home() / "installation.json"
        self.journal = state_home() / "install-journal.json"
        inventory = [f"{name} 1-1" for file in ("required.txt", "desktop.txt") for name in installer.names(file)]
        for attr, value in {"package_inventory": inventory, "check_stage": None}.items():
            patcher = patch.object(installer, attr, return_value=value)
            self.addCleanup(patcher.stop)
            patcher.start()

    def run_install(self, *args):
        parsed = installer.parser().parse_args([*args, "--yes"])
        installer.install(parsed, installer.environment() | {
            "programs": self.env["programs"], "packageLock": self.env["packageLock"],
        }, self.manifest, self.journal)

    def test_dry_run_creates_no_xdg_tree(self):
        self.run_install("--dry-run", "--minimal")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_minimal_update_and_remove(self):
        self.run_install("--minimal")
        original = self.path("config/hypr/hyprland.lua").read_bytes()
        prefs = self.path("config/cerelac-rice/preferences.json", '{"reducedMotion":true}')
        self.run_install("--update")
        self.assertEqual(self.path("config/hypr/hyprland.lua").read_bytes(), original)
        installer.removal(read_json(self.manifest), self.manifest, self.journal,
                          installer.parser().parse_args(["--uninstall", "--yes"]))
        self.assertFalse(self.path("config/hypr/hyprland.lua").exists())
        self.assertTrue(prefs.is_file())

    def test_fresh_deploys_host_desktop_and_virtualbox_adaptations(self):
        inv = [f"{name} 1-1" for file in ("required.txt", "desktop.txt") for name in installer.names(file)]
        inv.extend(["mesa 1-1", "virtualbox-guest-utils 1-1"])
        with patch.object(installer, "package_inventory", return_value=inv):
            parsed = installer.parser().parse_args(["--fresh", "--skip-aur", "--yes"])
            installer.install(parsed, installer.environment() | {
                "programs": {**self.env["programs"], "systemctl": None},
                "packageLock": False,
                "drmOutputs": ["Virtual-1"],
                "virt": "oracle",
                "gpu": [],
            }, self.manifest, self.journal)
        self.assertTrue(self.path("config/quickshell/glyph-launcher/shell.qml").is_file())
        self.assertTrue(self.path("state/rice/bar-mode").is_file())
        self.assertEqual(self.path("state/rice/bar-mode").read_text().strip(), "glyph")
        self.assertIn("Kool_Quick_Settings.sh", self.path("config/hypr/configs/system_keybinds.lua").read_text())
        self.assertIn("Virtual-1", self.path("config/hypr/UserConfigs/monitors.lua").read_text())
        self.assertIn("WLR_NO_HARDWARE_CURSORS", self.path("config/hypr/UserConfigs/vm_overrides.lua").read_text())
        self.assertTrue(self.path("local/bin/start-cerelac-hyprland").is_file() or (self.root / ".local/bin/start-cerelac-hyprland").is_file())

    def test_migrate_audited_kooldots_shortcut_and_rollback(self):
        root = self.path("config/hypr/hyprland.lua", '-- user config\n')
        legacy = self.path("config/hypr/scripts/Kool_Quick_Settings.sh", "exit 0\n")
        binds = self.path("config/hypr/configs/system_keybinds.lua",
                          f'bind("SUPER SHIFT", "E", exec_cmd("{hypr.LEGACY}"), {{ description = "Quick settings menu" }})\n')
        previous = binds.read_text()
        self.run_install("--migrate")
        # Original Kool_Quick_Settings binding is preserved verbatim during Phase 1 migration.
        self.assertEqual(binds.read_text(), previous)
        self.assertEqual(root.read_text().count("managed loader start"), 1)
        self.run_install("--update")
        self.assertEqual(root.read_text().count("managed loader start"), 1)
        self.assertTrue(legacy.is_file())
        installer.removal(read_json(self.manifest), self.manifest, self.journal,
                          installer.parser().parse_args(["--uninstall", "--yes"]))
        self.assertEqual(binds.read_text(), previous)
        self.assertEqual(root.read_text(), "-- user config\n")

    def test_detects_hyde_and_end4_installations(self):
        cfg = self.path("config/hypr/hyprland.conf", "# HyDE config\n")
        self.path("config/hyde/hyde.conf", "")
        self.assertEqual(installer.detect_rice(cfg), "hyde")
        end4 = self.path("config/quickshell/ii/shell.qml", "")
        self.assertTrue(end4.is_file())

    def test_generic_hyprlang_user_overrides_survive_migration(self):
        config = self.path("config/hypr/hyprland.conf", "general:border_size = 5\n")
        unmanaged = self.path("config/hypr/monitors.conf", "monitor = ,preferred,auto,1\n")
        self.run_install("--migrate")
        self.assertIn("source =", config.read_text())
        self.assertEqual(unmanaged.read_text(), "monitor = ,preferred,auto,1\n")
        self.assertEqual(read_json(project_config() / "install.json")["profile"], "custom")

    def test_modified_entry_blocks_uninstall_and_repair(self):
        self.run_install("--minimal")
        entry = self.path("config/hypr/hyprland.lua")
        entry.write_text(entry.read_text() + "-- outside edit\n")
        with self.assertRaisesRegex(RuntimeError, "externally"):
            self.run_install("--repair")
        with self.assertRaisesRegex(RuntimeError, "outside"):
            installer.removal(read_json(self.manifest), self.manifest, self.journal,
                              installer.parser().parse_args(["--uninstall", "--yes"]))
        self.assertTrue(entry.read_text().endswith("-- outside edit\n"))

    def test_missing_network_or_package_failure_leaves_configuration(self):
        with patch.object(installer, "package_inventory", return_value=[]), patch.object(
            subprocess, "run", side_effect=subprocess.CalledProcessError(1, "pacman")
        ):
            with self.assertRaises(subprocess.CalledProcessError):
                self.run_install("--fresh")
        self.assertFalse(self.path("config/hypr/hyprland.lua").exists())
        self.assertFalse(self.journal.exists())

    def test_optional_aur_with_missing_helper_reports_before_deploying(self):
        self.env["programs"]["yay"] = None
        self.env["programs"]["paru"] = None
        with self.assertRaisesRegex(RuntimeError, "yay or paru"):
            self.run_install("--fresh", "--with", "wallust")
        self.assertFalse(self.path("config/hypr/hyprland.lua").exists())

    def test_repair_replaces_only_a_damaged_application_file(self):
        self.run_install("--minimal")
        application = self.path("data/cerelac-rice/backend/common.py")
        expected = application.read_bytes()
        application.write_text("damaged")
        self.run_install("--repair")
        self.assertEqual(application.read_bytes(), expected)

    def test_insufficient_disk(self):
        with patch.object(installer.shutil, "disk_usage", return_value=installer.shutil._ntuple_diskusage(1, 0, 1)):
            with self.assertRaisesRegex(RuntimeError, "64 MiB"):
                self.run_install("--minimal")


class ProviderTests(unittest.TestCase):
    def test_quickshell_plain_text_for_an_empty_instance_list(self):
        with patch.object(styles, "command") as run:
            run.return_value = subprocess.CompletedProcess([], 0, "No running instances.\n", "")
            self.assertFalse(styles.instance(styles.DESKTOP))
            run.return_value = subprocess.CompletedProcess([], 0, '[{"id":"test"}]', "")
            self.assertTrue(styles.instance(styles.DESKTOP))


class ThemeAndWallpaperTests(Paths):
    def test_collection_ignores_non_images_without_following_subtrees(self):
        self.path("walls/a.png", "fixture")
        self.path("walls/a.txt", "fixture")
        self.path("walls/sub/b.jpg", "fixture")
        self.assertEqual(wallpaper.collection(self.path("walls")), [str(self.path("walls/a.png"))])

    def test_rofi_adapts_only_the_upstream_palette_and_wallpaper_paths(self):
        baseline = rofi.style("KooL_style-1")
        self.assertIn("rofi-palette.rasi", baseline)
        self.assertNotIn('url("~/.config/rofi/.current_wallpaper"', baseline)
        with self.assertRaisesRegex(ValueError, "Unknown upstream"):
            rofi.style("../bad")


class AuditTests(unittest.TestCase):
    def test_incomplete_audit_cannot_pass_equivalence(self):
        with self.assertRaisesRegex(ValueError, "Missing live binds"):
            audit.signature({"runtime": {"binds": {"unavailable": "offline"}}})


if __name__ == "__main__":
    unittest.main()
