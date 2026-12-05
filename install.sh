#!/usr/bin/env bash
# Copy the starter (what plugins cannot carry) into ~/.claude, backing up what it replaces.
# Usage: ./install.sh   (README, "Install", says what it copies)
set -euo pipefail

src=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
dst="$HOME/.claude"
[ $# -eq 0 ] || { echo "error: install.sh takes no arguments, got: $*" >&2; exit 2; }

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
}

cd "$src"
while IFS= read -r rel; do
  install_file "${rel#./}"
done < <(find CLAUDE.md rules guides/agents.md -type f)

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

[ -d "$backup" ] && echo "replaced files were saved in $backup"
echo "installed the starter into $dst; install the plugins with /plugin (see README)"

# Copies from the installer before the plugins would run next to the plugin versions.
legacy=()
for rel in agents/{code,design,security,perf,test,docs}-auditor.md agents/{invariant-finder,commit-planner,doc-writer,doc-reviewer,verifier,researcher,statistician,codebase-guide}.md \
  skills/{verify-change,harden,speedup,shrink,audit,config-audit,grill-me,markitdown} \
  hooks/{git_safety,remind_verify_change,check_comment_length,check_paper_citations}.py \
  scripts/{delegate.sh,daily-config-audit.sh,daily-config-audit.prompt.md,extract-user-messages.py} \
  rules/docs-style.md rules/results.md guides/{delegation,verify-tools,audit-report,ai-writing-signs}.md; do
  [ -e "$dst/$rel" ] && legacy+=("$dst/$rel")
done
grep -q '\.claude/hooks/\(git_safety\|remind_verify_change\|check_comment_length\|check_paper_citations\)\.py' \
  "$dst/settings.json" 2>/dev/null && legacy+=("hook entries in $dst/settings.json")
grep -qs '%h/.claude/scripts/' "$HOME/.config/systemd/user/claude-config-audit.service" &&
  legacy+=("$HOME/.config/systemd/user/claude-config-audit.service")
if [ ${#legacy[@]} -gt 0 ]; then
  echo "left by an earlier install.sh; remove them by hand before installing the plugins (README, Upgrading):"
  printf '  %s\n' "${legacy[@]}"
fi

missing=()
for cmd in claude git python3 jq notify-send; do
  command -v "$cmd" >/dev/null || missing+=("$cmd")
done
if [ ${#missing[@]} -gt 0 ]; then
  echo "not found on PATH (see README, Requirements): ${missing[*]}"
fi
