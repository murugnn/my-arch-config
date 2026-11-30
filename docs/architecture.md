# Installer and captured desktop

`config/classic/` contains the workstation configuration. Its Hyprland entry point loads the original KoolDots modules in their original order. Hyprland's stock `start-hyprland` starts the desktop. Waybar and SwayNC configurations remain available to the original menu. The default user service masks keep the same providers as the workstation, where Glyph owns the bar and notifications.

| Path | Responsibility |
| --- | --- |
| `install.sh`, `update.sh`, `restore.sh`, `uninstall.sh` | Entry points and minimal Python or graphical prerequisite bootstrap |
| `installer/main.py`, `installer/ui.py` | System detection, conflict review, mode selection, transaction orchestration, and terminal UI |
| `installer/gui.py` | GTK4 wizard. Review and installation run on background threads. The UI displays backend stages and subprocess output. |
| `installer/payload.py` | Installation paths, portable links, optional wallpaper import, preserved overrides, staged Lua checks |
| `installer/package_manager.py` | Arch package resolution, full package upgrade, unprivileged AUR build |
| `backend/transaction.py`, `installer/recovery.py`, `installer/log.py` | Atomic file operations, interruption journal, named backups, and logs |
| `backend/audit.py`, `backend/parity.py` | Read-only workstation audit and source-tree comparison |
| `config/classic/`, `assets/`, `packages/` | Configuration, redistributable assets, and package lists |

The backend computes a fingerprint of the reviewed plan and recomputes it under the installation lock on confirmation. It creates a backup before the package transaction, then validates the Lua tree in an isolated home using `luac` and Hyprland's `--verify-config`. File contents, link targets, and modes are validated against the plan after deployment. The manifest is written only after those checks. An interrupted file transaction is recoverable through the journal. Pacman and AUR package changes are system operations, separate from file restoration.

The installer identifies common KoolDots, HyDE and End-4 layouts. A legacy primary entry point that conflicts with migration is included in the review and backup. When compatible KoolDots overrides exist, the preserved Lua files also enter validation. For other layouts, files outside the reviewed plan stay in place. External programs or services belonging to a previous rice may need to be disabled by its owner. File deployment never deletes a whole configuration directory.

The main workflow expects standard Arch home paths for XDG configuration, data and state because the captured desktop scripts use those paths directly. Existing symlinks at a managed file path participate in backups. Ancestor symlinks that redirect deployment are rejected.

The GTK package bootstrap can use terminal sudo or a graphical Polkit prompt. The wizard can also invoke sudo's own graphical askpass helper for package operations. Running either interface as root is unsupported.
