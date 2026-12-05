#!/usr/bin/env bash
# Daily audit of the Claude setup, run by the systemd user timer claude-config-audit.timer.
# Claude gets only Read, Glob, Grep, Edit and Write, so it cannot delete files or touch git;
# this script does the backup, the mechanical checks and the diff around it.
set -uo pipefail

HOME_DIR="$HOME"
C="$HOME_DIR/.claude"
# One project directory per line; add a project when it gets a CLAUDE.md or .claude/ of its own.
PROJECTS_FILE="$C/audit-projects.txt"
PROJECTS=()
if [ -f "$PROJECTS_FILE" ]; then
  while IFS= read -r line; do
    [ -n "$line" ] && [ "${line#\#}" = "$line" ] && PROJECTS+=("${line/#\~/$HOME_DIR}")
  done <"$PROJECTS_FILE"
fi

DATE=$(date +%F)
OUT="$C/audits/$DATE"
mkdir -p "$OUT"
exec >>"$OUT/wrapper.log" 2>&1
echo "start $(date -Is)"

# The extension folder changes with each update, so take the newest installed binary.
CLAUDE_BIN=$(ls -d "$HOME_DIR"/.vscode/extensions/anthropic.claude-code-*-linux-x64 2>/dev/null | sort -V | tail -1)/resources/native-binary/claude
[ -x "$CLAUDE_BIN" ] || CLAUDE_BIN=$(command -v claude || true)
if [ ! -x "$CLAUDE_BIN" ]; then
  echo "error: no claude binary found under ~/.vscode/extensions or on PATH"
  exit 1
fi

# Backup of every file the run may edit, relative to $HOME so it restores with one tar -x.
paths=(.claude/CLAUDE.md .claude/rules .claude/guides .claude/agents .claude/skills
  .claude/plans .claude/scripts .claude/settings.json)
for m in "$C"/projects/*/memory; do paths+=("${m#"$HOME_DIR"/}"); done
for p in "${PROJECTS[@]}"; do
  for f in "$p/CLAUDE.md" "$p/.claude"; do [ -e "$f" ] && paths+=("${f#"$HOME_DIR"/}"); done
done
tar -C "$HOME_DIR" --exclude=.claude/skills/synced -czf "$OUT/backup.tar.gz" "${paths[@]}"

bash "$C/skills/config-audit/check.sh" >"$OUT/check-before.txt" 2>&1
python3 -I "$C/scripts/extract-user-messages.py" "$OUT/user-messages.md" 7 ||
  echo "# User prompts: extraction failed, see wrapper.log" >"$OUT/user-messages.md"
for p in "${PROJECTS[@]}"; do
  git -C "$p" status --porcelain >"$OUT/git-before-$(basename "$p").txt" 2>/dev/null
done

{
  cat "$C/scripts/daily-config-audit.prompt.md"
  echo
  echo "## Report path"
  echo
  echo "$OUT/report.md"
  echo
  echo "## User messages path"
  echo
  echo "$OUT/user-messages.md"
  echo
  echo "## Projects"
  echo
  for p in "${PROJECTS[@]}"; do echo "- $p"; done
  echo
  echo "## check.sh output (empty means clean)"
  echo
  echo '```text'
  cat "$OUT/check-before.txt"
  echo '```'
  echo
  echo "## Git log of each project (last 40 commits)"
  for p in "${PROJECTS[@]}"; do
    echo
    echo "### $p"
    echo
    echo '```text'
    git -C "$p" log --oneline -40 2>&1
    echo '```'
  done
} >"$OUT/prompt.md"

cd "$C" || exit 1
status=0
"$CLAUDE_BIN" -p "$(cat "$OUT/prompt.md")" \
  --model claude-opus-5-5 \
  ${PROJECTS[@]:+--add-dir "${PROJECTS[@]}"} \
  --allowedTools Read Glob Grep Edit Write \
  >"$OUT/run.log" 2>&1 || status=$?
echo "claude exit status: $status"

bash "$C/skills/config-audit/check.sh" >"$OUT/check-after.txt" 2>&1

# One diff of everything the run changed, for the morning review.
tmp=$(mktemp -d)
tar -C "$tmp" -xzf "$OUT/backup.tar.gz"
: >"$OUT/changes.diff"
for rel in "${paths[@]}"; do
  diff -ruN -x synced "$tmp/$rel" "$HOME_DIR/$rel" >>"$OUT/changes.diff"
done
rm -rf "$tmp"

# Project files changed outside its configuration during the run: a broken limit,
# or another session working at the same time.
: >"$OUT/outside-config.txt"
for p in "${PROJECTS[@]}"; do
  name=$(basename "$p")
  git -C "$p" status --porcelain 2>/dev/null >"$OUT/git-after-$name.txt"
  comm -13 <(sort "$OUT/git-before-$name.txt") <(sort "$OUT/git-after-$name.txt") |
    grep -v -E '^.. (CLAUDE\.md|\.claude/)' |
    sed "s|^|$name: |" >>"$OUT/outside-config.txt"
done

touch "$C/.last-config-audit"
echo "end $(date -Is)"
exit "$status"
