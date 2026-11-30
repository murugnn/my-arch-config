# cerelac-rice

The Arch Linux Hyprland desktop maintained by [murugnn](https://github.com/murugnn), packaged from the configuration on the physical workstation. It includes the KoolDots Lua files, the installed Glyph panels, the original KoolDots customization menu, and the captured Waybar, Rofi, SwayNC, GTK, Qt, terminal, lock, and power configurations.

## Install

Use a regular user on an up-to-date Arch Linux system with internet access and administrative access for packages. Keep the complete checkout available, including for TTY recovery.

```bash
./install.sh                           # Graphical installer when GTK4 and a display are available
./install.sh --gui                     # Open GTK4 explicitly
./install.sh --tui --fresh --dry-run   # Inspect a fresh TTY installation
./install.sh --tui --fresh
```

With no display, `./install.sh` opens the terminal installer. Both interfaces review the same package, file, and recovery plan. `--yes` skips interactive confirmation after plan construction. Migration still requires `--replace-existing` when conflicting files are listed.

The graphical installer opens with a checklist based on JaKooLit’s Arch installer flow. Use the arrow keys to move through optional components, Space to toggle them, and Review to see the actual installation plan. [JaKooLit Arch installer](https://github.com/JaKooLit/Arch-Hyprland/blob/main/install.sh)

Start Hyprland from a local TTY.

```bash
~/.local/bin/start-cerelac-hyprland
```

The helper uses Arch's `start-hyprland`. If you choose the optional SDDM package, enable the login manager separately when you want it and select Hyprland on its login screen. The installer retains the machine's graphics drivers and network configuration.

To use the captured prompt as your login shell, select Zsh with `chsh -s /usr/bin/zsh` before your next login.

- `Super+Shift+E` opens the original KoolDots customization menu.
- `Super+Shift+K` lists shortcuts from the Lua-generated binding cache.
- The desktop and lock screen start with blank wallpaper backgrounds. Place images in the `wallpapers` directory under your XDG Pictures directory, or import your own images during installation.

```bash
./install.sh --tui --fresh --wallpaper ~/Pictures/wallpapers/desktop.png --lock-wallpaper ~/Pictures/wallpapers/lock.png
./install.sh --tui --fresh --with blueman sddm
```

See [dependency and hardware notes](docs/dependencies.md) for required Arch and AUR packages, optional components, and system services.

## Migrate, maintain or recover

```bash
./install.sh --tui --migrate --dry-run
./install.sh --tui --migrate --replace-existing
./update.sh --tui
./install.sh --tui --repair
./install.sh --tui --backup
./install.sh --tui --list-backups
./restore.sh --tui
./install.sh --tui --restore-backup BACKUP_ID
./uninstall.sh --tui
```

Migration reviews collisions and backs up affected files individually. Compatible KoolDots monitor, input, shortcut, and other personal overrides are preserved by default. Use `--no-preserve` when you want the captured defaults on a migration. For other Hyprland configurations, review the backup and transfer hardware or personal settings to the KoolDots Lua modules after installation.

Backups, the manifest, transaction journal, and `installation.log` live under `~/.local/state/cerelac-rice`. `./restore.sh` recovers an interrupted transaction first, then uses the previous successful operation's checkpoint when there is no pending journal. `--restore-backup` applies a checkpoint by ID. Uninstall restores original managed files and removes files introduced by the installer. All recovery commands operate on managed files and leave system packages at their current versions.

See the [configuration parity and verification report](docs/verification.md), [installer design](docs/architecture.md), [credits](CREDITS.md), and [license](LICENSE).
