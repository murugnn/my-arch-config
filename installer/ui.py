"""Whiptail checklist, plan review, and confirmation in the current terminal."""
import shutil
import subprocess
import sys
import tempfile
import textwrap

OPERATIONS = {
    "fresh": "Fresh installation",
    "migrate": "Migrate existing Hyprland configuration",
    "update": "Update cerelac-rice",
    "repair": "Repair cerelac-rice",
    "restore": "Restore previous configuration",
    "uninstall": "Uninstall cerelac-rice",
    "backup": "Back up managed configuration",
}
INSTALL_MODES = {"fresh", "migrate", "update", "repair"}
COMPONENTS = {
    "gtk4": "GTK 4 libraries",
}


class Cancelled(Exception):
    """The user closed a dialog or declined a confirmation."""


def interactive():
    return sys.stdin.isatty() and sys.stdout.isatty()


def dialog(title, *args):
    program = shutil.which("whiptail")
    if not program:
        raise RuntimeError("The terminal installer requires whiptail (Arch package libnewt).")
    result = subprocess.run(
        [program, "--backtitle", "cerelac-rice · Arch Linux Hyprland", "--title", title, *args],
        stderr=subprocess.PIPE, text=True,
    )
    if result.returncode:
        message = result.stderr.strip()
        if result.returncode in (1, 255) and not message:
            raise Cancelled
        raise RuntimeError(message or f"Whiptail exited with status {result.returncode}.")
    return result.stderr.strip()


def dimensions():
    columns, rows = shutil.get_terminal_size((80, 24))
    return min(28, rows - 2), min(88, columns - 2)


def choose_operation(options):
    height, width = dimensions()
    items = [item for mode in options for item in (mode, OPERATIONS[mode])]
    return dialog(
        "Select an operation", "--notags", "--default-item", options[0], "--menu",
        "Use the arrow keys to choose an operation.", str(height), str(width),
        str(min(len(options), max(1, height - 9))), *items,
    )


def choose_components(args, mode):
    height, width = dimensions()
    rows = [(name, label, name in args.optional) for name, label in COMPONENTS.items()]
    rows.append(("workstation", "Install additional workstation applications", not args.desktop_only))
    if mode in ("fresh", "migrate"):
        rows += [("login", "Configure the Nothing login and Hyprland session", not args.no_login),
                 ("reboot", "Reboot after the installation succeeds", not args.no_reboot)]
    if mode != "fresh":
        rows.append(("preserve", "Preserve compatible settings", not args.no_preserve))
    rows.append(("skip-aur", "Skip required AUR packages", args.skip_aur))
    items = [field for name, label, selected in rows for field in (name, label, "ON" if selected else "OFF")]
    selected = set(dialog(
        "Select installation options", "--notags", "--separate-output", "--checklist",
        "The captured desktop is included. Use Space to toggle options\nand Tab to reach OK or Cancel.",
        str(height), str(width), str(min(len(rows), max(1, height - 9))), *items,
    ).splitlines())

    args.optional = [name for name in args.optional if name not in COMPONENTS]
    args.optional.extend(name for name in COMPONENTS if name in selected)
    if mode != "fresh":
        args.no_preserve = "preserve" not in selected
    args.skip_aur = "skip-aur" in selected
    args.desktop_only = "workstation" not in selected
    if mode in ("fresh", "migrate"):
        args.no_login = "login" not in selected
        args.no_reboot = "reboot" not in selected


def review(title, lines):
    height, width = dimensions()
    wrapper = textwrap.TextWrapper(width=max(1, width - 6), break_on_hyphens=False)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix="cerelac-review-") as report:
        for line in lines:
            report.write(wrapper.fill(line) + "\n")
        report.flush()
        dialog(title, "--scrolltext", "--ok-button", "Continue", "--textbox", report.name, str(height), str(width))


def confirm(prompt):
    _, width = dimensions()
    try:
        dialog("Confirm operation", "--defaultno", "--yesno", prompt, "10", str(width))
    except Cancelled:
        return False
    return True
