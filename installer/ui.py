"""Interactive Gum terminal UI with ANSI fallback for cerelac-rice installer."""
import shutil
import subprocess
import sys

RED = "\033[38;2;215;25;33m"
TEAL = "\033[38;2;155;214;204m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


def has_gum():
    return bool(shutil.which("gum")) and sys.stdin.isatty() and sys.stdout.isatty()


def banner(subtitle="Arch Linux · Hyprland · KoolDots + Nothing Glyph"):
    if has_gum():
        subprocess.run(
            ["gum", "style", "--border", "rounded", "--border-foreground", "212",
             "--padding", "1 2", "--margin", "1 0", f"cerelac-rice\n{subtitle}"],
            check=False,
        )
    else:
        print(f"\n{BOLD}{TEAL}cerelac-rice{RESET}  {DIM}│  {subtitle}{RESET}\n")


def note(text):
    print(f"  {DIM}{text}{RESET}")


def heading(text):
    print(f"\n{BOLD}{text}{RESET}")


def choose(prompt, options, default=None):
    if not sys.stdin.isatty():
        return default or options[0]
    if has_gum():
        args = ["gum", "choose", "--header", prompt]
        if default and default in options:
            args += ["--selected", default]
        res = subprocess.run([*args, *options], text=True, capture_output=True)
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    heading(prompt)
    for idx, opt in enumerate(options, 1):
        mark = "*" if opt == default else " "
        print(f"  [{idx}] {mark} {opt}")
    while True:
        raw = input(f"Choose [1-{len(options)}] (default {default or options[0]}): ").strip()
        if not raw:
            return default or options[0]
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        if raw in options:
            return raw


def confirm(prompt, default=False):
    if not sys.stdin.isatty():
        return default
    if has_gum():
        flag = "--default=yes" if default else "--default=no"
        res = subprocess.run(["gum", "confirm", flag, prompt])
        return res.returncode == 0
    suffix = "[Y/n]" if default else "[y/N]"
    reply = input(f"{prompt} {suffix} ").strip().lower()
    if not reply:
        return default
    return reply in {"y", "yes"}
