#!/usr/bin/env bash
# Weekly audit of the Claude setup, run by the systemd user timer claude-config-audit.timer.
# Claude is given only the tools Read, Glob, Grep, Edit and Write (--tools), so it has no
# shell and cannot delete files or run git; this script does the backup, the mechanical
# checks and the diff around it.
set -uo pipefail

# The project text the run edits is untrusted, so the script's own git calls ignore the
# repository's config that runs programs (a core.fsmonitor or hooksPath it may have written).
safe_git() { git -c core.fsmonitor=false -c core.hooksPath=/dev/null "$@"; }

# install-timer.sh puts check.sh, SKILL.md, the prompt and the extractor next to this script.
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HOME_DIR="$HOME"
C="$HOME_DIR/.claude"
# Audit folders older than this many days are deleted at the start of a run; 90 keeps
# about 13 weekly runs.
KEEP_DAYS=${AUDIT_KEEP_DAYS:-90}
[[ $KEEP_DAYS =~ ^[0-9]+$ ]] || { echo "error: AUDIT_KEEP_DAYS=$KEEP_DAYS is not a whole number" >&2; exit 2; }
# One project directory per line; list only projects whose CLAUDE.md and .claude/ you wrote,
# because the run reads them and their prompts.
PROJECTS_FILE="$C/audit-projects.txt"
PROJECTS=()
if [ -f "$PROJECTS_FILE" ]; then
  while IFS= read -r line; do
    [ -n "$line" ] && [ "${line#\#}" = "$line" ] && PROJECTS+=("$(realpath -m "${line/#\~/$HOME_DIR}")")
  done <"$PROJECTS_FILE"
fi

# The same encoding Claude Code uses for its transcript folders, so two projects
# with the same basename get different names.
slug() { printf '%s' "${1//[^A-Za-z0-9]/-}"; }

DATE=$(date +%F)
OUT="$C/audits/$DATE"
mkdir -p "$OUT"
exec >>"$OUT/wrapper.log" 2>&1
echo "start $(date -Is)"
find "$C/audits" -mindepth 1 -maxdepth 1 -type d -name '20??-??-??' -mtime +"$KEEP_DAYS" \
  -print -exec rm -rf {} +
PREVIOUS=$(find "$C/audits" -mindepth 2 -maxdepth 2 -path "*/20??-??-??/report.md" ! -path "$OUT/*" | sort | tail -1)

# The extension folder changes with each update, so take the newest installed binary.
CLAUDE_BIN=$(ls -d "$HOME_DIR"/.vscode/extensions/anthropic.claude-code-*-linux-x64 2>/dev/null | sort -V | tail -1)/resources/native-binary/claude
[ -x "$CLAUDE_BIN" ] || CLAUDE_BIN=$(command -v claude || true)
if [ ! -x "$CLAUDE_BIN" ]; then
  echo "error: no claude binary found under ~/.vscode/extensions or on PATH"
  exit 1
fi

# Backup of every file the run may edit, plus the files it must not edit (hooks,
# scripts, settings), so the diff shows a change to either. Paths are relative to /
# so projects outside $HOME work too; restore with tar -C / -xzf.
paths=("$C/CLAUDE.md" "$C/rules" "$C/guides" "$C/agents" "$C/skills" "$C/plans"
  "$C/hooks" "$C/scripts" "$C/commands" "$C/output-styles" "$C/settings.json" "$C/settings.local.json")
for m in "$C"/projects/*/memory; do paths+=("$m"); done
for p in "${PROJECTS[@]}"; do paths+=("$p/CLAUDE.md" "$p/.claude"); done
existing=()
for f in "${paths[@]}"; do [ -e "$f" ] && existing+=("${f#/}"); done
paths=("${existing[@]}")
tar -C / --exclude=.claude/skills/synced --exclude=.claude/worktrees -czf "$OUT/backup.tar.gz" "${paths[@]}"

bash "$HERE/check.sh" >"$OUT/check-before.txt" 2>&1
python3 -I "$HERE/extract-user-messages.py" "$OUT/user-messages.md" 7 "$C" "${PROJECTS[@]}" ||
  echo "# User prompts: extraction failed, see wrapper.log" >"$OUT/user-messages.md"
for p in "${PROJECTS[@]}"; do
  safe_git -C "$p" status --porcelain >"$OUT/git-before-$(slug "$p").txt" 2>/dev/null
done

{
  cat "$HERE/daily-config-audit.prompt.md"
  echo
  echo "## Skill path"
  echo
  echo "$HERE/SKILL.md"
  echo
  echo "## Report path"
  echo
  echo "$OUT/report.md"
  echo
  echo "## Previous report path"
  echo
  echo "${PREVIOUS:-none}"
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
  echo "## Git log of each project (last 100 commits, a week of work)"
  for p in "${PROJECTS[@]}"; do
    echo
    echo "### $p"
    echo
    echo '```text'
    safe_git -C "$p" log --oneline -100 2>&1
    echo '```'
  done
} >"$OUT/prompt.md"

# The prompt holds project text and the user's prompts, which could carry
# instructions; these rules keep such text from editing what this script or a hook runs.
# A leading // makes a rule path absolute.
deny=("Edit(/$C/**/hooks/**)" "Edit(/$C/scripts/**)" "Edit(/$C/plugins/**)" "Edit(/$C/**/*.sh)"
  "Edit(/$C/**/*.py)" "Edit(/$C/settings*.json)" "Edit(/$C/commands/**)" "Edit(/$C/output-styles/**)")
for p in "${PROJECTS[@]}"; do
  deny+=("Edit(/$p/.claude/settings*.json)" "Edit(/$p/.claude/**/hooks/**)" "Edit(/$p/.claude/scripts/**)"
    "Edit(/$p/.claude/commands/**)" "Edit(/$p/**/*.sh)" "Edit(/$p/**/*.py)" "Edit(/$p/.mcp.json)"
    "Edit(/$p/.git/**)" "Edit(/$p/.githooks/**)" "Edit(/$p/.vscode/**)" "Edit(/$p/.envrc)")
done

cd "$C" || exit 1
status=0
"$CLAUDE_BIN" -p "$(cat "$OUT/prompt.md")" \
  --model claude-opus-5-5 \
  --output-format json \
  ${PROJECTS[@]:+--add-dir "${PROJECTS[@]}"} \
  --tools Read,Glob,Grep,Edit,Write \
  --strict-mcp-config \
  --allowedTools Read Glob Grep Edit Write \
  --disallowedTools "${deny[@]}" \
  >"$OUT/run.json" 2>"$OUT/run.err" || status=$?
echo "claude exit status: $status"
python3 -I -c 'import json, sys; r = json.load(open(sys.argv[1])); print(r.get("result", "")); print("cost_usd:", r.get("total_cost_usd"), file=sys.stderr)' \
  "$OUT/run.json" >"$OUT/run.log" || echo "run.json could not be read; see run.err"

bash "$HERE/check.sh" >"$OUT/check-after.txt" 2>&1

# One diff of everything the run changed, for the review in the next session.
tmp=$(mktemp -d)
tar -C "$tmp" -xzf "$OUT/backup.tar.gz"
: >"$OUT/changes.diff"
for rel in "${paths[@]}"; do
  diff -ruN -x synced -x worktrees "$tmp/$rel" "/$rel" >>"$OUT/changes.diff"
done
rm -rf "$tmp"
# Hooks, tool grants and `!` commands in agent or skill text cannot be denied by path, so flag any the run added.
grep -nE '^\+\s*("?(hooks|command|allowed-tools|permissionMode|mcpServers)"?\s*:|!`)' "$OUT/changes.diff" >"$OUT/new-hooks.txt" &&
  echo "warning: the run added hook lines, see new-hooks.txt"

# Project files changed outside its configuration during the run: a broken limit,
# or another session working at the same time.
: >"$OUT/outside-config.txt"
for p in "${PROJECTS[@]}"; do
  name=$(slug "$p")
  safe_git -C "$p" status --porcelain 2>/dev/null >"$OUT/git-after-$name.txt"
  comm -13 <(sort "$OUT/git-before-$name.txt") <(sort "$OUT/git-after-$name.txt") |
    grep -v -E '^.. (CLAUDE\.md|\.claude/)' |
    awk -v p="$p" '{ print p ": " $0 }' >>"$OUT/outside-config.txt"
done

touch "$C/.last-config-audit"
echo "end $(date -Is)"
exit "$status"
