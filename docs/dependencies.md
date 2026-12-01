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

The Arch base system supplies the shell, GNU tools, D-Bus and systemd. The installation deploys the captured per-user PipeWire and WirePlumber links and includes Hyprland's polkit agent configuration. On a running systemd host, the review shows any TLP services that will be enabled and started. NetworkManager, Bluetooth, and the display manager follow the target machine's system configuration. Clash Verge Rev needs a local profile.

Use `--with sddm` to install the login manager. `--gui` installs the GTK prerequisites when needed. Use `--skip-aur` to omit the required AUR packages from a test install. Wallpaper palette updates, Wlogout, Zen, Clash Verge Rev, and AUR themes and fonts then depend on local availability.

The captured Zsh greeting invokes `pokemon-colorscripts-git`. The installer includes it with the required AUR packages.

The `waybar-weather` AUR package sets the `CAP_NET_ADMIN` file capability through its install hook. The installer lists this when reviewing a pending installation of that package.

Use the graphics stack appropriate for the machine. Arch's Mesa stack covers common Intel and AMD systems and guest adapters with suitable drivers. NVIDIA users should keep the driver that matches their hardware and kernel. No virtualization-specific environment variables or driver changes are applied by installer.
