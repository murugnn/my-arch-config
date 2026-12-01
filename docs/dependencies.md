# Dependencies

The files in `packages/` are the installer's package inputs. The official transaction uses `pacman -Syu --needed`. When AUR packages are needed, an installed yay or paru is used, or the installer bootstraps yay-bin using `makepkg` as the regular user.

| Source or commands | Arch provider |
| --- | --- |
| Lua parsing, animation and monitor-profile comparisons, compositor start, IPC and editor support | `lua`, `diffutils`, `hyprland`, `hyprland-qt-support`, `xorg-xwayland`, `nano` |
| Glyph bar, notifications, overview, lock, graphical effects | `quickshell`, Qt declarative, Wayland, SVG, and Qt5Compat libraries |
| Rofi, Waybar and SwayNC menus and alternative providers | `rofi`, `waybar`, `swaync`, `jq`, `bc`, `yad`, `zenity`, `pacman-contrib`, AUR `waybar-weather` |
| Wallpaper daemon, palette generation, image and video transformations | `awww`, `imagemagick`, `ffmpeg`, AUR `wallust` |
| Lock, idle, night light, power, color picker and portals | `hyprlock`, `hypridle`, `hyprsunset`, `hyprpicker`, AUR `wlogout`, `hyprpolkitagent`, both XDG portal backends |
| Clipboard, captures, audio, media and tray | `wl-clipboard`, `cliphist`, `grim`, `slurp`, `swappy`, `wf-recorder`, `pipewire`, `wireplumber`, `pipewire-pulse`, `pipewire-alsa`, `alsa-utils`, `pamixer`, `pavucontrol`, `playerctl`, `networkmanager`, `network-manager-applet`, `bluez`, `bluez-utils`, `upower`. PulseAudio command-line clients come from `libpulse`. |
| Visual Search (capture, OCR, search) | `quickshell`, `grim`, `slurp`, `imagemagick`, `jq`, `wl-clipboard`, `tesseract`, `tesseract-data-eng`, `xdg-utils`, `libnotify` |
| Settings, files, default apps and terminals | `nwg-look`, `nwg-displays`, `qt5ct`, `qt6ct`, `kvantum`, `kvantum-qt5`, `thunar`, `gvfs`, `udisks2`, `udiskie`, `mousepad`, `kitty`, `ghostty`, AUR `zen-browser-bin` |
| Shell, system information and embedded helper workflows | `zsh`, `zsh-autosuggestions`, `zsh-syntax-highlighting`, `lsd`, `fzf`, `fastfetch`, `btop`, `cava`, `socat`, `inotify-tools`, `python-requests`, AUR `oh-my-zsh-git` and `pokemon-colorscripts-git` |
| Themes, icons, fonts and cursor | Bundled Flat Remix GTK, Kvantum, and open fonts. Official font packages and Papirus. AUR `flat-remix`, `bibata-cursor-theme-bin`, `ttf-victor-mono`. |
| Installer front end and build | `python`, `libnewt` for Whiptail, `gtk4` and `python-gobject` for the graphical checklist, `base-devel` and `git` for AUR |

The Arch base system supplies the shell, GNU tools, DBus and systemd. The installation enables the captured per-user PipeWire and WirePlumber links and includes Hyprland's polkit agent configuration. The installer leaves system networking, Bluetooth service enablement, and display-manager choice to the administrator. For example, the tray uses NetworkManager when it is the configured network service.

Select optional apps with `--with` or the GTK component page, including `blueman`, `sddm`, `mpvpaper`, `power-profiles-daemon`, `ddcutil`, `gpu-screen-recorder`, and `nwg-dock-hyprland`. To omit required AUR packages explicitly, use `--skip-aur`. Wallpaper palette updates, Wlogout, the captured browser, and AUR themes and fonts then depend on local availability.

The captured Zsh greeting invokes `pokemon-colorscripts-git`. The installer includes it with the required AUR packages.

The `waybar-weather` AUR package sets the `CAP_NET_ADMIN` file capability through its install hook. The installer lists this when reviewing a pending installation of that package.

Use the graphics stack appropriate for the machine. Arch's Mesa stack covers common Intel and AMD systems and guest adapters with suitable drivers. NVIDIA users should keep the driver that matches their hardware and kernel. No virtualization-specific environment variables or driver changes are applied by installer.
