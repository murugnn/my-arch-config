# cerelac-rice

The Arch Linux Hyprland desktop maintained by [murugnn](https://github.com/murugnn), packaged from the configuration on the physical workstation. It includes the KoolDots Lua files, the installed Glyph panels, the original KoolDots customization menu, and the captured Waybar, Rofi, SwayNC, GTK, Qt, terminal, lock, and power configurations.

## Install

Use a regular user on an up-to-date Arch Linux system with internet access and administrative access for packages. Keep the complete checkout available, including for TTY recovery.

```bash
./install.sh                    # Open the terminal checklist
./install.sh --fresh --dry-run  # Preview a fresh install
./install.sh --fresh
```

The installer uses Whiptail in the current terminal, as JaKooLit’s Arch installer does. Use the arrow keys to move, Space to toggle options, and Tab to reach OK or Cancel. After the checklist, review the package, file, and backup plan and confirm before applying it. `--yes` uses the supplied flags and approves the plan without prompting. Conflicting files still need explicit approval through the prompt or `--replace-existing`. [JaKooLit Arch installer](https://github.com/JaKooLit/Arch-Hyprland/blob/main/install.sh)

Start Hyprland from a local TTY.

```bash
~/.local/bin/start-cerelac-hyprland
```

The helper uses Arch's `start-hyprland`. If you choose the optional SDDM package, enable the login manager separately when you want it and select Hyprland on its login screen. The installer retains the machine's graphics drivers and network configuration.

To use the captured prompt as your login shell, select Zsh with `chsh -s /usr/bin/zsh` before your next login.

- `Super+Shift+E` opens the original KoolDots customization menu (including `Circle to Search Settings`).
- `Super+Shift+K` lists shortcuts from the Lua-generated binding cache.
- `Super+Shift+X` launches **Cerelac Circle to Search** (`~/.local/bin/cerelac-circle-to-search`).

### Cerelac Circle to Search

Press `Super+Shift+X` to freeze the current screens in a native Quickshell Wayland layer-shell overlay and draw a **Circle**, **Lasso** (freehand), or **Rectangle** selection (use `Tab` or `1`/`2`/`3` to switch modes, drag edges/corners or interior to adjust, right-click to clear, `Enter` to confirm, `Esc` to cancel, or hold `Shift` while selecting to keep the action toolbar open).

- **Actions**: Visual search (`Search`), local Tesseract OCR (`Text`), URL-encoded web query (`Web`), Google Translate (`Translate`), clipboard copy (`Copy`), PNG save (`Save`), and `Cancel`.
- **Google Lens & Fallback**: Only the cropped region is prepared for search—full desktop screenshots are never uploaded, and third-party image hosts are never used. Visual search submits directly through your default browser (`xdg-open`) via a temporary local form; if Lens upload is unavailable or unreachable, the cropped image is copied to your clipboard and the provider page is opened for manual upload.
- **Privacy & Cleanup**: Captures run inside a private `0700` directory under `$XDG_RUNTIME_DIR/cerelac-circle-to-search` with no persistent OCR/image logging and automatic cleanup on cancel or completion.
- **Configuration**: Open `Super+Shift+E` -> `Circle to Search Settings` (or `~/.config/hypr/scripts/CircleToSearchSettings.sh`) to configure selection mode, auto-search, toolbar visibility, search providers, OCR/translation languages, Wallust/custom accent outline, dim level, animation speed, save directory, browser behavior, and retention. Additional OCR languages require installing the matching `tesseract-data-<lang>` Arch package.
- The desktop and lock screen start with blank wallpaper backgrounds. Place images in the `wallpapers` directory under your XDG Pictures directory, or import your own images during installation.

```bash
./install.sh --fresh --wallpaper ~/Pictures/wallpapers/desktop.png --lock-wallpaper ~/Pictures/wallpapers/lock.png
./install.sh --fresh --with blueman sddm
```

See [dependency and hardware notes](docs/dependencies.md) for required Arch and AUR packages, optional components, and system services.

## Migrate, maintain or recover

```bash
./install.sh --migrate --dry-run
./install.sh --migrate --replace-existing
./update.sh
./install.sh --repair
./install.sh --backup
./install.sh --list-backups
./restore.sh
./install.sh --restore-backup BACKUP_ID
./uninstall.sh
```

Migration reviews collisions and backs up affected files individually. Compatible KoolDots monitor, input, shortcut, and other personal overrides are preserved by default. Use `--no-preserve` when you want the captured defaults on a migration. For other Hyprland configurations, review the backup and transfer hardware or personal settings to the KoolDots Lua modules after installation.

Backups, the manifest, transaction journal, and `installation.log` live under `~/.local/state/cerelac-rice`. `./restore.sh` recovers an interrupted transaction first, then uses the previous successful operation's checkpoint when there is no pending journal. `--restore-backup` applies a checkpoint by ID. Uninstall restores original managed files and removes files introduced by the installer. All recovery commands operate on managed files and leave system packages at their current versions.

See the [configuration parity and verification report](docs/verification.md), [installer design](docs/architecture.md), [credits](CREDITS.md), and [license](LICENSE).
