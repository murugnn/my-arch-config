# cerelac-rice

Exact Arch Linux + Hyprland desktop preservation repository maintained by [murugnn](https://github.com/murugnn).

## Default Classic Desktop (Captured Host Configuration)

A fresh installation (`./install.sh`) deploys your actual physical Arch + Hyprland desktop configuration verbatim:

- **Hyprland Lua configuration**: `config/classic/hypr/` (`hyprland.lua`, `lua/`, `configs/`, `UserConfigs/`, `animations/`, `Monitor_Profiles/`, `scripts/`, `UserScripts/`)
- **Shell & Lock**: `config/classic/quickshell/` (`glyph-launcher`, `glyph-lock`, `overview`, `qs-hyprview`) with `config/classic/local-state-rice/` (`bar-mode=glyph`, `rosepine` theme, left bar layout)
- **Fallback Bar / Notifications / Launcher**: `waybar` (`LEFT-Nothing-Glyph` / `Nothing-Glyph.css`), `swaync` (`nothing` theme), `rofi` (`nothing.rasi`), `wlogout` (`nothing` theme), `hyprlock`, `hypridle`
- **Customization Menu (`SUPER + SHIFT + E`)**: retains the original `Kool_Quick_Settings.sh` menu
- **Terminal, Prompt & App Styling**: `kitty`, `ghostty`, `zsh` (`.zshrc` / `.zprofile`), `fastfetch`, `cava`, `btop`, `swappy`, `Thunar`, `gtk-3.0`, `gtk-4.0`, `qt5ct`, `qt6ct`, `Kvantum`, `nwg-look`, `nwg-displays`, `systemd-user` overrides, bundled fonts (`assets/fonts/`), and GTK themes (`assets/themes/`)

## Installation

On a clean Arch Linux machine or Oracle VirtualBox VM:

```sh
git clone https://github.com/murugnn/my-arch-config.git
cd my-arch-config
./install.sh --dry-run
./install.sh
```

Launch Hyprland from TTY after installation with:

```sh
start-cerelac-hyprland
```

Or `Hyprland` / `start-hyprland`.

### Modes & Recovery

- `./install.sh --fresh`: Full desktop deployment + packages + fonts + GTK/icon/cursor themes + Oh-My-Zsh
- `./install.sh --migrate`: Safe loader hook without replacing your existing desktop files
- `./install.sh --dry-run`: Print full installation plan without writing files
- `./install.sh --repair` / `./update.sh` / `./restore.sh` / `./uninstall.sh`: Transactional repair, update, rollback, and removal

Hardware-specific monitor rules (`eDP-1` -> detected output such as `Virtual-1`) and isolated VirtualBox cursor/software-rendering compatibility overrides (`UserConfigs/vm_overrides.lua`) are applied only when target hardware differs from the physical laptop.

## Parity Verification

Compare the packaged payload against the physical host:

```sh
python3 -m backend.parity
python3 -m unittest discover -s tests -v
```

See [upstream credits](CREDITS.md) and [architecture notes](docs/architecture.md).
