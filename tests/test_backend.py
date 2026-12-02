import contextlib
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.common import read_json, state_home, write_json
from backend.transaction import entries, image, snapshot, transact
from installer import gui, login, main, package_manager, payload, recovery, system_setup, ui, user_packages


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.context = contextlib.ExitStack()
        self.addCleanup(self.context.close)
        self.home = Path(self.context.enter_context(tempfile.TemporaryDirectory()))
        self.context.enter_context(patch.dict(os.environ, {
            "HOME": str(self.home), "XDG_CONFIG_HOME": "", "XDG_DATA_HOME": "", "XDG_STATE_HOME": "",
            "DISPLAY": "", "WAYLAND_DISPLAY": "",
        }))
        self.hypr = self.home / ".config/hypr"
        self.entry = self.hypr / "hyprland.lua"
        self.manifest = state_home() / "installation.json"
        self.journal = state_home() / "install-journal.json"
        self.env = {
            "config": self.entry, "existing": False, "detectedRice": "none", "drmOutputs": ["DP-2"],
            "packageLock": False, "programs": {"sudo": "sudo", "yay": None, "paru": None},
        }
        self.context.enter_context(patch("installer.main.package_inventory", return_value=["installed 1"]))
        self.context.enter_context(patch("installer.main.package_manager.apply"))
        self.login = self.context.enter_context(patch("installer.main.system_setup.configure_login"))
        self.reboot = self.context.enter_context(patch("installer.main.system_setup.reboot"))
        self.validation = self.context.enter_context(patch("installer.main.payload.verify_config"))
        self.context.enter_context(patch("installer.main.os.geteuid", return_value=os.getuid() or 1000))

    def args(self, *flags):
        return main.parser().parse_args([*flags, "--yes", "--tui"])

    def store(self, path, value, mode=0o644):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
        path.chmod(mode)

    def plan(self, args):
        return main.make_plan(args, self.env, read_json(self.manifest), self.manifest, self.journal)

    def execute(self, args):
        return main.execute(args, self.env, self.manifest, self.journal,
                            reviewed=main.fingerprint(self.plan(args)), log=lambda _: None)

    def test_fresh_update_restore_and_uninstall(self):
        fresh = self.plan(self.args("--fresh"))
        self.assertEqual(fresh["mode"], "fresh")
        self.assertFalse(self.hypr.exists())
        self.assertIn("hyprland", fresh["packages"]["missing"])
        self.assertIn("wallust", fresh["packages"]["aur"])
        self.assertIn("yay-bin", fresh["packages"]["aur"])
        self.assertIn("oh-my-zsh-git", fresh["packages"]["aur"])
        self.assertIn("pokemon-colorscripts-git", fresh["packages"]["aur"])
        self.assertTrue(fresh["setupLogin"])
        self.assertTrue(fresh["reboot"])
        self.assertIn("sddm", fresh["packages"]["missing"])
        self.execute(self.args("--fresh"))
        self.reboot.assert_called_once()
        self.assertTrue(self.login.call_args.args[0]["setupLogin"])
        self.env["existing"] = True
        self.assertEqual(self.plan(self.args())["mode"], "update")
        monitor = self.hypr / "UserConfigs/monitors.lua"
        self.assertIn('"DP-2"', monitor.read_text())
        bundled_wall = payload.ROOT / "assets/wallpapers/9thcm3X1.png"
        deployed_wall = self.home / "Pictures/wallpapers/9thcm3X1.png"
        self.assertEqual(deployed_wall.read_bytes(), bundled_wall.read_bytes())
        self.assertEqual((self.hypr / "wallpaper_effects/.wallpaper_current").read_bytes(), bundled_wall.read_bytes())
        self.assertEqual((self.hypr / "wallpaper_effects/.hyprlock_current").resolve(), deployed_wall.resolve())
        self.assertEqual((self.hypr / "rofi/.current_wallpaper").resolve(), deployed_wall.resolve())
        self.assertEqual(read_json(self.home / ".local/state/rice/glyph.json")["wall"], str(deployed_wall))
        self.assertIn('gtk-theme-name="Flat-Remix-GTK-Blue-Light"', (self.home / ".gtkrc-2.0").read_text())
        self.assertEqual(os.readlink(self.hypr / "waybar/config"), "configs/BOT-&-Left-SouthWest")
        self.assertEqual(snapshot(self.home / ".config/systemd/user/swaync.service")["link"], "/dev/null")
        launcher = self.home / ".local/bin/start-cerelac-hyprland"
        self.assertEqual(launcher.stat().st_mode & 0o777, 0o755)
        self.assertTrue(self.manifest.is_file())
        self.assertFalse(self.journal.exists())
        previous = read_json(self.manifest)["lastBackup"]
        self.execute(self.args("--update"))
        self.reboot.assert_called_once()
        self.assertTrue(all(row["before"] == row["after"] for row in self.plan(self.args("--update"))["records"]))
        self.execute(self.args("--restore"))
        self.assertEqual(read_json(self.manifest)["lastBackup"], previous)
        unrelated = self.home / ".config/unknown/app.conf"
        self.store(unrelated, "keep")
        self.execute(self.args("--uninstall"))
        self.assertFalse(self.entry.exists())
        self.assertFalse(self.manifest.exists())
        self.assertEqual(unrelated.read_text(), "keep")

    def test_kooldots_migration_preserves_local_overrides_and_recovery(self):
        self.store(self.entry, "-- earlier KoolDots desktop", 0o640)
        self.store(self.hypr / "scripts/Kool_Quick_Settings.sh", "#!/bin/sh\n", 0o755)
        self.store(self.hypr / "UserConfigs/monitors.lua", "-- local monitors")
        bind_file = self.hypr / "UserConfigs/user_keybinds.lua"
        self.store(bind_file, "-- local binding\n" + payload.RETIRED_BINDING.decode())
        service = self.home / ".config/systemd/user/waybar.service"
        service.parent.mkdir(parents=True)
        service.symlink_to("/usr/lib/systemd/user/waybar.service")
        self.env.update(existing=True, detectedRice="kooldots")
        dry = self.plan(self.args("--migrate"))
        self.assertTrue(dry["blockers"])
        self.assertIn(str(service), dry["services"])
        self.execute(self.args("--backup"))
        named = recovery.list_backups()[0]
        self.assertEqual(recovery.read_backup(named)["files"][str(service)]["link"],
                         "/usr/lib/systemd/user/waybar.service")
        self.execute(self.args("--migrate", "--replace-existing"))
        self.assertEqual((self.hypr / "UserConfigs/monitors.lua").read_text(), "-- local monitors")
        self.assertEqual(bind_file.read_text(), "-- local binding\n")
        self.assertEqual(os.readlink(service), "/dev/null")
        self.assertTrue((self.hypr / ".initial_startup_done").exists())
        self.assertIn(self.hypr / "UserConfigs/monitors.lua", self.validation.call_args.args[0])
        self.execute(self.args("--restore"))
        self.assertEqual(self.entry.read_text(), "-- earlier KoolDots desktop")
        self.assertEqual(self.entry.stat().st_mode & 0o777, 0o640)
        self.assertEqual(os.readlink(service), "/usr/lib/systemd/user/waybar.service")
        self.assertIn(payload.RETIRED_BINDING, bind_file.read_bytes())
        self.assertFalse((self.hypr / ".initial_startup_done").exists())

    def test_legacy_migration_and_named_backup(self):
        legacy = self.hypr / "hyprland.conf"
        self.store(legacy, "source = other.conf", 0o600)
        self.store(self.hypr / "other.conf", "unrelated")
        self.env.update(existing=True, config=legacy, detectedRice="custom")
        self.execute(self.args("--migrate", "--replace-existing"))
        self.assertFalse(legacy.exists())
        identifier = recovery.list_backups()[0]
        self.execute(self.args("--restore-backup", identifier))
        self.assertEqual(legacy.read_text(), "source = other.conf")
        self.assertFalse(self.entry.exists())
        self.assertTrue((self.hypr / "other.conf").exists())

    def test_update_keeps_edit_repair_restores_deleted_file(self):
        self.execute(self.args("--fresh"))
        self.store(self.entry, "-- local edit")
        self.execute(self.args("--update"))
        self.assertEqual(self.entry.read_text(), "-- local edit")
        self.assertTrue(self.plan(self.args("--uninstall"))["blockers"])
        self.entry.unlink()
        self.execute(self.args("--repair"))
        self.assertIn('load_module("keybind_index")', self.entry.read_text())

    def test_local_wallpaper_and_backup(self):
        photo = self.home / "mine.png"
        photo.write_bytes(b"local wallpaper")
        self.execute(self.args("--fresh", "--wallpaper", str(photo), "--lock-wallpaper", str(photo)))
        imported = payload.wallpaper_target(str(photo))
        self.assertEqual(read_json(self.home / ".local/state/rice/glyph.json")["wall"], str(imported))
        self.assertEqual(imported.read_bytes(), photo.read_bytes())
        for basename in (".wallpaper_current", ".hyprlock_current"):
            path = self.hypr / "wallpaper_effects" / basename
            self.assertEqual(path.read_bytes(), photo.read_bytes())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.execute(self.args("--backup"))
        checkpoint = recovery.read_backup(recovery.list_backups()[0])
        self.assertIn(str(self.manifest), checkpoint["files"])

    def test_failed_staging_never_marks_install_complete(self):
        self.validation.side_effect = RuntimeError("invalid config")
        with self.assertRaisesRegex(RuntimeError, "invalid config"):
            self.execute(self.args("--fresh"))
        self.assertFalse(self.entry.exists())
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.manifest.exists())
        self.assertIn("invalid config", (state_home() / "installation.log").read_text())

    def test_gtk_callbacks_apply_reviewed_transaction_without_display(self):
        args = main.parser().parse_args(["--fresh", "--gui", "--skip-aur", "--yes"])
        plan, reviewed, summary = gui.prepare_review(args, self.env, self.manifest, self.journal)
        self.assertEqual(plan["mode"], "fresh")
        self.assertIn(str(self.entry), summary)
        self.assertFalse(self.entry.exists())
        applied = gui.apply_review(args, self.env, self.manifest, self.journal, reviewed, lambda _: None)
        self.assertEqual(applied["mode"], "fresh")
        self.assertTrue(self.entry.is_file())
        self.assertTrue(self.manifest.is_file())
        kwargs = main.package_manager.apply.call_args.kwargs
        self.assertEqual(kwargs["askpass"].name, "askpass")
        self.assertFalse(kwargs["askpass"].exists())

    def test_prune_removes_unused_managed_layout_but_keeps_a_local_selection(self):
        bar = self.hypr / "waybar"
        selector = bar / "config"
        obsolete = bar / "configs/old-layout"
        retained = bar / "configs/current-layout"
        self.store(obsolete, "legacy layout")
        self.store(retained, "current layout")
        selector.symlink_to("configs/current-layout")
        changes = {selector: snapshot(selector), retained: snapshot(retained)}
        managed = {str(path): {"original": None, "deployed": snapshot(path)}
                   for path in (selector, obsolete, retained)}
        self.assertEqual(payload.pruned_managed_files(changes, managed), {obsolete: None})
        selector.unlink()
        selector.symlink_to("configs/old-layout")
        self.assertEqual(payload.pruned_managed_files(changes, managed), {})

    def test_recovery_after_interruption(self):
        self.store(self.entry, "-- old")
        records = entries({self.entry: image(b"-- new", 0o644)})
        write_json(self.journal, records)
        self.store(self.entry, "-- new")
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            self.plan(self.args("--fresh"))
        self.execute(self.args("--restore"))
        self.assertEqual(self.entry.read_text(), "-- old")
        self.assertFalse(self.journal.exists())

    def test_reviewed_plan_cannot_change_before_apply(self):
        args = self.args("--fresh")
        plan = self.plan(args)
        with self.assertRaisesRegex(RuntimeError, "changed since review"):
            main.execute(args, self.env, self.manifest, self.journal, reviewed="stale", log=lambda _: None)
        events = []
        main.execute(args, self.env, self.manifest, self.journal, reviewed=main.fingerprint(plan), log=events.append)
        self.assertTrue(any("Installation complete" in line for line in events))

    def test_terminal_checklist_review_and_cancel(self):
        args = main.parser().parse_args([])
        self.env["arch"] = True
        with patch("installer.main.environment", return_value=self.env), \
                patch("installer.main.system_summary", return_value=["Test system"]), \
                patch("installer.ui.interactive", return_value=True), \
                patch("installer.ui.dialog", side_effect=["workstation\nlogin\nreboot", "", ""]) as dialog, \
                patch("installer.main.execute") as execute:
            main.run(args)
        self.assertEqual(args.mode, "fresh")
        self.assertFalse(args.desktop_only or args.no_login or args.no_reboot)
        self.assertEqual([call.args[0] for call in dialog.call_args_list],
                         ["Select installation options", "Installation plan", "Confirm operation"])
        self.assertEqual(execute.call_args.kwargs["reviewed"], main.fingerprint(self.plan(args)))
        with patch("installer.main.environment", return_value=self.env), \
                patch("installer.ui.interactive", return_value=True), \
                patch("installer.ui.dialog", side_effect=ui.Cancelled), \
                patch("installer.main.execute") as execute, self.assertRaises(ui.Cancelled):
            main.run(main.parser().parse_args([]))
        execute.assert_not_called()
        self.assertFalse(self.manifest.exists())

    def test_path_escape(self):
        self.hypr.parent.mkdir()
        self.hypr.symlink_to("/tmp", target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, "crosses a symlink"):
            self.plan(self.args("--fresh"))

    def test_existing_rice_detection(self):
        self.assertEqual(main.detect_rice(self.entry), "none")
        self.store(self.entry, "-- other desktop")
        self.assertEqual(main.detect_rice(self.entry), "custom")
        hyde = self.home / ".config/hyde"
        hyde.mkdir()
        self.assertEqual(main.detect_rice(self.entry), "hyde")
        hyde.rmdir()
        (self.home / ".config/quickshell/ii").mkdir(parents=True)
        self.assertEqual(main.detect_rice(self.entry), "end-4")
        self.store(self.hypr / "scripts/Kool_Quick_Settings.sh", "#!/bin/sh\n")
        self.assertEqual(main.detect_rice(self.entry), "kooldots")

    def test_atomic_file_transaction_and_failed_finalize(self):
        self.store(self.entry, "-- original", 0o600)
        self.store(self.manifest, "old state", 0o600)
        final, = entries({self.manifest: image(b"new state")})

        def fail():
            raise RuntimeError("health failed")

        with self.assertRaisesRegex(RuntimeError, "health failed"):
            transact(self.journal, {self.entry: image(b"-- changed")}, validate=fail, final=final)
        self.assertEqual(self.entry.read_text(), "-- original")
        self.assertEqual(self.manifest.read_text(), "old state")
        self.assertFalse(self.journal.exists())


class LoginTests(unittest.TestCase):
    def test_sddm_payload_installs_its_keyboard_and_relative_fonts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            login.configure("sddm", root)
            theme = root / "usr/share/sddm/themes/cerelac-glyph"
            self.assertTrue((theme / "VirtualKeyboard.qml").is_file())
            self.assertTrue((theme / "fonts/Doto[ROND,wght].ttf").is_file())
            login.configure("restore", root)
            self.assertFalse((theme / "Main.qml").exists())
            self.assertFalse((theme / "fonts").is_symlink())


class PackageTests(unittest.TestCase):
    def test_reviewed_packages_and_bootstrap(self):
        flags = main.parser().parse_args(["--desktop-only", "--with", "zen-browser-bin"])
        plan = package_manager.plan(flags, {"programs": {"yay": None, "paru": None}}, {"hyprland"})
        self.assertIn("hyprland", plan["already"])
        self.assertIn("blueman", plan["missing"])
        self.assertIn("base-devel", plan["missing"])
        self.assertIn("zen-browser-bin", plan["aur"])
        self.assertIn("yay-bin", plan["aur"])
        with patch("installer.package_manager.run_process") as run, \
                patch("installer.package_manager.os.geteuid", return_value=1000), \
                patch("installer.package_manager.shutil.which", return_value="/usr/bin/yay"), \
                patch("installer.package_manager.inventory", return_value=[f"{name} 1" for name in plan["missing"] + plan["aur"]]):
            package_manager.apply(plan, yes=True, emit=print, log=None)
        commands = [entry.args[0] for entry in run.call_args_list]
        self.assertEqual(commands[0][:5], ["sudo", "pacman", "-Syu", "--needed", "--noconfirm"])
        self.assertEqual(commands[2], ["makepkg", "-si", "--noconfirm"])
        self.assertEqual(commands[3][:4], ["/usr/bin/yay", "-S", "--needed", "--noconfirm"])
        self.assertNotIn("yay-bin", commands[3])

    def test_existing_paru_still_installs_yay_bin(self):
        flags = main.parser().parse_args(["--desktop-only"])
        plan = package_manager.plan(flags, {"programs": {"yay": None, "paru": "/usr/bin/paru"}}, {"hyprland"})
        self.assertIn("yay-bin", plan["aur"])
        with patch("installer.package_manager.run_process") as run, \
                patch("installer.package_manager.os.geteuid", return_value=1000), \
                patch("installer.package_manager.inventory", return_value=[f"{name} 1" for name in plan["missing"] + plan["aur"]]):
            package_manager.apply(plan, yes=True, emit=lambda _: None, log=None)
        commands = [entry.args[0] for entry in run.call_args_list]
        self.assertEqual(commands[-1][:4], ["/usr/bin/paru", "-S", "--needed", "--noconfirm"])
        self.assertIn("yay-bin", commands[-1])

    def test_power_profile_services_can_be_enabled_without_reinstalling_packages(self):
        with patch("installer.package_manager.pending_services", return_value=["tlp-pd.service"]), \
                patch("installer.package_manager.run_process") as run, \
                patch("installer.package_manager.os.geteuid", return_value=1000):
            flags = main.parser().parse_args(["--skip-aur", "--desktop-only"])
            installed = set(package_manager.names("required.txt") + package_manager.names("desktop.txt"))
            plan = package_manager.plan(flags, {"programs": {"yay": None, "paru": None}}, installed)
            self.assertFalse(plan["missing"])
            self.assertEqual(plan["enableServices"], ["tlp-pd.service"])
            package_manager.apply(plan, yes=True, emit=lambda _: None, log=None)
        self.assertEqual(run.call_args.args[0], ["sudo", "systemctl", "enable", "--now", "tlp-pd.service"])

    def test_package_failure_reports_missing(self):
        plan = {"missing": ["hyprland"], "aur": [], "helper": None}
        with patch("installer.package_manager.run_process"), \
                patch("installer.package_manager.os.geteuid", return_value=1000), \
                patch("installer.package_manager.inventory", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "missing after installation"):
                package_manager.apply(plan, yes=True, emit=lambda _: None, log=None)

    def test_sddm_selection_includes_virtual_keyboard(self):
        args = main.parser().parse_args(["--skip-aur", "--with", "sddm"])
        plan = package_manager.plan(args, {"programs": {"yay": None, "paru": None}}, set())
        self.assertIn("qt6-virtualkeyboard", plan["missing"])

    def test_workstation_groups_and_multilib(self):
        env = {"programs": {"yay": None, "paru": None}, "repos": ["core", "extra"], "gpu": ["AMD"]}
        plan = package_manager.plan(main.parser().parse_args([]), env, {"linux-lts"})
        self.assertIn("godot", plan["missing"])
        self.assertIn("virtualbox", plan["missing"])
        self.assertIn("linux-lts-headers", plan["missing"])
        self.assertIn("lib32-vulkan-radeon", plan["missing"])
        self.assertIn("visual-studio-code-bin", plan["aur"])
        self.assertTrue(plan["enableMultilib"])
        self.assertNotIn("ayugram-desktop-bin", plan["aur"])
        self.assertNotIn("virtualbox-guest-utils", plan["missing"])
        minimal = package_manager.plan(main.parser().parse_args(["--desktop-only", "--skip-aur"]), env, set())
        self.assertNotIn("godot", minimal["missing"])
        self.assertFalse(minimal["enableMultilib"])
        self.assertFalse(minimal["userTools"])
        vm = package_manager.plan(main.parser().parse_args(["--desktop-only", "--skip-aur"]),
                                  {**env, "virt": "oracle"}, set())
        self.assertIn("virtualbox-guest-utils", vm["missing"])

    def test_user_tools_use_the_regular_account_and_an_isolated_python(self):
        with tempfile.TemporaryDirectory() as temp, \
                patch.dict(os.environ, {"HOME": temp, "XDG_DATA_HOME": ""}), \
                patch("installer.user_packages.os.geteuid", return_value=1000), \
                patch("installer.user_packages.subprocess.check_output", return_value="3.14\n"), \
                patch("installer.package_manager.run_process") as run:
            pending = user_packages.plan()
            self.assertIn("uipro-cli@2.2.3", pending["npm"])
            self.assertIn("oletools==0.60.2", pending["python"])
            package_manager.apply({"missing": [], "aur": [], "helper": None, "userTools": pending},
                                  yes=True, emit=lambda _: None, log=None)
            commands = [call.args[0] for call in run.call_args_list]
            self.assertEqual(commands[0][:4], ["npm", "install", "--global", "--prefix"])
            self.assertEqual(commands[1][:3], ["python", "-m", "venv"])
            venv = Path(temp) / ".local/share/cerelac-rice-tools/python"
            self.assertEqual(commands[2][0], str(venv / "bin/python"))
            self.assertEqual(read_json(venv / ".cerelac.json"), user_packages.python_receipt(pending["python"], "3.14"))

    def test_review_identifies_only_conflicting_power_profile_packages(self):
        env = {"programs": {"yay": None, "paru": None}}
        flags = main.parser().parse_args(["--desktop-only", "--skip-aur"])
        plan = package_manager.plan(flags, env, {"power-profiles-daemon", "networkmanager"})
        self.assertEqual(plan["removePowerConflicts"], ["power-profiles-daemon"])
        with patch("installer.package_manager.run_process") as run, \
                patch("installer.package_manager.os.geteuid", return_value=1000), \
                patch("installer.package_manager.inventory", return_value=[f"{name} 1" for name in plan["missing"]]):
            package_manager.apply(plan, yes=True, emit=lambda _: None, log=None)
        self.assertEqual(run.call_args_list[1].args[0],
                         ["sudo", "pacman", "-R", "--noconfirm", "power-profiles-daemon"])

    def test_multilib_configuration_uses_the_arch_mirror_list(self):
        text = "[options]\nColor\n\n#[multilib]\n#Include = /etc/pacman.d/mirrorlist\n"
        self.assertEqual(system_setup.multilib_config(text), text.replace("#", ""))

    def test_seed_hyprland_preserves_other_sddm_state(self):
        state = "[Last]\nUser=guest\nSession=old.desktop\n\n[General]\nRemember=true\n"
        session = "/usr/share/wayland-sessions/hyprland.desktop"
        updated = login.set_ini(state, "Last", "Session", session)
        self.assertEqual(updated, state.replace("old.desktop", session))


@unittest.skipUnless(shutil.which("Hyprland") and shutil.which("luac"), "Hyprland and Lua are required")
class NativeValidatorTests(unittest.TestCase):
    def test_real_lua_and_compositor_config_verifier(self):
        payload.verify_config({})
