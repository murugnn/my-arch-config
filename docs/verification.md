# Configuration parity and verification

The source was the maintainer's running Arch workstation with Hyprland 0.57.2. The audit read the live compositor, systemd user state, configuration trees, selected links, package inventories and named appearance settings. Private audit output is stored outside this repository.

## Captured state

- Hyprland keeps the Lua entry point and its original module order. The animation presets, curves, runtime split overrides, window rules, layouts, submaps and user startup scripts are included.
- The running Glyph launcher, bar and notifications, and the overview, workspace, idle and lock configuration are captured. The user service state masks Waybar and SwayNC as on the workstation. Their layouts and themes remain in the payload for switching providers.
- The Waybar links resolve to `configs/BOT-&-Left-SouthWest` and `style/Nothing.css`. The Hyprland Rofi link resolves to `themes/nothing.rasi`. The separate global Rofi configuration still selects the sidebar theme.
- GTK keeps Dark in the GNOME interface preferences and Light in the GTK settings file and GTK4 stylesheet links, matching the workstation's existing split. Qt uses Kvantum Catppuccin Mocha Blue. The cursor is Bibata Modern Ice, icons are Flat Remix Blue Dark, and the captured Glyph palette is Rose Pine.
- The Qt configuration retains its Tokyonight-Dark icon preference. That named icon theme was absent on the workstation, so the installed icon stack supplies its usual fallback.
- The headless Hyprland verifier generated a 206-line shortcut cache. The live cache had 207 lines. The only line removed was `Super+Shift+C`, the experimental settings shortcut. The original `Super+Shift+E` menu, the `Super+Shift+K` keybinding viewer and the VirtualBox submap shortcuts are present.

## Intentional differences

| Area | Difference |
| --- | --- |
| Private images and transient state | The desktop and lock wallpaper source files, generated wallpaper copies, wallpaper links, location caches and personal paths are excluded. The default is blank. Existing palette files are retained. The Glyph unread counter is reset. |
| Portability | Rofi, Waybar and GTK4 selectors use relative links. The three active lock screen configurations refer to the local image using `$HOME`. The installer maps the captured `eDP-1` rule to an available connector when needed, using the original wildcard or explicit Virtual-1 mode as applicable. Existing compatible monitor overrides take precedence during migration. |
| Empty wallpaper library | The original wallpaper selectors and random actions handle an empty library. The customization menu's Bash shebang is first and the GIF preview expansion is explicit. |
| Host-only and archival files | Local backup trees, the first-start marker, generated caches, GTK bookmarks, and GTK theme files solely for Cinnamon are excluded. The original customization menu and operational options remain in the payload. |
| Licenses and personal settings | Unlicensed wallpaper images and fonts with unverified redistribution rights are excluded. The Zsh file keeps the desktop prompt and aliases, omits local toolchain setup and supports the system Oh My Zsh installation. MIME associations for the captured browser, editor and file manager are included. |
| Earlier repository work | Removed the added settings app, separate style profiles, generated template desktop, duplicate settings shortcut, and unused top-level GRUB and application copies. Prior Git history was retained. |

Generate another source comparison from the workstation with `python3 -m backend.parity`. The report includes checksums and modes for regular files, link targets, active selectors, Lua module references and menu paths. Store output privately when it includes paths specific to the workstation.

The comparison found 2,058 identical entries and 15 documented adaptations in the selected trees. All 139 Quickshell files matched. The 74 excluded Flat Remix entries belong to Cinnamon. Every examined Lua import and referenced Hyprland script resolved.

## Verification

The following checks use a TTY, headless validator, or programmatic callbacks.

| Check | Result |
| --- | --- |
| Installer arguments and dry runs | Fresh previews build the package and file plan in an empty home without creating configuration or installation state. |
| Terminal checklist | A pseudoterminal test selected an optional package with Space in Whiptail, verified it in the plan, and declined confirmation in an empty test home. |
| Shell, Python, Lua and configuration | Installer ShellCheck, Bash and Zsh syntax checks, Python compilation, Lua compilation, Hyprland's configuration verifier and generated cache, Rofi's theme validator, executable permissions and symlink closure checks passed. |
| Captured source lint | The captured shell and QML code retains upstream diagnostics such as word splitting, unqualified references and custom or context-dependent imports. Shell syntax passed. The QML check was static. |
| Original customization menu | A command-stub test captured the output of the original menu script and its Misc submenu without opening Rofi. Both included the expected options. |
| Unit and integration | Backend tests cover checklist review and cancellation, package resolution, helper bootstrap commands, fresh and repeated deployment, KoolDots and generic migration, preservation, repair, backup, restore, uninstall, interruption recovery and state detection. |
| Isolated Arch deployment | A signed Arch bootstrap installed the official dependencies and bootstrapped yay-bin. The full TTY install finished with all eight required AUR packages and wrote the validated installation manifest. The disposable test disabled package debug and strip processing to expedite the Flat Remix icon build. |
| Recovery and maintenance on Arch | A separate empty test home passed fresh configuration deployment with `--skip-aur`, repeated update, repair, backup, restore and uninstall. A cancelled package operation recovered its file journal. |
| JaKooLit migration on Arch | Migrated the pinned `c093e836764d62346390ba307c9163ca11d0229b` configuration in a separate test home, then restored its original entry point byte for byte. |
| Serial boot | The Arch installation ISO booted to its login prompt in a disposable QEMU instance using only its serial console. |
| Graphical verification | Awaiting manual VirtualBox testing of desktop startup, bar, notifications, Rofi, the original menu, lock screen and animations. |

See the [installation and recovery commands](../README.md).
