#!/usr/bin/env bash
# ==================================================
#  KoolDots (2026)
#  Project URL: https://github.com/LinuxBeginnings
#  License: GNU GPLv3
#  SPDX-License-Identifier: GPL-3.0-or-later
# ==================================================
# Script for waybar layout or configs

IFS=$'\n\t'

# Define directories
waybar_layouts="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/waybar/configs"
waybar_config="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/waybar/config"
SCRIPTSDIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts"
rofi_config="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/rofi/config-waybar-layout.rasi"
GLYPH_OPTION="Nothing-Glyph (Quickshell)"
msg=' 🎌 NOTE: Some waybar LAYOUT NOT fully compatible with some STYLES'

# Apply selected configuration
apply_config() {
    ln -sf "$waybar_layouts/$1" "$waybar_config"
    if [ -x "${SCRIPTSDIR}/GlyphShell.sh" ]; then
        "${SCRIPTSDIR}/GlyphShell.sh" --set-waybar >/dev/null 2>&1 || true
    fi
    "${SCRIPTSDIR}/Refresh.sh" &
}

main() {
    local shell_mode="waybar"
    if [ -x "${SCRIPTSDIR}/GlyphShell.sh" ]; then
        shell_mode="$("${SCRIPTSDIR}/GlyphShell.sh" --status 2>/dev/null || echo waybar)"
    fi

    # Resolve current symlink target and basename
    current_target=$(readlink -f "$waybar_config")
    current_name=$(basename "$current_target")

    # Build sorted list of available layouts + Nothing-Glyph Quickshell entry
    mapfile -t layout_files < <(
        find -L "$waybar_layouts" -maxdepth 1 -type f -printf '%f\n' | sort
    )
    options=("$GLYPH_OPTION" "${layout_files[@]}")

    # Mark and locate the active layout
    default_row=0
    MARKER="👉"
    for i in "${!options[@]}"; do
        if [[ "$shell_mode" == "glyph" && "${options[i]}" == "$GLYPH_OPTION" ]]; then
            options[i]="$MARKER ${options[i]}"
            default_row=$i
            break
        elif [[ "$shell_mode" != "glyph" && "${options[i]}" == "$current_name" ]]; then
            options[i]="$MARKER ${options[i]}"
            default_row=$i
            break
        fi
    done

    # Launch rofi with the annotated list, pre‑selecting the active row
    "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/RofiFocusedWallpaperLink.sh" >/dev/null 2>&1 || true
    choice=$(printf '%s\n' "${options[@]}" \
        | rofi -i -dmenu \
               -config "$rofi_config" \
               -mesg "$msg" \
               -selected-row "$default_row"
    )

    # Exit if nothing chosen
    [[ -z "$choice" ]] && { echo "No option selected. Exiting."; exit 0; }

    # Strip marker before applying
    choice=${choice#"$MARKER "}

    case "$choice" in
        "$GLYPH_OPTION")
            if [ -x "${SCRIPTSDIR}/GlyphShell.sh" ]; then
                "${SCRIPTSDIR}/GlyphShell.sh" --glyph &
            fi
            ;;
        "no panel")
            if [ -x "${SCRIPTSDIR}/GlyphShell.sh" ]; then
                "${SCRIPTSDIR}/GlyphShell.sh" --set-nobar >/dev/null 2>&1 || true
            fi
            pgrep -x "waybar" && { pkill -INT -x waybar || true; sleep 0.2; pkill -9 -x waybar || true; systemctl --user stop waybar.service >/dev/null 2>&1 || true; }
            ;;
        *)
            apply_config "$choice"
            ;;
    esac
}

# Kill Rofi if already running before execution
if pgrep -x "rofi" >/dev/null; then
    pkill rofi
fi

main
