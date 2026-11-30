#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Rofi configuration menu for Cerelac Circle to Search.

set -euo pipefail

config_home="${XDG_CONFIG_HOME:-$HOME/.config}"
data_home="${XDG_DATA_HOME:-$HOME/.local/share}"
rofi_theme="$config_home/hypr/rofi/config-edit.rasi"
notify_icon="$config_home/swaync/images/info.png"

resolve_cts() {
  local installed="$data_home/cerelac-rice/scripts/circle-to-search/cts.py"
  if [[ -x "$installed" || -f "$installed" ]]; then
    printf '%s' "$installed"
    return 0
  fi
  return 1
}

notify_msg() {
  local title="$1"
  local body="$2"
  if command -v notify-send >/dev/null 2>&1; then
    if [[ -f "$notify_icon" ]]; then
      notify-send -i "$notify_icon" "$title" "$body"
    else
      notify-send "$title" "$body"
    fi
  fi
}

cts_bin="$(resolve_cts || true)"
if [[ -z "$cts_bin" ]]; then
  notify_msg "Circle to Search" "Backend utility cts.py not found in $data_home/cerelac-rice/scripts/circle-to-search."
  exit 1
fi

run_rofi() {
  local prompt="$1"
  local mesg="$2"
  local lines="${3:-8}"
  if [[ -f "$rofi_theme" ]]; then
    rofi -i -dmenu -p "$prompt" -mesg "$mesg" -config "$rofi_theme" -theme-str "listview { lines: $lines; }"
  else
    rofi -i -dmenu -p "$prompt" -mesg "$mesg"
  fi
}

read_settings_tsv() {
  python3 - "$cts_bin" <<'PY'
import json
import subprocess
import sys

out = subprocess.check_output([sys.executable, sys.argv[1], "config-get"], text=True)
cfg = json.loads(out)
for key in (
    "selectionMode",
    "autoSearch",
    "showToolbar",
    "searchProvider",
    "textSearchEngine",
    "ocrLanguage",
    "translateLanguage",
    "outlineColor",
    "backgroundDim",
    "animationSpeed",
    "saveDirectory",
    "browserBehavior",
    "imageRetention",
):
    val = cfg.get(key, "")
    if isinstance(val, bool):
        val = "true" if val else "false"
    print(f"{key}\t{val}")
PY
}

set_setting() {
  local key="$1"
  local value="$2"
  local err=""
  if ! err="$(python3 "$cts_bin" config-set "$key" "$value" 2>&1 >/dev/null)"; then
    notify_msg "Circle to Search" "Failed to update $key: $err"
    return 1
  fi
  notify_msg "Circle to Search" "$key set to $value"
}

choose_from_list() {
  local key="$1"
  local title="$2"
  local current="$3"
  shift 3
  local choice
  choice="$(printf '%s\n' "$@" | run_rofi "$title" "Current: $current" "$#")" || return 0
  [[ -z "$choice" ]] && return 0
  set_setting "$key" "$choice"
}

prompt_custom_value() {
  local key="$1"
  local title="$2"
  local current="$3"
  local hint="$4"
  local value
  value="$(printf '%s\n' "$current" | run_rofi "$title" "$hint" 2)" || return 0
  [[ -z "$value" ]] && return 0
  set_setting "$key" "$value"
}

main() {
  while true; do
    declare -A cfg=()
    while IFS=$'\t' read -r k v; do
      cfg["$k"]="$v"
    done < <(read_settings_tsv)

    local menu choice
    menu=$(
      cat <<EOF
Selection Mode [Current: ${cfg[selectionMode]}]
Auto Visual Search [Current: ${cfg[autoSearch]}]
Show Action Toolbar [Current: ${cfg[showToolbar]}]
Visual Search Provider [Current: ${cfg[searchProvider]}]
Text Search Engine [Current: ${cfg[textSearchEngine]}]
OCR Language [Current: ${cfg[ocrLanguage]}]
Translate Language [Current: ${cfg[translateLanguage]}]
Outline Color [Current: ${cfg[outlineColor]}]
Background Dim [Current: ${cfg[backgroundDim]}]
Animation Speed [Current: ${cfg[animationSpeed]}]
Save Directory [Current: ${cfg[saveDirectory]}]
Browser Behavior [Current: ${cfg[browserBehavior]}]
Image Retention [Current: ${cfg[imageRetention]}]
Reset All Defaults
EOF
    )

    choice="$(printf '%s\n' "$menu" | run_rofi "Circle to Search" "Configure selection, search, OCR, translation, and privacy" 10)" || exit 0
    [[ -z "$choice" ]] && exit 0

    case "$choice" in
    "Selection Mode"*)
      choose_from_list "selectionMode" "Selection Mode" "${cfg[selectionMode]}" circle freehand rectangle
      ;;
    "Auto Visual Search"*)
      choose_from_list "autoSearch" "Auto Visual Search" "${cfg[autoSearch]}" true false
      ;;
    "Show Action Toolbar"*)
      choose_from_list "showToolbar" "Show Toolbar" "${cfg[showToolbar]}" true false
      ;;
    "Visual Search Provider"*)
      choose_from_list "searchProvider" "Visual Provider" "${cfg[searchProvider]}" google_lens bing_visual yandex_images
      ;;
    "Text Search Engine"*)
      choose_from_list "textSearchEngine" "Text Engine" "${cfg[textSearchEngine]}" google duckduckgo bing brave
      ;;
    "OCR Language"*)
      local picked
      picked="$(printf '%s\n' eng eng+spa spa deu fra jpn chi_sim 'Custom code' | run_rofi "OCR Language" "Current: ${cfg[ocrLanguage]}" 8)" || continue
      [[ -z "$picked" ]] && continue
      if [[ "$picked" == "Custom code" ]]; then
        prompt_custom_value "ocrLanguage" "OCR Language Code" "${cfg[ocrLanguage]}" "Tesseract language code (e.g. eng, deu+eng)"
      else
        set_setting "ocrLanguage" "$picked"
      fi
      ;;
    "Translate Language"*)
      local picked
      picked="$(printf '%s\n' en es de fr it pt ja ko zh-CN 'Custom code' | run_rofi "Translate To" "Current: ${cfg[translateLanguage]}" 10)" || continue
      [[ -z "$picked" ]] && continue
      if [[ "$picked" == "Custom code" ]]; then
        prompt_custom_value "translateLanguage" "Translate Language Code" "${cfg[translateLanguage]}" "ISO language code (e.g. en, es, ja, zh-CN)"
      else
        set_setting "translateLanguage" "$picked"
      fi
      ;;
    "Outline Color"*)
      local picked
      picked="$(printf '%s\n' wallust '#7AA2F7' '#BB9AF7' '#7DCFFF' '#F7768E' 'Custom #RRGGBB' | run_rofi "Outline Color" "Current: ${cfg[outlineColor]}" 6)" || continue
      [[ -z "$picked" ]] && continue
      if [[ "$picked" == "Custom #RRGGBB" ]]; then
        prompt_custom_value "outlineColor" "Outline Hex" "${cfg[outlineColor]}" "Enter #RRGGBB or #AARRGGBB"
      else
        set_setting "outlineColor" "$picked"
      fi
      ;;
    "Background Dim"*)
      choose_from_list "backgroundDim" "Background Dim" "${cfg[backgroundDim]}" 0.25 0.35 0.45 0.55 0.65 0.75
      ;;
    "Animation Speed"*)
      choose_from_list "animationSpeed" "Animation Speed" "${cfg[animationSpeed]}" fast normal slow off
      ;;
    "Save Directory"*)
      prompt_custom_value "saveDirectory" "Save Directory" "${cfg[saveDirectory]}" "Directory for saved region captures"
      ;;
    "Browser Behavior"*)
      choose_from_list "browserBehavior" "Browser Behavior" "${cfg[browserBehavior]}" default clipboard_only
      ;;
    "Image Retention"*)
      choose_from_list "imageRetention" "Image Retention" "${cfg[imageRetention]}" ephemeral retain_120s manual
      ;;
    "Reset All Defaults")
      set_setting "selectionMode" "circle"
      set_setting "autoSearch" "true"
      set_setting "showToolbar" "true"
      set_setting "searchProvider" "google_lens"
      set_setting "textSearchEngine" "google"
      set_setting "ocrLanguage" "eng"
      set_setting "translateLanguage" "en"
      set_setting "outlineColor" "wallust"
      set_setting "backgroundDim" "0.45"
      set_setting "animationSpeed" "normal"
      set_setting "saveDirectory" "~/Pictures/Screenshots/CircleToSearch"
      set_setting "browserBehavior" "default"
      set_setting "imageRetention" "ephemeral"
      ;;
    esac
  done
}

if pidof rofi >/dev/null 2>&1; then
  pkill rofi || true
fi

main
