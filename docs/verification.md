# Personal configuration extraction

The source is the maintainer’s running Arch workstation. Git tag `checkpoint-before-personal-extraction-fe14b52` records the original starting point. Tag `checkpoint-before-live-config-sync-9a23bff` records the checkout before the latest sync. Private audits and raw workstation data stay on the workstation.

## Retained desktop

| Area | Retained configuration |
| --- | --- |
| KoolDots | The split Lua entry point, original module order, current ML4W Dynamic animation override, monitor profiles, window and workspace rules, submaps, Rofi customization menu and generated keybinding viewer |
| Glyph | Launcher, bar, shortcut card, notifications, quick panel, preferences, lock screen, idle integration, overview, power menu, Clipboard, Charms, screenshot selector and Visual Search |
| Waybar fallback | The saved `BOT-&-Left-SouthWest` layout and its shortcut-card button, `Nothing.css`, shared module files, Wallust palette and the original Glyph/Waybar switcher |
| Appearance | The active Hyprland and global Rofi menus, the Nothing SwayNC and Wlogout profiles, Kitty’s Monokai Classic and Wallust paths, and both active Flat Remix GTK variants |
| Ghostty and Kvantum | Ghostty uses Nothing. Kvantum uses Catppuccin Mocha Blue. |
| Login and shell | The workstation’s Nothing SDDM theme and on-screen keyboard, Hyprland selected at the login screen, licensed fonts, and the Oh My Zsh setup |
| Services and dependencies | Audio and Bluetooth integration, network tray, wallpaper and palette generation, local wallpaper selection, TLP profiles, drive automount, recording, external brightness and the Clash Verge Rev client |

## Approved differences

- Removed the earlier Cerelac settings app and its **Super+Shift+C** shortcut. The searchable shortcut card reads directly from the running Hyprland session.
- Removed alternate Waybar layouts and styles, alternate Rofi, Wlogout and Kitty choices, and alternate animation presets. The Starship library and its menu entry were removed because the workstation’s terminal starts with Oh My Zsh and has no saved Starship selection.
- Removed the unused top-level Quickshell component copies. Glyph and both shortcut-driven overview configurations have their own entry points and component trees. The Wallust target for the shared Quickshell palette remains available. Removed the legacy capture helper superseded by Glyph Visual Search.
- The latest sync retired unused Wlogout, SwayNC, Ghostty and Kvantum presets, old Rofi fragments, the inactive dock, and superseded Hyprlock configurations. The retained lock fallback uses the single generic Hyprlock config. The installer safeguards edited managed files and locally selected alternatives.
- Blank wallpaper defaults and local image import keep the desktop and lock screen installable wherever the user clones the repository. User media, clipboard history, VPN profiles and credentials belong to the local session. Assets use portable relative links.
- Glyph and the selected Waybar layout now include the changes verified on the source laptop. The installer records the local checkout path for the About panel's update and login controls. Rofi retains the active menu styles.
- GTK4 is available with `./install.sh --gui`. Whiptail remains the default. An update backs up retired managed entries through the existing transaction. An edited library or locally selected alternative can retain its collection, and migration can preserve compatible personal overrides.

## Measured changes

Sizes are the sum of tracked file and symlink contents. Private audit data, Git history, VM disks and package caches are outside the measurement.

| Metric | Before | After |
| --- | ---: | ---: |
| Tracked entries | 2,237 | 1,433 |
| Checkout content | 55.8 MiB | 22.2 MiB |
| Configuration entries | 1,397 | 592 |
| Entries under `assets/` | 793 | 794 |
| Script entries | 175 | 174 |
| Bundled GTK theme variants | 2 | 2 |
| Waybar layouts | 92 | 1 |
| Waybar style files | 113 | 1 |
| Rofi theme files | 24 | 1 |
| Wlogout theme directories | 8 | 1 |
| SwayNC theme directories | 2 | 1 |
| Animation presets | 22 | 1 |
| Kitty theme files across both lookup paths | 343 | 4 |
| Required official packages | 105 | 109 |
| Required AUR packages | 8 | 10 |
| Optional packages | 13 | 2 |

Relative to the original checkpoint, 808 entries were removed. Of those, 204 count as duplicates when each byte-identical group retains one representative for counting purposes. The latest sync removed 49 tracked files.

## Verification

- The Lua entry point passed Hyprland’s headless verifier. The source comparison identified no new omissions outside the approved prune list. The packaged Waybar, Rofi and GTK selectors use valid relative links.
- All 34 local tests cover the current installer, recovery, and Visual Search. The latest sync also passed Bash, Zsh, Lua, and Qt 6 parsing checks and a fresh terminal dry run.
- Tests cover review and cancellation, fresh deployment, migration, preserved local theme selections, repeat update, repair, backup, restore, uninstall and interruption recovery. GTK4 planning and apply callbacks use the same tested backend. The optional SDDM payload was tested for keyboard and font deployment and restoration.
- A previous serial-only QEMU run passed fresh install, migration, recovery, and uninstall using `--skip-aur`. The restored [JaKooLit fixture](https://github.com/JaKooLit/Hyprland-Dots/tree/c093e836764d62346390ba307c9163ca11d0229b/config/hypr) matched its original entry point byte for byte.
- For the latest sync, all 109 official package names resolved in the local Arch package databases. The AUR API resolved all ten required AUR names. The fresh payload smoke test opened Clipboard, Charms, and the shortcut card from the installed Waybar fallback entry.
- A VirtualBox migration using the desktop package subset completed and rebooted to the Nothing login screen. The guest TTY reported `config ok` for the deployed Hyprland Lua entry point with the VirtualBox Mesa setting. The post-login desktop is outside the terminal test.

Run `python3 -m backend.parity` on the source workstation to compare file contents, modes and selectors. Keep the raw report private when it contains workstation paths. See the [installation and recovery commands](../README.md).
