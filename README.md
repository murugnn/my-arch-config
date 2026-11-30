# cerelac-rice

A Hyprland desktop customization project maintained by [murugnn](https://github.com/murugnn). It provides a Quickshell settings application, a Nothing-inspired shell, live Hyprland shortcut inspection, and a reversible Arch installer.

The Classic migration profile uses the existing session and its providers. Fresh installs use portable defaults with the audited window geometry and animation preset. Classic is a provisional profile name.

## Installation

From this repository on Arch, run the installer as your regular user.

```sh
./install.sh --dry-run
./install.sh
```

The default mode detects the presence of an existing Hyprland configuration. Use `--fresh` or `--minimal` on a clean Arch installation, `--migrate` to require an existing installation, and `--yes` to approve the printed plan unattended. The installer uses Pacman to install missing dependencies and requests privilege through sudo for the package transaction. The package transaction performs a full Arch upgrade when dependencies are missing.

Use `./install.sh --help` for all modes. `--with waybar swaync qt6ct` adds selected optional Arch packages. `--with wallust` offers wallpaper color generation. The AUR option uses an existing yay or paru installation and retains its review prompts.

## Settings

Use **Super+Shift+E** on a portable installation or the supported KoolDots configuration. Other configurations can open **cerelac-rice Settings** from the application menu. The original KoolDots settings menu is available under **Advanced** and as a fallback if the new application fails to start.

- **Style** switches between Classic and Nothing on portable installs. Use **Custom** to mix providers. On a migrated desktop, select Classic for the bar and notifications to retain the installed services.
- **Keybindings** reads the live compositor. The editor stores project shortcuts as configuration overlays and supports physical recording where the compositor grants shortcut inhibition. The source editors in the KoolDots adapter provide access to inherited Lua bindings.
- **Themes** changes project colors per style. The launcher page previews the bundled JaKooLit Rofi themes. Select the Rofi launcher provider in a Custom preset to use its selected theme.
- **Backups and recovery** supports settings undo and redo and JSON import and export. Applying imported preferences also applies any commands embedded in the shortcut definitions.

## Update and recover

```sh
./update.sh
./install.sh --repair
./restore.sh
./uninstall.sh
```

Run recovery as the installing user from any terminal, including a TTY. `restore.sh` rolls back an interrupted transaction when there is a journal. Otherwise it offers to restore the pre-install files, the same operation as uninstall. The original files and package inventory are in the installation manifest under `${XDG_STATE_HOME:-~/.local/state}/cerelac-rice/`. Configuration rollback retains preferences and installed packages. Preserve this private state directory for recovery.

## Verify preservation

Capture the live baseline from the session before migration, and capture it again after the first reload or login.

```sh
python3 -m backend.audit capture /tmp/cerelac-before.json
python3 -m backend.audit capture /tmp/cerelac-after.json
python3 -m backend.audit compare /tmp/cerelac-before.json /tmp/cerelac-after.json
```

Capture files use private permissions and contain local paths, service state and hardware details. Keep them outside Git.

See [architecture and audit findings](docs/architecture.md), [upstream credits](CREDITS.md), and [validation and release status](docs/verification.md).
