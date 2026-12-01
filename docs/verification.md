# Personal configuration extraction

The source is the maintainer’s running Arch workstation. Git tag `checkpoint-before-personal-extraction-fe14b52` records the starting point. The live audit, hashes, IPC output and raw package data are kept outside the tracked files.

## Retained desktop

| Area | Retained configuration |
| --- | --- |
| KoolDots | The split Lua entry point, original module order, current ML4W Dynamic animation override, monitor profiles, window and workspace rules, submaps, Rofi customization menu and generated keybinding viewer |
| Glyph | Launcher, bar, notifications, quick panel, preferences, lock screen, idle integration, overview, power menu, clipboard, screenshot selector and Visual Search |
| Waybar fallback | The saved `BOT-&-Left-SouthWest` layout, `Nothing.css`, shared module files, Wallust palette and the original Glyph/Waybar switcher |
| Appearance | Hyprland Rofi’s `nothing.rasi`, global Rofi’s sidebar theme, the Nothing and default SwayNC and Wlogout presets, Kitty’s Monokai Classic and Wallust paths, and both active Flat Remix GTK variants |
| Ghostty and Kvantum | Ghostty defaults to Catppuccin Mocha and also bundles Nothing. Kvantum defaults to Catppuccin Mocha Blue and also bundles Catppuccin Latte Blue. |
| Login and shell | The workstation’s Nothing SDDM source and on-screen keyboard in the opt-in login helper, licensed fonts, the Oh My Zsh setup, and its Pokémon terminal greeting |
| Services and dependencies | Audio and Bluetooth integration, network tray, wallpaper and palette generation, local wallpaper selection, capture tools and the existing hardware compatibility paths |

## Approved differences

- Removed the earlier Cerelac settings app and its **Super+Shift+C** shortcut from the package. The generated keybinding viewer has 207 entries, in the same order as the live cache after excluding this one approved entry.
- Removed alternate Waybar layouts and styles, alternate Rofi, Wlogout and Kitty choices, and alternate animation presets. The Starship library and its menu entry were removed because the workstation’s terminal starts with Oh My Zsh and has no saved Starship selection.
- Removed the unused top-level Quickshell component copies. Glyph and both shortcut-driven overview configurations have their own entry points and component trees. The Wallust target for the shared Quickshell palette remains available. Removed the legacy capture helper superseded by Glyph Visual Search.
- Kept private wallpapers and media paths out of the package. Blank defaults, local image import, empty-library checks, wallpaper portability fixes, reset notification state and relative theme symlinks are deliberate. The SDDM theme uses a portable, managed name and relative font links.
- The live animation override, selected Waybar layout and stylesheet, selected Rofi file, and retained Glyph shell match by content. Palette values were refreshed from the workstation. Trailing whitespace in the generated Waybar palette was omitted. Glyph state retains the live preferences with the existing private media exceptions.
- GTK4 is available with `./install.sh --gui`. Whiptail remains the default. An update backs up retired managed entries through the existing transaction. An edited library or locally selected alternative can retain its collection, and migration can preserve compatible personal overrides.

## Measured changes

Sizes are the sum of tracked file and symlink contents. Private audit data, Git history, VM disks and package caches are outside the measurement.

| Metric | Before | After |
| --- | ---: | ---: |
| Tracked entries | 2,237 | 1,481 |
| Checkout content | 55.8 MiB | 22.9 MiB |
| Configuration entries | 1,397 | 640 |
| Entries under `assets/` | 793 | 794 |
| Script entries | 175 | 174 |
| Bundled GTK theme variants | 2 | 2 |
| Waybar layouts | 92 | 1 |
| Waybar style files | 113 | 1 |
| Rofi theme files | 24 | 1 |
| Wlogout theme directories | 8 | 2 |
| SwayNC theme directories | 2 | 2 |
| Animation presets | 22 | 1 |
| Kitty theme files across both lookup paths | 343 | 4 |
| Required official packages | 105 | 104 |
| Required AUR packages | 8 | 9 |
| Optional packages | 13 | 12 |
| Direct official package sizes | 1.21 GiB | 1.20 GiB |

The package-size estimate uses Arch package metadata for the explicit official manifests. It excludes transitive dependencies and AUR packages. The prune removed 759 entries. Of those, 201 count as duplicate instances when each byte-identical group retains one representative for counting purposes. The other 558 are retired files. Starship and Python PyQuery were dropped from the required package list. Pokémon Colorscripts moved from optional to required to match the running terminal setup, and `diffutils` supplies the `cmp` command required by the animation and monitor-profile selectors.

## Verification

- The Lua entry point passed Hyprland’s headless verifier. The source comparison identified no new omissions outside the approved prune list. The packaged Waybar, Rofi and GTK selectors use valid relative links.
- All 33 local tests passed. Bash and Lua syntax checks, the Qt 6 parser, and ShellCheck on the installation and Visual Search entry points also passed. A terminal test opened the real Whiptail review and cancelled at confirmation.
- Tests cover review and cancellation, fresh deployment, migration, preserved local theme selections, repeat update, repair, backup, restore, uninstall and interruption recovery. GTK4 planning and apply callbacks use the same tested backend. The optional SDDM payload was tested for keyboard and font deployment and restoration.
- In a serial-only QEMU guest built from a signed Arch bootstrap, the installer recovered an interrupted deployment and passed a fresh preview, fresh install, update, repair, backup, restore, and uninstall. The [pinned JaKooLit entry point and recognition script](https://github.com/JaKooLit/Hyprland-Dots/tree/c093e836764d62346390ba307c9163ca11d0229b/config/hypr) were used for a migration fixture. The restored entry point matched the original byte for byte.
- Guest installs used `--skip-aur`. The Arch repositories listed all required official packages, and AUR metadata listed all nine required AUR packages. Desktop rendering, hardware-specific behavior and the GTK4 window await manual graphical verification.

Run `python3 -m backend.parity` on the source workstation to compare file contents, modes and selectors. Keep the raw report private when it contains workstation paths. See the [installation and recovery commands](../README.md).
