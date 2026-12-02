# cerelac-rice

The Arch Linux Hyprland desktop maintained by [murugnn](https://github.com/murugnn), packaged from the configuration on the physical workstation. It includes the KoolDots Lua files, the installed Glyph panels, the original KoolDots customization menu, and the captured Waybar, Rofi, SwayNC, GTK, Qt, terminal, lock, and power configurations.

## Install

Use a regular user on an up-to-date Arch Linux system with internet access and administrative access for packages. Keep the complete checkout available, including for TTY recovery.

```bash
./install.sh                    # Open the terminal checklist
./install.sh --gui              # Open the GTK4 checklist from a graphical session
./install.sh --fresh --dry-run  # Preview a fresh install
./install.sh --fresh            # Install the full workstation and reboot when ready
```

The installer uses Whiptail in the current terminal, as JaKooLit’s Arch installer does. Use the arrow keys to move, Space to toggle options, and Tab to reach OK or Cancel. After the checklist, review the package, file, and backup plan and confirm before applying it. `--yes` uses the supplied flags and approves the plan without prompting. Conflicting files still need explicit approval through the prompt or `--replace-existing`. [JaKooLit Arch installer](https://github.com/JaKooLit/Arch-Hyprland/blob/main/install.sh)

The GTK4 checklist uses the same package plan, configuration validation, backups, and recovery as Whiptail. Use `--tui` from a terminal. Named backup and recovery commands are available from the terminal.

Fresh installs and migrations include the workstation apps and set up the Nothing SDDM login with Hyprland selected and Zsh as the login shell. After the reviewed installation succeeds, the system reboots to the login screen. Sign in with your existing Arch user.

The full install restores the captured Arch, AUR, npm, and Python package sets. The [source package inventory](packages/source-inventory.tsv) records the laptop’s dependencies and installed versions. The target keeps its own boot and graphics setup.

Use `--desktop-only` to skip the additional workstation packages, `--no-reboot` to finish without rebooting, or `--no-login` to keep the target machine’s existing login setup. The TTY launcher is also available.

```bash
~/.local/bin/start-cerelac-hyprland
```

The helper uses Arch's `start-hyprland`. The installer keeps the target machine’s bootloader and network profiles.

- `Super+Shift+E` opens the original KoolDots customization menu, including `Visual Search Settings`.
- `Super+Shift+K` lists shortcuts from the Lua-generated binding cache.
- The running cat and `Super+H` open the same searchable shortcut card. The saved Waybar fallback has a cat button in its left panel.
- `Super+V` opens Clipboard. `Super+Alt+E` opens Charms for emoji, kaomoji, and symbols.
- `Super+Shift+X` launches **Visual Search** (`~/.local/bin/cerelac-circle-to-search`).

### Visual Search

Press `Super+Shift+X`, drag a rectangle in Glyph's screenshot selector, then press `Enter`. Your default browser submits the crop directly to Google Lens as soon as the tab opens. Press `Esc` to cancel. If Glyph is unavailable, release the rectangle in the system region selector to start the search.

- The Glyph toolbar can extract text locally with Tesseract, search or translate that text, copy the image, or save it as a PNG.
- Visual Search sends only the crop directly to Google. The frozen frame is deleted before the browser opens. The private crop and form expire after 60 seconds by default.
- If the upload form cannot open, Visual Search copies the crop and opens Google Images for manual upload. Google can change its Lens upload endpoint or challenge a browser session.
- Open **Visual Search Settings** in `Super+Shift+E` to configure the toolbar, providers, OCR and translation languages, save directory, browser behavior, and retention. Install the matching `tesseract-data-<lang>` Arch package for additional OCR languages. If you preserve your own keybindings on migration, the launcher is available at `~/.local/bin/cerelac-circle-to-search`.

The captured active desktop and lock wallpaper (`9thcm3X1.png`) is bundled and applied automatically on fresh installs, alongside the live Glyph, GTK2/GTK3/GTK4/Qt, and Oh My Zsh (`fino` theme + `pokemon-colorscripts` + `yay`) setup. Place additional images in `~/Pictures/wallpapers`, or import custom images during installation.

```bash
./install.sh --fresh --wallpaper ~/Pictures/wallpapers/desktop.png --lock-wallpaper ~/Pictures/wallpapers/lock.png
./install.sh --fresh --desktop-only --no-reboot
```

See [dependency and hardware notes](docs/dependencies.md) for required Arch and AUR packages, optional components, and system services.

## Migrate, maintain or recover

```bash
./install.sh --migrate --dry-run
./install.sh --migrate --replace-existing --no-preserve
./update.sh
./install.sh --repair
./install.sh --backup
./install.sh --list-backups
./restore.sh
./install.sh --restore-backup BACKUP_ID
./uninstall.sh
```

Migration reviews collisions and backs up affected files individually. Compatible KoolDots monitor, input, shortcut, and other personal overrides are preserved by default. The command above uses the captured defaults for an exact desktop migration. The portable capture includes application packages and desktop settings. Bring private wallpapers, app profiles, credentials, and documents from your own backup.

Backups, the manifest, transaction journal, and `installation.log` live under `~/.local/state/cerelac-rice`. `./restore.sh` recovers an interrupted transaction first, then uses the previous successful operation's checkpoint when there is no pending journal. `--restore-backup` applies a checkpoint by ID. Uninstall restores original managed files and removes files introduced by the installer. All recovery commands operate on managed files and leave system packages at their current versions.

See the [configuration parity and verification report](docs/verification.md), [installer design](docs/architecture.md), [credits](CREDITS.md), and [license](LICENSE).
