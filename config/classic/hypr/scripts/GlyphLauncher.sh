#!/usr/bin/env bash
# ==================================================
#  KoolDots Nothing Glyph Launcher / Quick / Power
# ==================================================

set -euo pipefail

SCRIPTSDIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts"
TARGET="${1:-launcher}"
ACTION="${2:-toggle}"
ARG3="${3:-}"
FALLBACK_SCRIPT=""

case "$TARGET" in
  power|--power)
    TARGET="power"
    FALLBACK_SCRIPT="${SCRIPTSDIR}/Wlogout.sh"
    ;;
  quick|--quick)
    TARGET="quick"
    FALLBACK_SCRIPT=""
    ;;
  notifications|--notifications)
    TARGET="system"
    ACTION="notifications"
    FALLBACK_SCRIPT=""
    ;;
  system|--system)
    TARGET="system"
    FALLBACK_SCRIPT="${SCRIPTSDIR}/Kool_Quick_Settings.sh"
    ;;
  network|--network)
    TARGET="system"
    ACTION="openAt"
    ARG3="NETWORK"
    FALLBACK_SCRIPT="${SCRIPTSDIR}/WaybarScripts.sh"
    ;;
  firewall|--firewall)
    TARGET="system"
    ACTION="openAt"
    ARG3="FIREWALL"
    FALLBACK_SCRIPT=""
    ;;
  keybinds)
    FALLBACK_SCRIPT="$SCRIPTSDIR/KeyHints.sh"
    ;;
  clip|--clip)
    TARGET="clip"
    FALLBACK_SCRIPT="$SCRIPTSDIR/ClipManager.sh"
    ;;
  charms|--charms)
    TARGET="charms"
    FALLBACK_SCRIPT="$SCRIPTSDIR/RofiEmoji.sh"
    ;;
  cal|--cal)
    TARGET="cal"
    FALLBACK_SCRIPT=""
    ;;
  prefs|--prefs)
    TARGET="prefs"
    FALLBACK_SCRIPT="${SCRIPTSDIR}/Kool_Quick_Settings.sh"
    ;;
  wall|--wall|walls|--walls)
    TARGET="walls"
    FALLBACK_SCRIPT="${SCRIPTSDIR}/WallpaperSelect.sh"
    ;;
  wall-effects)
    TARGET="walls"
    FALLBACK_SCRIPT="$SCRIPTSDIR/WallpaperEffects.sh"
    ;;
  wall-random)
    TARGET="walls"
    ACTION="randomize"
    FALLBACK_SCRIPT="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/UserScripts/WallpaperRandom.sh"
    ;;
  shot|--shot)
    TARGET="shot"
    if [ "${ACTION}" = "toggle" ]; then ACTION="open"; fi
    FALLBACK_SCRIPT="${SCRIPTSDIR}/ScreenShot.sh"
    ;;
  bar|--bar)
    TARGET="bar"
    FALLBACK_SCRIPT=""
    ;;
  *)
    TARGET="launcher"
    FALLBACK_SCRIPT="${SCRIPTSDIR}/RofiLauncher.sh"
    ;;
esac

CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/glyph"
MODE="glyph"
if [ -x "$SCRIPTSDIR/GlyphShell.sh" ]; then
  MODE="$("$SCRIPTSDIR/GlyphShell.sh" --status 2>/dev/null || echo glyph)"
fi

if [ "$MODE" = "waybar" ]; then
  if [ "$TARGET" = "quick" ] && command -v swaync-client >/dev/null 2>&1; then
    exec swaync-client -t -sw
  fi
  if [ "$TARGET" = "bar" ]; then
    pkill -SIGUSR1 -x waybar >/dev/null 2>&1 || pkill -SIGUSR1 -x '\.waybar-wrapped' >/dev/null 2>&1 || true
    exit 0
  fi
  ENTRY="${CONFIG_DIR}/minimal.qml"
else
  ENTRY="${CONFIG_DIR}/shell.qml"
fi

pkill -x rofi >/dev/null 2>&1 || true

if command -v qs >/dev/null 2>&1 && [ -f "$ENTRY" ]; then
  if ! qs ipc -p "$ENTRY" show >/dev/null 2>&1; then
    if [ -x "$SCRIPTSDIR/GlyphShell.sh" ]; then
      if [ "$MODE" = "waybar" ]; then
        "$SCRIPTSDIR/GlyphShell.sh" --ensure-minimal >/dev/null 2>&1 || true
      else
        "$SCRIPTSDIR/GlyphShell.sh" --ensure >/dev/null 2>&1 || true
      fi
    fi
  fi

  if [ -n "$ARG3" ]; then
    if qs ipc -p "$ENTRY" call "${TARGET}" "${ACTION}" "${ARG3}" >/dev/null 2>&1; then
      exit 0
    fi
  elif qs ipc -p "$ENTRY" call "${TARGET}" "${ACTION}" >/dev/null 2>&1; then
    exit 0
  fi
fi

if [ "$TARGET" = "quick" ] && command -v swaync-client >/dev/null 2>&1; then
  exec swaync-client -t -sw
fi

if [ -n "$FALLBACK_SCRIPT" ] && [ -x "$FALLBACK_SCRIPT" ]; then
  exec "$FALLBACK_SCRIPT"
fi
