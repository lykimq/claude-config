#!/usr/bin/env bash
# Copy the weekly audit to <data-dir>/timer, since the plugin folder changes per version, and enable its timer.
# Usage: install-timer.sh <data-dir>   (the skill passes ${CLAUDE_PLUGIN_DATA}; rerun after a plugin update)
set -euo pipefail

[ $# -eq 1 ] || { echo "error: expected one argument, the data folder; got $#" >&2; exit 2; }
case $1 in
  /*) ;;
  *) echo "error: the data folder must be an absolute path: '$1'" >&2; exit 2 ;;
esac
[[ $1 =~ ^[A-Za-z0-9/._-]+$ ]] || { echo "error: the data folder holds a character systemd or sed would misread: '$1'" >&2; exit 2; }
command -v systemctl >/dev/null || { echo "error: systemctl not found; the weekly run needs systemd" >&2; exit 2; }

src=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
dst="$1/timer"
units="$HOME/.config/systemd/user"

mkdir -p "$dst" "$units"
cp "$src/daily-config-audit.sh" "$src/daily-config-audit.prompt.md" "$src/extract-user-messages.py" \
  "$src/../check.sh" "$src/../SKILL.md" "$dst/"
sed "s|@DIR@|$dst|" "$src/claude-config-audit.service" >"$units/claude-config-audit.service"
cp "$src/claude-config-audit.timer" "$units/"
[ -e "$HOME/.claude/audit-projects.txt" ] || cp "$src/audit-projects.example.txt" "$HOME/.claude/audit-projects.txt"

systemctl --user daemon-reload
systemctl --user enable --now claude-config-audit.timer
echo "scripts copied to $dst; timer enabled; list projects in ~/.claude/audit-projects.txt"
