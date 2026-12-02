# Dependencies

The files in `packages/` are the installer's package inputs. The official transaction uses `pacman -Syu --needed`. When AUR packages are needed, an installed yay or paru is used, or the installer bootstraps yay-bin using `makepkg` as the regular user.

| Source or commands | Arch provider |
| --- | --- |
| Lua parsing, animation and monitor-profile comparisons, compositor start, IPC and editor support | `lua`, `diffutils`, `hyprland`, `hyprland-qt-support`, `xorg-xwayland`, `nano` |
| Glyph bar, notifications, overview, lock, graphical effects | `quickshell`, Qt declarative, Wayland, SVG, and Qt5Compat libraries |
| Rofi, Waybar and SwayNC menus and alternative providers | `rofi`, `waybar`, `swaync`, `jq`, `bc`, `yad`, `zenity`, `pacman-contrib`, AUR `waybar-weather` |
| Wallpaper daemon, palette generation, image and video transformations | `awww`, `imagemagick`, `ffmpeg`, AUR `wallust` |
| Lock, idle, night light, power and portals | `hyprlock`, `hypridle`, `hyprsunset`, `tlp`, `tlp-pd`, AUR `wlogout`, `hyprpolkitagent`, both XDG portal backends |
| Clipboard, captures, audio, media and tray | `wl-clipboard`, `cliphist`, `grim`, `slurp`, `swappy`, `gpu-screen-recorder`, `pipewire`, `wireplumber`, `pipewire-pulse`, `pipewire-alsa`, `pamixer`, `pavucontrol`, `playerctl`, `mpv`, `yt-dlp`, `networkmanager`, `network-manager-applet`, `bluez`, `bluez-utils`, `blueman`, `upower`. PulseAudio command-line clients come from `libpulse`. |
| Visual Search (capture, OCR, search) | `quickshell`, `grim`, `slurp`, `imagemagick`, `jq`, `wl-clipboard`, `tesseract`, `tesseract-data-eng`, `xdg-utils`, `libnotify` |
| Settings, files, default apps and terminals | `nwg-look`, `nwg-displays`, `ddcutil`, `qt5ct`, `qt6ct`, `kvantum`, `kvantum-qt5`, `thunar`, `gvfs`, `udisks2`, `udiskie`, `loupe`, `vlc`, `mousepad`, `kitty`, `ghostty`, AUR `zen-browser-bin` and `clash-verge-rev-bin` |
| Shell, system information and embedded helper workflows | `zsh`, `zsh-autosuggestions`, `zsh-syntax-highlighting`, `lsd`, `fzf`, `fastfetch`, `btop`, `cava`, `socat`, `inotify-tools`, `python-requests`, AUR `oh-my-zsh-git` and `pokemon-colorscripts-git` |
| Themes, icons, fonts and cursor | Bundled Flat Remix GTK, Kvantum, and open fonts. AUR `flat-remix`, `bibata-cursor-theme-bin`, `ttf-victor-mono`. |
| Installer front end and build | `python`, `libnewt` for Whiptail, `gtk4` and `python-gobject` for the graphical checklist, `base-devel` and `git` for AUR |

The Arch base system supplies the shell, GNU tools, D-Bus and systemd. The installation deploys the captured per-user PipeWire and WirePlumber links and includes Hyprland's polkit agent configuration. On a running systemd host, the review shows any TLP services that will be enabled and started. Fresh installs and migrations set up SDDM and enable NetworkManager for the next boot. Clash Verge Rev needs a local profile.

`packages/workstation.txt` and `packages/workstation-aur.txt` list the extra Arch and AUR applications captured from the laptop. They include browsers, developer tools, media and recording apps, and gaming and virtualization software. The installer enables multilib when needed, selects the Radeon packages in `packages/workstation-amd.txt` on AMD graphics, and installs headers for supported kernels already present. `packages/workstation-boot.txt` records the source machine’s base, boot and firmware packages for reference. Provision those for the target hardware before running the desktop installer.

[`packages/source-inventory.tsv`](../packages/source-inventory.tsv) records every Pacman package on the source laptop, including versions and installation reasons. The installer selects the portable packages and lets Arch resolve their dependencies for the target. Full installs also restore the captured [npm tools](../packages/npm-user.txt) and [Python packages](../packages/pypi-user.txt) as the regular user. The Python tools live in `~/.local/share/cerelac-rice-tools/python`, and the bundled Zsh config adds their commands to the end of `PATH`.

`--gui` installs the GTK prerequisites when needed. `--desktop-only` skips the additional workstation packages, and `--skip-aur` omits the selected defaults from AUR. Wallpaper palette updates, Wlogout, Zen, Clash Verge Rev, and AUR themes and fonts then depend on local availability.

The captured Zsh greeting invokes `pokemon-colorscripts-git`. The installer includes it with the required AUR packages.

TLP replaces `power-profiles-daemon` or `tuned-ppd` when a target has one of those competing providers. The migration review lists the replacement, and Pacman checks that the existing provider can be removed before changing it.

The `waybar-weather` AUR package sets the `CAP_NET_ADMIN` file capability through its install hook. The installer lists this when reviewing a pending installation of that package.

Use the graphics stack appropriate for the machine. Arch's Mesa stack covers common Intel and AMD systems and guest adapters with suitable drivers. NVIDIA users should keep the driver that matches their hardware and kernel. On VirtualBox guests, the installer adds the guest utilities. Hyprland uses a 1600×900 target at 60 Hz and 100% scale, and Glyph selects an advertised mode within that range. Software rendering works around VMSVGA buffer errors and defaults Glyph to Lite mode.
