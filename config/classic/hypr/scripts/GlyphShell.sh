#!/usr/bin/env bash
# ==================================================
#  KoolDots Nothing Glyph Bar & Quick Shell Manager
# ==================================================

set -euo pipefail

SCRIPTSDIR="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/rice"
MODE_FILE="${STATE_DIR}/bar-mode"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/quickshell/glyph"
SHELL_ENTRY="${CONFIG_DIR}/shell.qml"
MINIMAL_ENTRY="${CONFIG_DIR}/minimal.qml"
DBUS_SVC_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/dbus-1/services"
QS_LOG_RULES="qt.qpa.wayland.textinput.warning=false"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
LOCK_FILE="${RUNTIME_DIR}/glyph-shell-${UID:-$(id -u)}.lock"

mkdir -p "$STATE_DIR" "$DBUS_SVC_DIR"

get_mode() {
  if [ -f "$MODE_FILE" ]; then
    local m
    m="$(tr -d '[:space:]' < "$MODE_FILE" 2>/dev/null || true)"
    if [ "$m" = "waybar" ]; then
      echo "waybar"
      return
    fi
  fi
  echo "glyph"
}

acquire_lock() {
  exec 9>"$LOCK_FILE"
  if command -v flock >/dev/null 2>&1; then
    flock -w 5 9 || {
      exec 9>&-
      exit 0
    }
  fi
}

mask_swaync_dbus() {
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user mask swaync.service >/dev/null 2>&1 || true
    systemctl --user stop swaync.service >/dev/null 2>&1 || true
  fi
  ln -sfn /dev/null "$DBUS_SVC_DIR/org.erikreider.swaync.service"
  ln -sfn /dev/null "$DBUS_SVC_DIR/org.erikreider.swaync.cc.service"
  pkill -x swaync-client >/dev/null 2>&1 || true
  pkill -x swaync >/dev/null 2>&1 || true
  for _ in $(seq 1 20); do
    pgrep -x swaync >/dev/null 2>&1 || return 0
    sleep 0.05
  done
  pkill -9 -x swaync >/dev/null 2>&1 || true
}

unmask_swaync_dbus() {
  rm -f "$DBUS_SVC_DIR/org.erikreider.swaync.service" "$DBUS_SVC_DIR/org.erikreider.swaync.cc.service"
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user unmask swaync.service >/dev/null 2>&1 || true
  fi
}

stop_waybar() {
  pkill -x waybar >/dev/null 2>&1 || true
  pkill -x '\.waybar-wrapped' >/dev/null 2>&1 || true
  pkill -x waybar-weather >/dev/null 2>&1 || true
}

# Kill every qs process running glyph-launcher (whether shell.qml, minimal.qml, or directory form)
stop_glyph_all() {
  pkill -u "$UID" -f "^([^ ]*/)?(qs|quickshell) .*quickshell/(glyph|glyph-launcher)/(shell|minimal)\.qml" >/dev/null 2>&1 || true
  for _ in $(seq 1 25); do
    pgrep -u "$UID" -f "^([^ ]*/)?(qs|quickshell) .*quickshell/(glyph|glyph-launcher)/(shell|minimal)\.qml" >/dev/null 2>&1 || return 0
    sleep 0.05
  done
  pkill -9 -u "$UID" -f "^([^ ]*/)?(qs|quickshell) .*quickshell/(glyph|glyph-launcher)/(shell|minimal)\.qml" >/dev/null 2>&1 || true
}

dedupe_entry() {
  local entry="$1"
  local keep="" pids pid
  pids="$(pgrep -f "$entry" 2>/dev/null || true)"
  [ -z "$pids" ] && return 0
  for pid in $pids; do
    if [ -z "$keep" ]; then
      keep="$pid"
    else
      kill "$pid" >/dev/null 2>&1 || true
    fi
  done
}

start_entry() {
  local entry="$1"
  local other="$2"

  # Never allow the opposite entrypoint (minimal.qml vs shell.qml) or bare directory form to coexist
  local pids pid cmd
  pids="$(pgrep -u "$UID" -f "^([^ ]*/)?(qs|quickshell) .*quickshell/(glyph|glyph-launcher)/(shell|minimal)\.qml" 2>/dev/null || true)"
  for pid in $pids; do
    cmd="$(ps -o args= -p "$pid" 2>/dev/null || true)"
    case "$cmd" in
      *"$entry"*) ;;
      *) kill "$pid" >/dev/null 2>&1 || true ;;
    esac
  done
  if [ -n "$other" ] && pgrep -f "$other" >/dev/null 2>&1; then
    sleep 0.1
  fi

  dedupe_entry "$entry"

  if pgrep -f "$entry" >/dev/null 2>&1; then
    for _ in $(seq 1 30); do
      if qs ipc -p "$entry" show >/dev/null 2>&1; then
        return 0
      fi
      sleep 0.1
    done
    # Unresponsive process: replace cleanly
    pkill -9 -f "$entry" >/dev/null 2>&1 || true
    sleep 0.05
  fi

  qs -n -d --log-rules "$QS_LOG_RULES" -p "$entry" 9>&- </dev/null >/dev/null 2>&1 || true
  for _ in $(seq 1 40); do
    if qs ipc -p "$entry" show >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.1
  done
}

ensure_glyph() {
  stop_waybar
  mask_swaync_dbus
  start_entry "$SHELL_ENTRY" "$MINIMAL_ENTRY"
  qs ipc -p "$SHELL_ENTRY" call bar show >/dev/null 2>&1 || true
}

ensure_minimal() {
  unmask_swaync_dbus
  start_entry "$MINIMAL_ENTRY" "$SHELL_ENTRY"
}

start_swaync() {
  unmask_swaync_dbus
  if command -v systemctl >/dev/null 2>&1 && systemctl --user cat swaync.service >/dev/null 2>&1; then
    systemctl --user start swaync.service >/dev/null 2>&1 || setsid swaync 9>&- >/dev/null 2>&1 &
  elif ! pgrep -x swaync >/dev/null 2>&1; then
    setsid swaync 9>&- >/dev/null 2>&1 &
  fi
}

start_waybar_mode() {
  stop_glyph_all
  ensure_minimal
  start_swaync
  if [ -x "$SCRIPTSDIR/WaybarStartup.sh" ]; then
    "$SCRIPTSDIR/WaybarStartup.sh" 9>&- >/dev/null 2>&1 &
  fi
}

case "${1:-}" in
  --status)
    get_mode
    ;;
  --glyph|--enable)
    acquire_lock
    printf 'glyph\n' > "$MODE_FILE"
    ensure_glyph
    ;;
  --waybar|--disable)
    acquire_lock
    printf 'waybar\n' > "$MODE_FILE"
    start_waybar_mode
    ;;
  --set-waybar)
    acquire_lock
    printf 'waybar\n' > "$MODE_FILE"
    ensure_minimal
    start_swaync
    ;;
  --set-nobar)
    acquire_lock
    printf 'waybar\n' > "$MODE_FILE"
    stop_waybar
    stop_glyph_all
    ensure_minimal
    start_swaync
    ;;
  --ensure-minimal)
    acquire_lock
    ensure_minimal
    ;;
  --toggle)
    acquire_lock
    if [ "$(get_mode)" = "glyph" ]; then
      printf 'waybar\n' > "$MODE_FILE"
      start_waybar_mode
    else
      printf 'glyph\n' > "$MODE_FILE"
      ensure_glyph
    fi
    ;;
  --restart)
    acquire_lock
    if [ "$(get_mode)" = "glyph" ]; then
      stop_glyph_all
      ensure_glyph
    else
      stop_glyph_all
      ensure_minimal
      start_swaync
      "$SCRIPTSDIR/WaybarStartup.sh" --restart 9>&- >/dev/null 2>&1 || true
    fi
    ;;
  --startup-bar)
    acquire_lock
    if [ "$(get_mode)" = "glyph" ]; then
      ensure_glyph
    else
      unmask_swaync_dbus
      ensure_minimal
      exec "$SCRIPTSDIR/WaybarStartup.sh"
    fi
    ;;
  --startup-notify)
    acquire_lock
    if [ "$(get_mode)" = "glyph" ]; then
      mask_swaync_dbus
    else
      start_swaync
    fi
    ;;
  --ensure|*)
    acquire_lock
    if [ "$(get_mode)" = "glyph" ]; then
      ensure_glyph
    else
      start_waybar_mode
    fi
    ;;
esac
