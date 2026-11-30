# Architecture and live desktop audit

## Configuration and ownership

| Layer | Location | Responsibilities |
| --- | --- | --- |
| Installation | `installer/main.py`, `packages/` | XDG plans, preflight, reviewed Pacman and AUR operations, staged Lua verification, deployment and recovery. |
| Transactions | `backend/transaction.py` | Locked callers, durable journals, atomic replacement, ownership and mode preservation, recovery and stale-file detection. |
| Configuration | `backend/preferences.py`, `backend/hypr.py` | Typed preferences, Lua and Hyprlang overrides, live reload, settings history and profile-specific theme selection. |
| Styles | `backend/styles.py`, `config/quickshell/DesktopShell.qml` | Provider composition, Quickshell IPC and health checks. Existing notification and bar owners keep control during migration. |
| Settings | `config/quickshell/SettingsWindow.qml`, `backend/cli.py` | Asynchronous operations, navigation, theme preview, desktop tools and legacy settings adapters. |
| Keybindings | `backend/bindings.py`, `config/quickshell/ShortcutEditor.qml` | Live inspection, normalization, submap and flag awareness, project shortcut persistence and conflict checks. |
| Wallpaper and themes | `backend/wallpaper.py`, `backend/rofi.py`, `themes/` | Active daemon detection, per-output wallpaper history, optional Wallust generation and upstream launcher themes. |
| Baseline audit | `backend/audit.py` | Private read-only collection and comparison of the live session. |

The installer deploys application code under `$XDG_DATA_HOME/cerelac-rice`. Preferences and generated configuration live under `$XDG_CONFIG_HOME/cerelac-rice`. Recovery journals and history live under `$XDG_STATE_HOME/cerelac-rice`. Generated Rofi themes use the XDG cache.

Migration adds a marked loader to the default Hyprland entrypoint. The installed KoolDots variant has one identifiable **Super+Shift+E** registration. The migration adapter changes its command in place and preserves its flags, description, position and original recovery command. The installer keeps the pre-migration bytes. A generic adapter leaves an unknown shortcut owner in charge and exposes the settings window through its desktop entry.

## Audited baseline

A private live capture on November 30, 2026 recorded Hyprland 0.57.2, Quickshell 0.3.2, 205 bindings and an empty compositor configuration error list. The runtime uses Lua, awww, a customized Quickshell Glyph shell, a user-managed Hypridle service and PipeWire. The Glyph shell already owns the notification D-Bus name. Waybar and SwayNC are masked. Hardware and local paths remain in the private capture.

The active compositor reports the dwindle layout, border width 3, gaps 2 and 6, rounding 17, opacity 1.0 and 0.95, and blur and shadows enabled. The checked-in animation definitions preserve the installed window, layer, workspace and fade curves. The private audit includes monitor positions, scaling, input devices, services and file fingerprints.

## Quick Settings inventory

The menu behind **Super+Shift+E** offered four categories and repeated shortcuts in its main menu. The adapter resolves each destination separately.

| Installed category | Operations carried into settings |
| --- | --- |
| User Settings | User app defaults, environment, keybindings, startup, window and layer rules, settings, decorations, animations, laptop input, monitors and Hyprview layout. |
| System Settings | Default shortcut, startup, window rule, layer rule and settings source editors. |
| Toggle Options | Waybar weather units and clock format, and game mode. |
| Misc | Starship, SDDM wallpaper, Kitty and Ghostty themes, Wlogout theme and wallpaper, SwayNC theme, monitor arrangement and presets, GTK and Qt 5/6 controls, Hyprlock wallpaper, animation presets, Rofi themes, keybinding search and five rainbow-border modes. |

The original scripts remain responsible for their submenu behavior and prerequisites. For example, monitor arrangement invokes the installed nwg-displays handoff and profile importer, and the rainbow controls retain installed scripts and refresh behavior. The settings window identifies unavailable legacy commands and puts the original menu in Advanced.

## Comparison

The baseline compares normalized live bindings, animation definitions, key appearance options, connected monitor settings, layer namespaces, selected service states and compositor errors. Hyprland exposes internal IDs for Lua dispatchers. The comparison matches the public structure and stable dispatcher identity and omits process-local numeric IDs and Lua callback addresses. The audit establishes the starting conditions. End-to-end equivalence on the original laptop requires a real migration and a second capture.
