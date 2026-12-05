#!/usr/bin/env bash
# Run one task with an outside AI CLI in a scratch git worktree that holds a
# copy of the current tree (HEAD plus uncommitted and untracked files), so the
# tool never touches the real working tree. Claude reviews the result and makes
# every real edit itself. See SKILL.md next to this script.
# Everything in that copy is sent to the tool's provider, untracked files that
# git does not ignore included, so the script runs only after the user agreed:
# for all runs by creating ~/.claude/delegation-consent, or for one run, after
# the hook in hooks/ask_delegate.py asked and the user said yes, when Claude sets DELEGATE_ONCE=yes.
# codex and agy can also read files outside the copy; the hook's prompt says so.
# Exit codes: 1 tool failed, 2 usage, 3 no consent, 4 a git link or config changed,
# 5 a step of this script failed, 129 130 143 stopped by a signal.
#
# Usage: delegate.sh <edit|review> <agy|codex|vibe> <repo-dir> <brief-file> [light|standard|heavy] [timeout-minutes]
#   edit:   the tool may edit files in the worktree; <worktree>.diff shows its edits.
#   review: the tool runs read-only and answers in the log (plan critique,
#           code review, debugging, security, research).
# Prints the model, worktree, log and, for edit, the diff file and its file count.
set -euo pipefail

usage() { echo "error: $1. Usage: delegate.sh <edit|review> <agy|codex|vibe> <repo-dir> <brief-file> [light|standard|heavy] [minutes]" >&2; exit 2; }
[[ $# -ge 4 && $# -le 6 ]] || usage "expected 4 to 6 arguments, got $#"
for arg in "$@"; do [[ -n $arg ]] || usage "an argument is empty"; done
mode=$1 tool=$2 brief_file=$4 tier=${5:-standard} minutes=${6:-30}
repo=$(git -C "$3" rev-parse --show-toplevel 2>/dev/null) || usage "not a git repository: $3"
[[ $minutes =~ ^[1-9][0-9]*$ ]] || usage "minutes is not a positive whole number: $minutes"
[[ $mode == edit || $mode == review ]] || { echo "unknown mode: $mode (use edit or review)" >&2; exit 2; }
[[ -f $brief_file ]] || { echo "brief file not found: $brief_file" >&2; exit 2; }
consent=$HOME/.claude/delegation-consent
[[ -f $consent || ${DELEGATE_ONCE:-} == yes ]] || {
  echo "no consent: ask the user before sending this repository to $tool; after a yes for this run, set DELEGATE_ONCE=yes; the user creates $consent to agree for all runs" >&2
  exit 3
}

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
# From here a failing command would exit with its own code, which could read as 2 to 4.
trap 'echo "error: setup step failed at line $LINENO" >&2; exit 5' ERR
base=$HOME/.cache/claude-delegate
wt=$base/$(basename "$repo")-$mode-$tool-$(date +%Y%m%d-%H%M%S)-$$
log=$wt.log
orig=$wt.orig
mkdir -p "$base"
g() { git -c core.fsmonitor=false -c core.hooksPath=/dev/null "$@"; }
# Plain patches whatever the user's diff settings are, so git apply reads them.
plain=(--no-ext-diff --no-textconv --no-color)
common=$(g -C "$repo" rev-parse --path-format=absolute --git-common-dir)
g -C "$repo" worktree add --quiet --detach "$wt" HEAD

# Snapshot the current tree into the scratch index, so the tool sees work in
# progress. An untracked nested repository is not copied: it would bring its
# ignored files and its own .git along.
g -C "$repo" diff "${plain[@]}" HEAD --binary | g -C "$wt" apply --allow-empty
all=$wt.untracked-all
list=$wt.untracked
g -C "$repo" ls-files -z --others --exclude-standard >"$all"
skipped=()
while IFS= read -r -d '' f; do
  if [[ $f == */ && -e $repo/$f.git ]]; then skipped+=("$f"); else printf '%s\0' "$f"; fi
done <"$all" >"$list"
untracked=$(tr -cd '\0' <"$list" | wc -c)
(cd "$repo" && tar --null -T "$list" -cf -) | tar -xf - -C "$wt"
rm -f "$all" "$list"
# The tools cannot run git, so give them the work in progress as a file.
g -C "$wt" add --all
mkdir -p "$wt/.delegate"
g -C "$wt" diff "${plain[@]}" --cached HEAD >"$wt/.delegate/changes.diff"
g -C "$wt" add --all

# After the run no git command reads the worktree, where the tool could plant
# config, filters or a nested repository; the result is a plain diff against this copy.
mkdir -p "$orig"
tar -C "$wt" -cf - . | tar -xf - -C "$orig"
# A tool that can write outside the worktree could still plant a command in the
# config the user's own git reads; these files are compared after the run.
admin=$(g -C "$wt" rev-parse --path-format=absolute --git-dir)
own_admin=$(g -C "$repo" rev-parse --path-format=absolute --git-dir)
# Not through g: its hooksPath override would hide the user's own hooks folder.
hooks=$(git -c core.fsmonitor=false -C "$repo" rev-parse --path-format=absolute --git-path hooks)
watched=("$wt/.git" "$common/config" "$common/config.worktree" "$common/info/attributes" "$common/hooks" "$hooks"
  "$admin/commondir" "$admin/gitdir" "$admin/config.worktree" "$own_admin/config.worktree"
  "$HOME/.gitconfig" "${XDG_CONFIG_HOME:-$HOME/.config}/git/config")
# Every config file git reads for this repository, includes too.
while IFS= read -r f; do [[ $f == /* ]] || f=$repo/$f; watched+=("$f"); done < <(
  g -C "$repo" config --list --show-origin --name-only | cut -f1 | sed -n 's/^file://p' | sort -u)
fingerprint() {
  local f
  for f in "${watched[@]}"; do
    if [[ -d $f ]]; then
      { find "$f" -printf '%p %y %m %l\n'; find "$f" -type f -exec sha256sum {} +; } | sort
    else
      sha256sum "$f" 2>&1
      stat -c '%n %a' "$f" 2>&1
    fi
  done
  return 0  # a missing file is part of the fingerprint, not an error
}
before=$(fingerprint)

brief="$(cat "$brief_file")

Uncommitted changes against HEAD (work in progress, already applied to these files) are in .delegate/changes.diff. Do not edit anything under .delegate/.

Use your file reading and writing tools; shell commands are not available, and git is not available."
# Headless agy stops with no output when a shell command is denied, so allow
# read-only ones; the brief above steers it to its file tools for the rest.
agy_settings='{"permissions":{"allow":["command(ls)","command(cat)","command(head)","command(tail)","command(grep)","command(wc)"]}}'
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

# The tool runs in its own session, killed as a whole when it ends or this script
# is stopped, so a process it left behind cannot change files after the check
# below. A process that starts a session of its own escapes this.
status=0
sidfile=$wt.sid
pid=
kill_session() {
  local sid
  sid=$(cat "$sidfile" 2>/dev/null) || sid=$pid
  [[ -z $sid ]] || pkill -KILL -s "$sid" 2>/dev/null || true
  rm -f "$sidfile"
}
trap 'kill_session' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
# shellcheck disable=SC2016
setsid --wait bash -c 'echo $$ >"$1"; shift; exec "$@"' _ "$sidfile" \
  timeout "${minutes}m" "${cmd[@]}" </dev/null >"$log" 2>&1 &
pid=$!
wait "$pid" || status=$?
kill_session

echo "tool:     $mode $tool $tier, model $model${effort:+ effort $effort} (tool exit $status)"
echo "worktree: $wt"
echo "log:      $log"
echo "sent:     HEAD, the uncommitted diff and $untracked untracked files"
[[ ${#skipped[@]} -eq 0 ]] || echo "not sent: nested repositories ${skipped[*]}"
if [[ $(fingerprint) != "$before" ]]; then
  echo "error: a git link or config file changed during the run: ${watched[*]}" >&2
  echo "Run no git command; the user inspects these files and restores them, then removes $wt." >&2
  exit 4
fi
# git diff --no-index shows symlinks as links and binary files as patches. It runs
# from a directory made after the tool ended, with discovery stopped there and no
# global or system config, so nothing the tool wrote is read as git config.
empty=$(mktemp -d "$base/diff.XXXXXX")
nodiff() {
  (cd "$empty" && GIT_CEILING_DIRECTORIES=$base GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    git diff --no-index "${plain[@]}" "$@" "$orig" "$wt")
}
# Exit 1 only means the trees differ.
patch_status=0 stat_status=0
nodiff --binary >"$wt.diff" || patch_status=$?
nodiff --numstat >"$wt.numstat" || stat_status=$?
rmdir "$empty"
if [[ $patch_status -gt 1 || $stat_status -gt 1 ]]; then
  echo "error: diff of the result failed (exit $patch_status, $stat_status); $wt.diff is incomplete" >&2
  exit 5
fi
changed=$(wc -l <"$wt.numstat")
if [[ $mode == edit ]]; then
  echo "diff:     $wt.diff ($changed files changed)"
  awk -F'\t' '$1 == "-" { print "binary:   " $3 }' "$wt.numstat"
elif [[ $changed -gt 0 ]]; then
  echo "warning: review run changed $changed files, see $wt.diff"
fi
rm -f "$wt.numstat"
# Exit codes 2 to 5 belong to this script, so any tool failure is 1.
[[ $status -eq 0 ]] || exit 1
exit 0
