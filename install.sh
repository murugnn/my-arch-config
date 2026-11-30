#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

preview=no
dry_run=no
assume_yes=no
dialogs=yes
for arg in "$@"; do
    case "$arg" in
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
        printf '%s\n' 'cerelac-rice: --fresh --migrate --update --repair --restore --uninstall --backup --list-backups --restore-backup ID --dry-run --yes'
        exit 0
    fi
    prerequisites+=(python)
fi

if [[ "$dialogs" == yes && "$preview" == no && "$assume_yes" == no && -t 0 && -t 1 ]] &&
   ! command -v whiptail >/dev/null 2>&1; then
    prerequisites+=(libnewt)
fi

if (( ${#prerequisites[@]} )); then
    if ! command -v pacman >/dev/null || ! command -v sudo >/dev/null; then
        printf '%s\n' 'Installer prerequisite setup requires Arch Linux and sudo.' >&2
        exit 1
    fi
    if [[ "$assume_yes" == no ]]; then
        if [[ ! -t 0 ]]; then
            printf '%s\n' 'Use a terminal to approve prerequisite installation, or pass --yes.' >&2
            exit 1
        fi
        printf 'Install %s as part of a full Arch package upgrade? [y/N] ' "${prerequisites[*]}"
        read -r reply
        if [[ "${reply,,}" != y && "${reply,,}" != yes ]]; then
            exit 0
        fi
    fi
    flags=()
    if [[ "$assume_yes" == yes ]]; then flags+=(--noconfirm); fi
    sudo pacman -Syu --needed "${flags[@]}" "${prerequisites[@]}"
fi
exec python3 -m installer.main "$@"
