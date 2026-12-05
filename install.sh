#!/usr/bin/env bash
# Install this Claude Code setup into ~/.claude.
# Every file that would be replaced is first saved under ~/.claude/backups/claude-config-<time>/,
# and an existing settings.json is never replaced (the new one is written next to it).
#
# Usage: ./install.sh [--timer]
#   --timer  also install and start the systemd user timer for the daily config audit (Linux).
set -euo pipefail

src=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
dst="$HOME/.claude"
timer=no
for arg in "$@"; do
  case $arg in
    --timer) timer=yes ;;
    *) echo "unknown option: $arg (use --timer)" >&2; exit 2 ;;
  esac
done

backup="$dst/backups/claude-config-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$dst"

install_file() {
  local rel=$1 target="$dst/$1"
  if [ -e "$target" ] && ! cmp -s "$src/$rel" "$target"; then
    mkdir -p "$backup/$(dirname "$rel")"
    cp -p "$target" "$backup/$rel"
  fi
  mkdir -p "$(dirname "$target")"
  cp "$src/$rel" "$target"
  # Only the scripts this installer ships become executable, not the user's own.
  case $rel in *.sh) chmod +x "$target" ;; esac
}

cd "$src"
while IFS= read -r rel; do
  install_file "${rel#./}"
done < <(find CLAUDE.md agents skills rules guides hooks scripts -type f)

if [ -e "$dst/settings.json" ] && ! cmp -s settings.json "$dst/settings.json"; then
  # A settings.json.new left from an earlier run may hold the user's merge work.
  if [ -e "$dst/settings.json.new" ] && ! cmp -s settings.json "$dst/settings.json.new"; then
    mkdir -p "$backup"
    cp -p "$dst/settings.json.new" "$backup/settings.json.new"
  fi
  cp settings.json "$dst/settings.json.new"
  echo "kept your ~/.claude/settings.json; merge ~/.claude/settings.json.new into it by hand"
else
  cp settings.json "$dst/settings.json"
fi

[ -e "$dst/audit-projects.txt" ] || cp audit-projects.example.txt "$dst/audit-projects.txt"

if [ $timer = yes ]; then
  mkdir -p "$HOME/.config/systemd/user"
  cp systemd/claude-config-audit.service systemd/claude-config-audit.timer "$HOME/.config/systemd/user/"
  systemctl --user daemon-reload
  systemctl --user enable --now claude-config-audit.timer
fi

[ -d "$backup" ] && echo "replaced files were saved in $backup"
echo "installed into $dst"

missing=()
for cmd in claude git python3 jq notify-send uv markitdown codex agy vibe; do
  command -v "$cmd" >/dev/null || missing+=("$cmd")
done
if [ ${#missing[@]} -gt 0 ]; then
  echo "not found on PATH (see README, Requirements): ${missing[*]}"
fi
