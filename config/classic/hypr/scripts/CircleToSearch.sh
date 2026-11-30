#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Hyprland entrypoint for Cerelac Circle to Search (SUPER + SHIFT + X).

set -euo pipefail

data_home="${XDG_DATA_HOME:-$HOME/.local/share}"
installed_launch="$data_home/cerelac-rice/scripts/circle-to-search/launch"

if [[ -x "$installed_launch" ]]; then
  exec "$installed_launch" "$@"
fi

if command -v cerelac-circle-to-search >/dev/null 2>&1; then
  exec cerelac-circle-to-search "$@"
fi

if command -v notify-send >/dev/null 2>&1; then
  notify-send -u critical "Circle to Search" "Launcher not found at $installed_launch. Run the installer or ./update.sh."
fi
printf 'cerelac-circle-to-search: launcher not found at %s\n' "$installed_launch" >&2
exit 1
