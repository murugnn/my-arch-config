"""GTK4 installer that reviews and executes the shared backend on worker threads."""
import argparse
import copy
import shlex
import sys
import tempfile
from pathlib import Path
from threading import Thread

from backend.common import read_json, state_home
from installer.ui import COMPONENTS as OPTIONAL, INSTALL_MODES

MODES = {
    "fresh": "Fresh installation",
    "migrate": "Migrate existing rice",
    "update": "Update existing installation",
    "repair": "Repair existing installation",
    "backup": "Back up managed configuration",
    "restore": "Restore previous configuration",
    "uninstall": "Uninstall",
}
FIXED = (
    "Complete captured desktop",
    "Fonts, GTK and Qt themes, icons and cursors",
    "Kitty, Ghostty and Zsh configuration",
    "Audio integration and default desktop utilities",
)
CHECKLIST_STYLE = """
window.cerelac-installer {
    background-color: #101d31;
    color: #eff6ff;
}
.cerelac-installer .installer-frame {
    background-color: #192c46;
    border: 1px solid #516987;
    border-radius: 6px;
    padding: 16px;
}
.cerelac-installer .installer-heading,
.cerelac-installer .installer-section {
    font-family: monospace;
    font-weight: bold;
    color: #a9dbf5;
}
.cerelac-installer .installer-heading {
    font-size: 21px;
}
.cerelac-installer .installer-muted {
    color: #c1d0e2;
}
.cerelac-installer .installer-inset {
    background-color: #122238;
    border: 1px solid #435c7a;
    border-radius: 4px;
}
.cerelac-installer textview,
.cerelac-installer textview text {
    background-color: #122238;
    color: #eff6ff;
}
.cerelac-installer checkbutton {
    border-radius: 4px;
    padding: 3px 6px;
}
.cerelac-installer checkbutton:focus-visible {
    background-color: #2d4869;
    outline: 1px solid #9fd8f5;
    outline-offset: -1px;
}
.cerelac-installer checkbutton:disabled {
    color: #b7c8dc;
}
.cerelac-installer button.suggested-action {
    background-image: none;
    background-color: #9dd9f5;
    color: #102238;
}
.cerelac-installer button.suggested-action:hover {
    background-color: #c6eeff;
}
.cerelac-installer button.suggested-action:disabled {
    background-color: #40617a;
    color: #dae6ef;
}
"""


def gtk():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk
    return GLib, Gtk


def available():
    try:
        gtk()
    except (ImportError, ValueError):
        return False
    return True


def initial_mode(args, env, manifest, journal):
    from installer.main import installed_mode, pending_journal
    return "restore" if pending_journal(journal) else installed_mode(args, env, read_json(manifest))


def prepare_review(args, env, manifest, journal):
    from installer import main
    plan = main.make_plan(args, env, read_json(manifest), manifest, journal)
    summary = main.describe(plan, manifest, journal)
    summary += ["Optional packages: " + (", ".join(args.optional) or "none")]
    summary += ["", "Configuration paths in the plan", *(row["path"] for row in plan["records"])]
    return plan, main.fingerprint(plan), "\n".join(summary)


def apply_review(args, env, manifest, journal, reviewed, log):
    from installer import main
    with tempfile.TemporaryDirectory(prefix="cerelac-auth-") as tmp:
        helper = Path(tmp) / "askpass"
        helper.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable) + " -m installer.gui --askpass \"$@\"\n")
        helper.chmod(0o700)
        pacman_auth = helper.with_name("pacman-auth")
        pacman_auth.write_text('#!/bin/sh\nexec /usr/bin/sudo -A -- "$@"\n')
        pacman_auth.chmod(0o700)
        return main.execute(args, env, manifest, journal, reviewed=reviewed, askpass=helper, log=log)


def run_installer(args, env, manifest, journal):
    from installer import main

    if not gtk_init_check():
        raise RuntimeError("GTK could not connect to this graphical session. Use --tui.")
    GLib, Gtk = gtk()
    from gi.repository import Gdk, GObject

    args = copy.deepcopy(args)
    result = {"failed": False}
    app = Gtk.Application(application_id="io.github.murugnn.CerelacRice")

    def build(application):
        if application.get_active_window() is not None:
            application.get_active_window().present()
            return

        win = Gtk.ApplicationWindow(application=application, title="cerelac-rice Installer")
        win.set_default_size(720, 610)
        win.add_css_class("cerelac-installer")
        provider = Gtk.CssProvider()
        provider.load_from_data(CHECKLIST_STYLE.encode())
        Gtk.StyleContext.add_provider_for_display(win.get_display(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        stack = Gtk.Stack(vexpand=True)
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=16,
                        margin_bottom=16, margin_start=16, margin_end=16)
        frame.add_css_class("installer-frame")
        frame.append(stack)
        win.set_child(frame)
        state = {"busy": False, "review": None}

        def label(text, css_class=None):
            item = Gtk.Label(label=text, xalign=0, wrap=True)
            if css_class:
                item.add_css_class(css_class)
            return item

        def page(name, title):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            box.append(label(title, "installer-heading"))
            stack.add_named(box, name)
            return box

        def buttons(parent):
            row = Gtk.Box(spacing=8, halign=Gtk.Align.END)
            parent.append(row)
            return row

        def button(parent, title, callback, primary=False):
            item = Gtk.Button(label=title, use_underline=True)
            if primary:
                item.add_css_class("suggested-action")
            item.connect("clicked", callback)
            parent.append(item)
            return item

        def scroll(parent, child):
            scrolled = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
            scrolled.add_css_class("installer-inset")
            scrolled.set_child(child)
            parent.append(scrolled)
            return scrolled

        def text_view(parent):
            item = Gtk.TextView(editable=False, cursor_visible=False, monospace=True,
                                wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=10, bottom_margin=10,
                                left_margin=12, right_margin=12)
            scroll(parent, item)
            return item

        def show(name, default_widget):
            stack.set_visible_child_name(name)
            win.set_default_widget(default_widget)

        choices = page("choices", "Installation options")
        operation = Gtk.Box(spacing=10)
        operation.append(label("Operation"))
        mode = Gtk.DropDown.new_from_strings(list(MODES.values()))
        mode.set_hexpand(True)
        mode.set_selected(list(MODES).index(initial_mode(args, env, manifest, journal)))
        operation.append(mode)
        choices.append(operation)

        selection = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=10,
                            margin_bottom=10, margin_start=12, margin_end=12)
        scroll(choices, selection)
        selection.append(label("Arrow keys move through options. Space toggles the selection.", "installer-muted"))

        components = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        selection.append(components)
        components.append(label("Included with cerelac-rice", "installer-section"))
        for name in FIXED:
            components.append(Gtk.CheckButton(label=name, active=True, sensitive=False))
        components.append(label("Optional components", "installer-section"))
        flags = {}
        for key, name in OPTIONAL.items():
            item = Gtk.CheckButton(label=name, active=key in args.optional)
            components.append(item)
            flags[key] = item

        option_rows = list(flags.values())

        def move_option(controller, key, _keycode, _modifiers):
            if key not in (Gdk.KEY_Up, Gdk.KEY_Down):
                return False
            index = option_rows.index(controller.get_widget())
            index += -1 if key == Gdk.KEY_Up else 1
            if 0 <= index < len(option_rows):
                option_rows[index].grab_focus()
            return True

        for item in option_rows:
            arrows = Gtk.EventControllerKey()
            arrows.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
            arrows.connect("key-pressed", move_option)
            item.add_controller(arrows)

        settings = Gtk.Expander(label="Preservation and wallpapers")
        settings_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_start=10)
        preserve = Gtk.CheckButton(label="Preserve compatible existing settings", active=not args.no_preserve)
        preserve.set_tooltip_text("Keep compatible monitor, input, keyboard, shortcut and application settings.")
        skip = Gtk.CheckButton(label="Skip required AUR packages", active=args.skip_aur)
        skip.set_tooltip_text("Some themes, fonts, wallpaper tools and defaults depend on AUR packages.")
        workstation = Gtk.CheckButton(label="Install additional workstation applications", active=not args.desktop_only)
        login = Gtk.CheckButton(label="Configure the Nothing login and Hyprland session", active=not args.no_login)
        reboot = Gtk.CheckButton(label="Reboot after the installation succeeds", active=not args.no_reboot)
        settings_box.append(preserve)
        settings_box.append(skip)
        settings_box.append(workstation)
        settings_box.append(login)
        settings_box.append(reboot)
        wall = Gtk.Entry(placeholder_text="Leave blank to keep the default", text=args.wallpaper or "")
        lock = Gtk.Entry(placeholder_text="Leave blank to keep the default", text=args.lock_wallpaper or "")
        settings_box.append(label("Desktop wallpaper path"))
        settings_box.append(wall)
        settings_box.append(label("Lock screen wallpaper path"))
        settings_box.append(lock)
        settings.set_child(settings_box)
        if args.no_preserve or args.skip_aur or args.wallpaper or args.lock_wallpaper:
            settings.set_expanded(True)
        components.append(settings)

        system = Gtk.Expander(label="Detected system")
        system_info = label("\n".join(main.system_summary(env)), "installer-muted")
        system_info.set_margin_top(8)
        system_info.set_selectable(True)
        system.set_child(system_info)
        selection.append(system)
        replace = Gtk.CheckButton(label="Back up and replace conflicting files", active=args.replace_existing)
        choices.append(replace)

        def refresh_mode(*_):
            selected = list(MODES)[mode.get_selected()]
            components.set_visible(selected in INSTALL_MODES)
            login.set_visible(selected in ("fresh", "migrate"))
            reboot.set_visible(selected in ("fresh", "migrate"))

        mode.connect("notify::selected", refresh_mode)
        refresh_mode()

        review = page("review", "Review changes")
        review_status = label("Review the package, file and backup plan before applying it.")
        review.append(review_status)
        review_buffer = text_view(review).get_buffer()
        review_actions = buttons(review)

        progress = page("progress", "Installation log")
        stage = label("Preparing the operation…")
        progress.append(stage)
        log_view = text_view(progress)
        log_buffer = log_view.get_buffer()
        log_end = log_buffer.create_mark(None, log_buffer.get_end_iter(), False)
        progress_actions = buttons(progress)

        def show_choices(*_):
            show("choices", review_button)
            review_button.grab_focus()

        def start_review(*_):
            prep = copy.copy(args)
            prep.mode = list(MODES)[mode.get_selected()]
            prep.optional = [key for key in args.optional if key not in flags]
            prep.optional.extend(key for key, item in flags.items() if item.get_active())
            prep.no_preserve = not preserve.get_active()
            prep.skip_aur = skip.get_active()
            prep.desktop_only = not workstation.get_active()
            prep.no_login = not login.get_active()
            prep.no_reboot = not reboot.get_active()
            prep.replace_existing = replace.get_active()
            prep.wallpaper = wall.get_text().strip() or None
            prep.lock_wallpaper = lock.get_text().strip() or None
            prep.yes = True
            state.update(busy=True, review=None)
            apply.set_sensitive(False)
            back.set_sensitive(False)
            review_status.set_text("Building the plan…")
            review_buffer.set_text("")
            show("review", apply)

            def reviewed(value, error):
                state["busy"] = False
                back.set_sensitive(True)
                if error:
                    review_status.set_text("Could not build the plan")
                    review_buffer.set_text(error)
                    back.grab_focus()
                    return
                plan, fingerprint, summary = value
                state["review"] = (prep, fingerprint)
                review_status.set_text("Resolve the conflicts below before applying." if plan["blockers"]
                                       else "Review the packages, files and backups for this operation.")
                review_buffer.set_text(summary)
                apply.set_sensitive(not (plan["blockers"] or prep.dry_run))
                (apply if apply.get_sensitive() else back).grab_focus()

            def review_worker():
                try:
                    value = prepare_review(prep, env, manifest, journal)
                except Exception as error:
                    GLib.idle_add(reviewed, None, str(error))
                else:
                    GLib.idle_add(reviewed, value, None)

            Thread(target=review_worker, daemon=True).start()

        def append_log(line):
            log_buffer.insert(log_buffer.get_end_iter(), line + "\n")
            log_view.scroll_mark_onscreen(log_end)
            if line.startswith(("Backup saved", "Synchronizing", "Building", "Installing", "Validating",
                                "Deploying", "Deployed", "Enabling", "Setting up", "Rebooting",
                                "Required packages")):
                stage.set_text(line)

        def finished(plan, error):
            state["busy"] = False
            result["failed"] = bool(error)
            close.set_sensitive(True)
            if error:
                stage.set_text("Operation failed")
                append_log(error)
                append_log(f"Review {state_home() / 'installation.log'} or run ./restore.sh from a TTY.")
                retry.set_visible(True)
            else:
                stage.set_text("Operation completed")
                copy_start.set_visible(plan["mode"] in INSTALL_MODES)
            close.grab_focus()

        def run_review(*_):
            if state["busy"] or not apply.get_sensitive():
                return
            prep, fingerprint = state["review"]
            state["busy"] = True
            close.set_sensitive(False)
            retry.set_visible(False)
            copy_start.set_visible(False)
            log_buffer.set_text("")
            stage.set_text("Preparing the operation…")
            show("progress", close)

            def apply_worker():
                try:
                    plan = apply_review(prep, env, manifest, journal, fingerprint,
                                        lambda line: GLib.idle_add(append_log, line))
                except Exception as error:
                    GLib.idle_add(finished, None, str(error))
                else:
                    GLib.idle_add(finished, plan, None)

            Thread(target=apply_worker, daemon=True).start()

        choice_actions = buttons(choices)
        button(choice_actions, "_Cancel", lambda *_: win.close())
        review_button = button(choice_actions, "_Review", start_review, True)
        back = button(review_actions, "_Back", show_choices)
        apply = button(review_actions, "_Apply", run_review, True)
        retry = button(progress_actions, "Review _again", show_choices)
        retry.set_visible(False)
        copy_start = button(progress_actions, "Copy startup _command",
                            lambda *_: win.get_clipboard().set(
                                GObject.Value(str, "~/.local/bin/start-cerelac-hyprland")))
        copy_start.set_visible(False)
        close = button(progress_actions, "_Close", lambda *_: win.close(), True)

        def escape(_controller, key, _keycode, _modifiers):
            if key != Gdk.KEY_Escape or state["busy"]:
                return False
            if stack.get_visible_child_name() == "review":
                show_choices()
            else:
                win.close()
            return True

        keyboard = Gtk.EventControllerKey()
        keyboard.connect("key-pressed", escape)
        win.add_controller(keyboard)
        win.connect("close-request", lambda *_: state["busy"])
        show("choices", review_button)
        win.present()
        mode.grab_focus()

    app.connect("activate", build)
    status = app.run([])
    return status or int(result["failed"])


def gtk_init_check():
    _, Gtk = gtk()
    return Gtk.init_check()


def run_askpass(prompt):
    _, Gtk = gtk()
    app = Gtk.Application()
    result = {"secret": None}

    def activate(application):
        win = Gtk.ApplicationWindow(application=application, title="cerelac-rice Authentication")
        win.set_default_size(440, 140)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=16,
                      margin_bottom=16, margin_start=16, margin_end=16)
        message = Gtk.Label(label=prompt, wrap=True, xalign=0)
        entry = Gtk.PasswordEntry(show_peek_icon=True)
        accept = Gtk.Button(label="Authenticate")
        cancel = Gtk.Button(label="Cancel")
        buttons = Gtk.Box(spacing=8)
        buttons.append(accept)
        buttons.append(cancel)

        def submit(*_):
            result["secret"] = entry.get_text()
            entry.set_text("")
            win.close()

        accept.connect("clicked", submit)
        cancel.connect("clicked", lambda *_: win.close())
        entry.connect("activate", submit)
        box.append(message)
        box.append(entry)
        box.append(buttons)
        win.set_child(box)
        win.present()
        entry.grab_focus()

    app.connect("activate", activate)
    app.run([])
    if not result["secret"]:
        return 1
    print(result["secret"], flush=True)
    return 0


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--askpass", nargs="?", const="Administrator authentication required.", required=True)
    raise SystemExit(run_askpass(cli.parse_args().askpass))
