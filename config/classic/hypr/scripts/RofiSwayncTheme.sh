#!/usr/bin/env bash
# ==================================================
#  KoolDots (2026)
#  Project URL: https://github.com/LinuxBeginnings
#  License: GNU GPLv3
#  SPDX-License-Identifier: GPL-3.0-or-later
# ==================================================
# Rofi selector for SwayNC notification themes in $XDG_CONFIG_HOME/swaync/themes.

set -uo pipefail

SWAYNC_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/swaync"
THEMES_DIR="$SWAYNC_DIR/themes"
CURRENT_FILE="$SWAYNC_DIR/.current_theme"
HYPR_ROFI_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/rofi"
ROFI_THEME="$HYPR_ROFI_DIR/config-rofi-theme.rasi"
if [ ! -f "$ROFI_THEME" ]; then
  ROFI_THEME="$HYPR_ROFI_DIR/config.rasi"
fi

notify_user() {
  local urgency="$1"
  local title="$2"
  local body="$3"
  if command -v notify-send >/dev/null 2>&1; then
    notify-send -u "$urgency" "$title" "$body"
  fi
}

if ! command -v rofi >/dev/null 2>&1; then
  notify_user critical "SwayNC Theme Selector" "rofi is not installed."
  exit 1
fi

mkdir -p "$THEMES_DIR"

# Preserve the currently active SwayNC files as 'default' if no default snapshot exists.
if [ ! -d "$THEMES_DIR/default" ] && [ -f "$SWAYNC_DIR/config.json" ] && [ -f "$SWAYNC_DIR/style.css" ]; then
  mkdir -p "$THEMES_DIR/default"
  cp -f "$SWAYNC_DIR/config.json" "$THEMES_DIR/default/config.json"
  cp -f "$SWAYNC_DIR/style.css" "$THEMES_DIR/default/style.css"
fi

current_theme="default"
if [ -f "$CURRENT_FILE" ]; then
  read -r current_theme <"$CURRENT_FILE" || current_theme="default"
fi
[ -z "$current_theme" ] && current_theme="default"

themes=()
while IFS= read -r dir; do
  name="$(basename "$dir")"
  if [ -f "$dir/config.json" ] && [ -f "$dir/style.css" ]; then
    themes+=("$name")
  fi
done < <(find "$THEMES_DIR" -mindepth 1 -maxdepth 1 -type d | LC_ALL=C sort)

if [ "${#themes[@]}" -eq 0 ]; then
  notify_user low "SwayNC Theme Selector" "No SwayNC themes found in $THEMES_DIR"
  exit 1
fi

menu_rows=()
selected_row=0
idx=0
for theme in "${themes[@]}"; do
  if [ "$theme" = "$current_theme" ]; then
    menu_rows+=("👉 $theme")
    selected_row="$idx"
  else
    menu_rows+=("$theme")
  fi
  idx=$((idx + 1))
done

if pidof rofi >/dev/null 2>&1; then
  pkill -x rofi 2>/dev/null || pkill rofi 2>/dev/null || true
fi

rofi_cmd=(rofi -dmenu -i -p "SwayNC Theme" -mesg "Current: $current_theme" -selected-row "$selected_row")
if [ -f "$ROFI_THEME" ]; then
  rofi_cmd+=(-config "$ROFI_THEME")
fi

choice="$(printf '%s\n' "${menu_rows[@]}" | "${rofi_cmd[@]}")" || exit 0
choice="${choice#👉 }"
[ -z "$choice" ] && exit 0

target_dir="$THEMES_DIR/$choice"
if [ ! -f "$target_dir/config.json" ] || [ ! -f "$target_dir/style.css" ]; then
  notify_user critical "SwayNC Theme Selector" "Incomplete theme: $choice"
  exit 1
fi

cp -f "$target_dir/config.json" "$SWAYNC_DIR/config.json"
cp -f "$target_dir/style.css" "$SWAYNC_DIR/style.css"
printf '%s\n' "$choice" >"$CURRENT_FILE"

if command -v swaync-client >/dev/null 2>&1 && pgrep -x swaync >/dev/null 2>&1; then
  swaync-client -R >/dev/null 2>&1 || true
  swaync-client -rs >/dev/null 2>&1 || true
fi

notify_user low "SwayNC Theme Applied" "Active theme: $choice"
