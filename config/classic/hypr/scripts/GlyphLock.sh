#!/usr/bin/env bash
# ==================================================
#  KoolDots Nothing Glyph Animated Lock Screen
#  Uses Quickshell WlSessionLock + falls back to Hyprlock on any error
# ==================================================

set -uo pipefail

LOCK_QML="${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/glyph/lock.qml"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$UID}"
if [[ ! -d "$RUNTIME_DIR" || ! -O "$RUNTIME_DIR" ]]; then
  exit 1
fi
exec 9>"$RUNTIME_DIR/cerelac-lock.lock"
flock -n 9 || exit 0
export CERELAC_LOCK_WALLPAPER="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/wallpaper_effects/.hyprlock_current"
HYPRLOCK_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/hyprlock-2k.conf"

# Guard against concurrent lock attempts
if pgrep -u "${UID}" -f "quickshell/glyph/lock\.qml" >/dev/null 2>&1 || pgrep -u "${UID}" -x hyprlock >/dev/null 2>&1; then
  exit 0
fi

# Refresh weather cache asynchronously (as KoolDots LockScreen.sh did)
WEATHER_SCRIPT="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/UserScripts/WeatherWrap.sh"
if [[ -f "$WEATHER_SCRIPT" ]]; then
  bash "$WEATHER_SCRIPT" >/dev/null 2>&1 &
fi

if command -v qs >/dev/null 2>&1 && [[ -f "$LOCK_QML" ]]; then
  qs --no-duplicate --log-rules "qt.qpa.wayland.textinput.warning=false" -p "$LOCK_QML" >"$RUNTIME_DIR/cerelac-lock.log" 2>&1
  rc=$?
  if [[ "$rc" -eq 0 ]]; then
    exit 0
  fi
fi

# Fallback to SDDM-styled Hyprlock if Quickshell exits unexpectedly
exec hyprlock -q -c "$HYPRLOCK_CONF"
