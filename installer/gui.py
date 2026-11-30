"""GTK4 installer that reviews and executes the shared backend on worker threads."""
import argparse
import copy
import shlex
import sys
import tempfile
from pathlib import Path
from threading import Thread

from backend.common import read_json, state_home

MODES = {
    "fresh": "Fresh installation",
    "migrate": "Migrate existing rice",
    "update": "Update existing installation",
    "repair": "Repair existing installation",
    "restore": "Restore previous configuration",
    "uninstall": "Uninstall",
}
OPTIONAL = {
    "blueman": "Bluetooth manager",
    "sddm": "SDDM login manager",
    "mpv": "MPV media player",
    "yt-dlp": "Video downloader",
    "mpvpaper": "Video wallpapers",
    "power-profiles-daemon": "Power profiles",
    "ddcutil": "External monitor brightness",
    "gpu-screen-recorder": "GPU Screen Recorder",
    "nwg-dock-hyprland": "Optional dock",
    "gtk2": "Legacy GTK2 applications",
    "gtk-engine-murrine": "GTK2 Murrine theme engine",
    "pokemon-colorscripts-git": "Pokémon terminal startup artwork",
}
FIXED = (
    "Complete captured desktop",
    "Fonts, GTK and Qt themes, icons and cursors",
    "Kitty, Ghostty and Zsh configuration",
    "Audio integration and default desktop utilities",
)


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
        return main.execute(args, env, manifest, journal, reviewed=reviewed, askpass=helper, log=log)


def run_installer(args, env, manifest, journal):
    from installer import main
    from gi.repository import GObject
    if not gtk_init_check():
        raise RuntimeError("GTK could not connect to this graphical session. Use --tui.")
    GLib, Gtk = gtk()
    args = copy.deepcopy(args)
    result = {"failed": False}
    app = Gtk.Application(application_id="io.github.murugnn.CerelacRice")

    def build(application):
        win = Gtk.ApplicationWindow(application=application, title="cerelac-rice Installer")
        win.set_default_size(850, 650)
        stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=20,
                       margin_bottom=20, margin_start=24, margin_end=24)
        root.append(stack)
        stack.set_vexpand(True)
        win.set_child(root)
        state = {"busy": False, "review": None}

        def page(name, title):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            heading = Gtk.Label(label=title, xalign=0)
            heading.add_css_class("title-1")
            box.append(heading)
            stack.add_named(box, name)
            return box

        def label(parent, text):
            item = Gtk.Label(label=text, xalign=0, wrap=True, selectable=True)
            parent.append(item)
            return item

        def button(parent, title, callback, primary=False):
            item = Gtk.Button(label=title, halign=Gtk.Align.START)
            if primary:
                item.add_css_class("suggested-action")
            item.connect("clicked", callback)
            parent.append(item)
            return item

        def scroll(parent, child):
            scrolled = Gtk.ScrolledWindow(vexpand=True)
            scrolled.set_child(child)
            parent.append(scrolled)
            return scrolled

        def text_view(parent):
            item = Gtk.TextView(editable=False, cursor_visible=False, monospace=True,
                                wrap_mode=Gtk.WrapMode.WORD_CHAR)
            scroll(parent, item)
            return item.get_buffer()

        def show(name):
            stack.set_visible_child_name(name)

        welcome = page("welcome", "Install cerelac-rice")
        label(welcome, "Install the captured Arch Linux Hyprland desktop, migrate an existing setup, or recover an installation.")
        label(welcome, "System detection")
        label(welcome, "\n".join(main.system_summary(env)))

        mode_page = page("mode", "Choose an operation")
        mode = Gtk.DropDown.new_from_strings(list(MODES.values()))
        mode.set_selected(list(MODES).index(initial_mode(args, env, manifest, journal)))
        mode_page.append(mode)
        label(mode_page, "Migration compares files individually. Recovery is also available from a local TTY.")

        options = page("options", "Components and preservation")
        options_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scroll(options, options_body)
        components = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        options_body.append(components)
        for name in FIXED:
            fixed = Gtk.CheckButton(label=name, active=True, sensitive=False)
            components.append(fixed)
        flags = {}
        for key, name in OPTIONAL.items():
            item = Gtk.CheckButton(label=name, active=key in args.optional)
            components.append(item)
            flags[key] = item
        preserve = Gtk.CheckButton(
            label="Preserve compatible monitor, GPU, input, shortcut, wallpaper and application settings",
            active=not args.no_preserve,
        )
        components.append(preserve)
        label(components, "Compatible KoolDots overrides can be kept. Conflicting files are listed for review.")
        skip = Gtk.CheckButton(label="Skip required AUR packages and accept reduced functionality", active=args.skip_aur)
        components.append(skip)
        wall = Gtk.Entry(placeholder_text="/path/to/local/image", text=args.wallpaper or "")
        lock = Gtk.Entry(placeholder_text="/path/to/local/image", text=args.lock_wallpaper or "")
        label(components, "Desktop wallpaper (optional local image)")
        components.append(wall)
        label(components, "Lock screen wallpaper (optional local image)")
        components.append(lock)
        label(components, "Leave both paths empty for the blank defaults.")
        replace = Gtk.CheckButton(label="Allow replacement of conflicting files after backing them up",
                                  active=args.replace_existing)
        options_body.append(replace)

        review = page("review", "Backup and installation review")
        label(review, "Existing files changed by the operation are backed up automatically. From a TTY, use ./restore.sh or ./install.sh --list-backups.")
        review_buffer = text_view(review)
        review_actions = Gtk.Box(spacing=8)
        review.append(review_actions)
        back = button(review_actions, "Back", lambda *_: show("options"))
        apply = Gtk.Button(label="Apply reviewed operation", sensitive=False)
        apply.add_css_class("suggested-action")
        review_actions.append(apply)

        progress = page("progress", "Installation progress")
        stage = label(progress, "Preparing the operation…")
        log_buffer = text_view(progress)
        progress_actions = Gtk.Box(spacing=8)
        progress.append(progress_actions)
        retry = button(progress_actions, "Review again", lambda *_: start_review(), False)
        retry.set_visible(False)
        close = button(progress_actions, "Close", lambda *_: win.close())
        close.set_sensitive(False)
        copy_start = button(progress_actions, "Copy startup command",
                            lambda *_: win.get_clipboard().set(
                                GObject.Value(str, "~/.local/bin/start-cerelac-hyprland")))
        copy_start.set_visible(False)

        def lock_window():
            return state["busy"]

        win.connect("close-request", lambda *_: lock_window())

        def select_options():
            selected = list(MODES)[mode.get_selected()]
            components.set_visible(selected in ("fresh", "migrate", "update", "repair"))
            show("options")

        def start_review():
            args.mode = list(MODES)[mode.get_selected()]
            args.optional = [name for name, item in flags.items() if item.get_active()]
            args.no_preserve = not preserve.get_active()
            args.skip_aur = skip.get_active()
            args.replace_existing = replace.get_active()
            args.wallpaper = wall.get_text().strip() or None
            args.lock_wallpaper = lock.get_text().strip() or None
            args.yes = True
            state.update(busy=True, review=None)
            apply.set_sensitive(False)
            back.set_sensitive(False)
            review_buffer.set_text("Reading the system and building the plan…")
            show("review")

            def reviewed(value, error):
                state["busy"] = False
                back.set_sensitive(True)
                if error:
                    review_buffer.set_text(error)
                    return
                plan, state["review"], summary = value
                review_buffer.set_text(summary)
                apply.set_sensitive(not (plan["blockers"] or args.dry_run))

            def review_worker():
                try:
                    value = prepare_review(args, env, manifest, journal)
                except Exception as error:
                    GLib.idle_add(reviewed, None, str(error))
                else:
                    GLib.idle_add(reviewed, value, None)

            Thread(target=review_worker, daemon=True).start()

        def append_log(line):
            log_buffer.insert(log_buffer.get_end_iter(), line + "\n")
            if line.startswith(("Backup saved", "Synchronizing", "Building", "Installing", "Validating",
                                "Deploying", "Deployed", "Required packages")):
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
                copy_start.set_visible(plan["mode"] in ("fresh", "migrate", "update", "repair"))

        def run_review(*_):
            state["busy"] = True
            close.set_sensitive(False)
            retry.set_visible(False)
            log_buffer.set_text("")
            stage.set_text("Preparing the operation…")
            show("progress")

            def apply_worker():
                try:
                    plan = apply_review(args, env, manifest, journal, state["review"],
                                        lambda line: GLib.idle_add(append_log, line))
                except Exception as error:
                    GLib.idle_add(finished, None, str(error))
                else:
                    GLib.idle_add(finished, plan, None)

            Thread(target=apply_worker, daemon=True).start()

        button(welcome, "Start installation", lambda *_: show("mode"), True)
        button(mode_page, "Continue", lambda *_: select_options(), True)
        button(mode_page, "Back", lambda *_: show("welcome"))
        button(options, "Review operation", lambda *_: start_review(), True)
        button(options, "Back", lambda *_: show("mode"))
        apply.connect("clicked", run_review)
        win.present()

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
