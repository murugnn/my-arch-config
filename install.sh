#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if ! command -v python3 >/dev/null 2>&1; then
    for arg in "$@"; do
        case "$arg" in
            --help|-h)
                printf '%s\n' 'cerelac-rice installer: --fresh --migrate --minimal --dry-run --repair --update --restore --uninstall --style classic|nothing --yes'
                exit 0 ;;
            --dry-run)
                printf '%s\n' 'Planning requires Python. A real install offers to bootstrap it with pacman.'
                exit 0 ;;
        esac
    done
    if (( EUID == 0 )) || ! command -v pacman >/dev/null || ! command -v sudo >/dev/null; then
        printf '%s\n' 'Run as a regular Arch user with sudo access to bootstrap Python.' >&2
        exit 1
    fi
    approved=no
    for arg in "$@"; do
        if [[ "$arg" == --yes ]]; then approved=yes; fi
    done
    if [[ "$approved" == no ]]; then
        read -r -p 'Install Python and bring Arch packages up to date? [y/N] ' reply
        [[ "$reply" == y || "$reply" == Y ]] || exit 1
    fi
    flags=()
    for arg in "$@"; do
        if [[ "$arg" == --yes ]]; then flags+=(--noconfirm); break; fi
    done
    sudo pacman -Syu --needed "${flags[@]}" python
fi
exec python3 -m installer.main "$@"
