#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

preview=no
dry_run=no
assume_yes=no
dialogs=yes
gui=no
for arg in "$@"; do
    case "$arg" in
        --gui) gui=yes ;;
        --help|-h) preview=yes ;;
        --dry-run) preview=yes; dry_run=yes ;;
        --yes) assume_yes=yes ;;
        --list-backups) dialogs=no ;;
    esac
done

if (( EUID == 0 )) && [[ "$preview" != yes ]]; then
    printf '%s\n' 'Run the installer as the regular user who will use the desktop.' >&2
    exit 1
fi

prerequisites=()
if ! command -v python3 >/dev/null 2>&1; then
    if [[ "$dry_run" == yes ]]; then
        printf '%s\n' 'Python is required to calculate a dry run.' >&2
        exit 1
    fi
    if [[ "$preview" == yes ]]; then
        printf '%s\n' 'cerelac-rice: --fresh --migrate --update --repair --restore --uninstall --backup --list-backups --restore-backup ID --dry-run --gui --tui --yes'
        exit 0
    fi
    prerequisites+=(python)
fi

if [[ "$gui" == yes && "$preview" == no && -n "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]] &&
   ! python3 -c 'from installer.gui import available; raise SystemExit(not available())' >/dev/null 2>&1; then
    prerequisites+=(gtk4 python-gobject)
fi

if [[ "$gui" == no && "$dialogs" == yes && "$preview" == no && "$assume_yes" == no && -t 0 && -t 1 ]] &&
   ! command -v whiptail >/dev/null 2>&1; then
    prerequisites+=(libnewt)
fi

if (( ${#prerequisites[@]} )); then
    if ! command -v pacman >/dev/null; then
        printf '%s\n' 'Installer prerequisite setup requires Arch Linux.' >&2
        exit 1
    fi
    authorization=()
    if [[ "$gui" == yes && ! -t 0 ]] && command -v pkexec >/dev/null; then
        authorization=(pkexec)
    elif command -v sudo >/dev/null; then
        authorization=(sudo)
    else
        printf '%s\n' 'Prerequisite setup requires sudo or graphical Polkit authentication.' >&2
        exit 1
    fi
    if [[ "$assume_yes" == no ]]; then
        if [[ "${authorization[0]}" == pkexec ]]; then
            printf 'Authorize the upgrade and installation of %s in the system prompt.\n' "${prerequisites[*]}"
        elif [[ ! -t 0 ]]; then
            printf '%s\n' 'Use a terminal to approve prerequisite installation, or pass --yes.' >&2
            exit 1
        else
            printf 'Install %s as part of a full Arch package upgrade? [y/N] ' "${prerequisites[*]}"
            read -r reply
            if [[ "${reply,,}" != y && "${reply,,}" != yes ]]; then
                exit 0
            fi
        fi
    fi
    flags=()
    if [[ "$assume_yes" == yes || "${authorization[0]}" == pkexec ]]; then flags+=(--noconfirm); fi
    "${authorization[@]}" /usr/bin/pacman -Syu --needed "${flags[@]}" "${prerequisites[@]}"
fi
exec python3 -m installer.main "$@"
