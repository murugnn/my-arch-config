# Verification and release status

## Results

| Check | Result |
| --- | --- |
| Python installer and backend tests | 30 passed. The suite covers dry runs, a fresh configuration, repeat installation, migration, optional AUR handling, dependency failure, disk space, interrupted transactions, backup restoration, repair, conflicts, shortcut validation, provider rollback, and settings history. |
| Static validation | ShellCheck 0.11.0, Lua syntax, staged Hyprland 0.57.2 verification and desktop entry validation passed. Qt 6 qmllint completed with diagnostics for dynamically registered Quickshell types and properties. |
| Upstream launcher themes | Rofi read and dumped each of the 21 rendered theme files without parse errors. |
| Wallpaper palette | Wallust 3.5.2 produced a valid palette from a local test image under disposable XDG directories. |
| Original laptop audit | Two read-only captures matched across normalized bindings, animations, monitored settings, layer namespaces, selected services, and configuration errors. |
| Fresh Arch dependency installation | Passed in QEMU 11.1.3 with software emulation. The guest started from the Arch base system with a kernel, sudo and Mesa. The installer bootstrapped Python and installed Hyprland, Quickshell and the portable providers. |
| Guest installer lifecycle | Fresh install, repeat update, repair and uninstall planning passed. Actual uninstall and file restoration also passed in disposable XDG directories and the automated fixtures. |
| Graphical guest | The portable session passed panel IPC, notifications, Nothing activation, a live rounding change, binding registration, and style and binding undo/redo. The settings window also passed an isolated open and close test. |
| Qt compatibility | Arch's Quickshell 0.3.2 package was built with Qt 6.12.0. The guest initially supplied Qt 6.12.1 and emitted a mismatch crash dialog during development. The VM passed the graphical workflow again with signed Qt 6.12.0 packages. The laptop retains its existing package set. |

Run the automated checks from the repository.

```sh
python3 -m unittest discover -s tests -v
shellcheck install.sh update.sh uninstall.sh restore.sh scripts/cerelac-rice
/usr/lib/qt6/bin/qmllint -I /usr/lib/qt6/qml config/quickshell/*.qml
```

Use `python3 tests/session_smoke.py` inside a disposable **portable Classic** Wayland session to exercise the native workflow and restore the starting preferences. Use the audit procedure in the README to compare a representative migration. The GitHub Actions workflow repeats backend and static configuration checks.

## Style, theme, and workflow scope

| Area | Verified behavior and remaining work |
| --- | --- |
| Classic | Migration keeps the installed compositor configuration and providers. Portable Classic includes the audited animation preset and selected appearance values. Exact replication of hardware, startup, window rules, every binding and the installed look on another machine remains open. |
| Nothing and Custom | Portable Classic and Nothing switch in a running session. Custom supports independently selected launcher, controls, bar, notification, dock and Glyph providers within the compatibility rules. Migrated sessions retain external bar and notification providers. |
| Themes | Five bundled shell palettes, custom palettes, per-style preferences, wallpaper-derived colors and 21 bundled Rofi themes. Existing KoolDots scripts expose installed Waybar, terminal, launcher and notification themes. Standalone upstream Waybar theme portability and automatic palette propagation to all legacy components remain open. |
| Keybindings | Reads live compositor data with submaps, flags, mouse inputs and keycodes. Supports protected shortcuts, conflict detection, physical recording where supported, and persistent creation, disabling, replacement and swapping for project-owned shortcuts. Existing Lua callbacks are edited in their source configuration. Graphical inherited-binding mutation and submap creation remain open. |
| Settings | The audited Quick Settings commands are accessible through categorized controls or their legacy adapters. Some advanced native editors, including workspace and window rule authoring, use legacy tools or source settings. |
| Recovery | The installer stores originals and journals file transactions. Settings use a separate rollback journal and bounded undo and redo. Upstream packages stay installed after managed file restoration. |
| QA coverage | Real hardware, gestures, mixed-density physical monitors, sleep, visual equivalence on the original laptop and a long-running resource-leak study remain open. |

## Performance and readiness

In the matched software-emulated guest, one cold settings process launch and IPC round trip took 4.10 seconds. A subsequent sample measured 206.8 MiB RSS for settings and 400.6 MiB RSS for the desktop shell. Neither process accumulated a measurable CPU tick in a five-second idle sample. These are short QEMU and Mesa software-rendering measurements. Longer samples and laptop-specific measurements remain outstanding.

The project is ready for further testing on a disposable Arch desktop. Production readiness depends on live comparison on the original laptop, the remaining settings and shortcut work, and resolution of the open Quickshell packaging compatibility case. Classic remains a provisional name and the logo is deferred.

The implementation branch has 9 commits, including 4 new commits under the confirmed Git identity. The 691-commit development target remains open.
