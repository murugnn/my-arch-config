#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

gui=auto
preview=no
assume_yes=no
terminal_operation=no
for arg in "$@"; do
    case "$arg" in
        --gui) gui=yes ;;
        --tui|--no-gui) gui=no ;;
        --help|-h|--dry-run) preview=yes ;;
        --yes) assume_yes=yes ;;
        --fresh|--migrate|--minimal|--update|--repair|--restore|--uninstall|--backup|--list-backups|--restore-backup|--restore-backup=*) terminal_operation=yes ;;
    esac
done

if (( EUID == 0 )) && [[ "$preview" != yes ]]; then
    printf '%s\n' 'Run the installer as the regular user who will use the desktop.' >&2
    exit 1
fi

prerequisites=()
if ! command -v python3 >/dev/null 2>&1; then
    if [[ "$preview" == yes ]]; then
        if [[ " $* " == *" --dry-run "* ]]; then
            printf '%s\n' 'Python is required to calculate a dry run.' >&2
            exit 1
        fi
        printf '%s\n' 'cerelac-rice: --fresh --migrate --update --repair --restore --uninstall --backup --list-backups --restore-backup ID --dry-run --gui --tui --yes'
        exit 0
    fi
    prerequisites+=(python)
fi

if [[ "$preview" == no && "$gui" != no && -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]] &&
   [[ "$gui" == yes || ( "$terminal_operation" == no && "$assume_yes" == no ) ]]; then
    if ! python3 -c 'from installer.gui import available; raise SystemExit(not available())' >/dev/null 2>&1; then
        if [[ "$gui" == yes ]]; then
            prerequisites+=(python-gobject gtk4)
        elif [[ -t 0 ]]; then
            read -r -p 'Install GTK4 and open the graphical installer? [y/N] ' reply
            if [[ "${reply,,}" == y || "${reply,,}" == yes ]]; then
                prerequisites+=(python-gobject gtk4)
                gui=yes
            fi
        fi
    fi
fi

if (( ${#prerequisites[@]} )); then
    if ! command -v pacman >/dev/null || (( EUID == 0 )); then
        printf '%s\n' 'Use a regular Arch user to bootstrap installer prerequisites.' >&2
        exit 1
    fi
    if [[ "$assume_yes" != yes && -t 0 ]]; then
        printf 'Install %s as part of a full Arch package upgrade? [y/N] ' "${prerequisites[*]}"
        read -r reply
        [[ "${reply,,}" == y || "${reply,,}" == yes ]] || exit 1
    fi
    flags=()
    if [[ "$assume_yes" == yes || ! -t 0 ]]; then flags+=(--noconfirm); fi
    if [[ -t 0 ]] && command -v sudo >/dev/null; then
        sudo pacman -Syu --needed "${flags[@]}" "${prerequisites[@]}"
    elif [[ "$gui" == yes ]] && command -v pkexec >/dev/null; then
        pkexec /usr/bin/pacman -Syu --needed "${flags[@]}" "${prerequisites[@]}"
    else
        printf '%s\n' 'Bootstrap requires sudo from a terminal or graphical Polkit authentication.' >&2
        exit 1
    fi
fi
exec python3 -m installer.main "$@"
