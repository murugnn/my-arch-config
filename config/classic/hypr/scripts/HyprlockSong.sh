#!/usr/bin/env bash
set -euo pipefail

if ! command -v playerctl >/dev/null 2>&1; then
  exit 0
fi

status="$(playerctl status 2>/dev/null || true)"
case "$status" in
  Playing|Paused)
    artist="$(playerctl metadata artist 2>/dev/null || true)"
    title="$(playerctl metadata title 2>/dev/null || true)"
    if [ -n "$title" ] && [ -n "$artist" ]; then
      printf '󰎈  %s — %s\n' "$artist" "$title"
    elif [ -n "$title" ]; then
      printf '󰎈  %s\n' "$title"
    fi
    ;;
esac
