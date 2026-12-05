#!/usr/bin/env bash
# Run one task with an outside AI CLI in a scratch git worktree that holds a
# copy of the current tree (HEAD plus uncommitted and untracked files), so the
# tool never touches the real working tree. Claude reviews the result and makes
# every real edit itself. See ~/.claude/guides/delegation.md.
#
# Usage: delegate.sh <edit|review> <agy|codex|vibe> <repo-dir> <brief-file> [light|standard|heavy] [timeout-minutes]
#   edit:   the tool may edit files in the worktree; `git diff` there shows its edits.
#   review: the tool runs read-only and answers in the log (plan critique,
#           code review, debugging, security, research).
# Prints the model, worktree, log and, for edit, the diff stat.
set -euo pipefail

mode=${1:?mode: edit or review}
tool=${2:?tool: agy, codex or vibe}
repo=$(cd "${3:?repo dir}" && git rev-parse --show-toplevel)
brief_file=${4:?brief file}
tier=${5:-standard}
minutes=${6:-30}
[[ $mode == edit || $mode == review ]] || { echo "unknown mode: $mode (use edit or review)" >&2; exit 2; }
[[ -f $brief_file ]] || { echo "brief file not found: $brief_file" >&2; exit 2; }

# Example models: replace each with one your account for that tool offers.
effort=
case $tool:$tier in
  agy:light)      model=gemini-4-neon-low ;;
  agy:standard)   model=gemini-4-neon-high ;;
  agy:heavy)      model=gemini-4-neon-xhigh ;;
  codex:light)    model=gpt-reserve effort=low ;;
  codex:standard) model=gpt-reserve effort=medium ;;
  codex:heavy)    model=gpt-reserve effort=xhigh ;;
  vibe:light|vibe:standard|vibe:heavy) model=zai-glm-5-3-flash-vibe-free ;;
  *) echo "unknown tool or tier: $tool $tier (tools: agy codex vibe; tiers: light standard heavy)" >&2; exit 2 ;;
esac

command -v "$tool" >/dev/null || { echo "$tool not found on PATH" >&2; exit 2; }
base=$HOME/.cache/claude-delegate
wt=$base/$(basename "$repo")-$mode-$tool-$(date +%Y%m%d-%H%M%S)
log=$wt.log
mkdir -p "$base"
git -C "$repo" worktree add --quiet --detach "$wt" HEAD

# Snapshot the current tree into the scratch index, so the tool sees work in
# progress and `git diff` in the worktree shows only what the tool changed.
git -C "$repo" diff HEAD --binary | git -C "$wt" apply --allow-empty
git -C "$repo" ls-files -z --others --exclude-standard | (cd "$repo" && tar --null -T - -cf -) | tar -xf - -C "$wt"
# The tools cannot run git, so give them the work in progress as a file.
git -C "$wt" add --all
mkdir -p "$wt/.delegate"
git -C "$wt" diff --cached HEAD >"$wt/.delegate/changes.diff"
git -C "$wt" add --all

brief="$(cat "$brief_file")

Uncommitted changes against HEAD (work in progress, already applied to these files) are in .delegate/changes.diff. Do not edit anything under .delegate/.

Use your file reading and writing tools; shell commands are not available, and git is not available."
# Headless agy stops with no output when a shell command is denied, so allow
# read-only ones; the brief above steers it to its file tools for the rest.
agy_settings='{"permissions":{"allow":["command(ls)","command(cat)","command(head)","command(tail)","command(grep)","command(rg)","command(wc)"]}}'
cd "$wt"
if [[ $mode == edit ]]; then
  # Edits are auto-approved; shell commands are not, so the tool cannot run
  # builds or network commands. Claude runs the checks afterwards.
  case $tool in
    agy)   cmd=(agy -p "$brief" --model "$model" --mode accept-edits --sandbox --settings "$agy_settings") ;;
    codex) cmd=(codex exec -m "$model" -c "model_reasoning_effort=$effort" -s workspace-write -C "$wt" "$brief") ;;
    vibe)  cmd=(vibe -p "$brief" --model "$model" --workdir "$wt" --approval-policy accept-edits --max-turns 60) ;;
  esac
else
  case $tool in
    agy)   cmd=(agy -p "$brief" --model "$model" --mode plan --sandbox --settings "$agy_settings") ;;
    codex) cmd=(codex exec -m "$model" -c "model_reasoning_effort=$effort" -s read-only -C "$wt" "$brief") ;;
    vibe)  cmd=(vibe -p "$brief" --model "$model" --workdir "$wt" --approval-policy ask --max-turns 60) ;;
  esac
fi

status=0
timeout "${minutes}m" "${cmd[@]}" </dev/null >"$log" 2>&1 || status=$?

echo "tool:     $mode $tool $tier, model $model${effort:+ effort $effort} (exit $status)"
echo "worktree: $wt"
echo "log:      $log"
git -C "$wt" add --all --intent-to-add
changed=$(git -C "$wt" diff --stat)
if [[ $mode == edit ]]; then
  echo "$changed"
elif [[ -n $changed ]]; then
  echo "warning: review run changed files:"; echo "$changed"
fi
exit "$status"
