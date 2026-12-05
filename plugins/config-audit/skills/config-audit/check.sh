#!/usr/bin/env bash
# Mechanical checks of the Claude configuration. One line per finding; no output means clean.
set -u
C="$HOME/.claude"
note() { printf '%s\n' "$*"; }

# CLAUDE.md files stay under 50 lines.
for f in "$C/CLAUDE.md" "$HOME"/*/CLAUDE.md; do
  [ -f "$f" ] || continue
  n=$(wc -l <"$f")
  [ "$n" -ge 50 ] && note "SIZE $f has $n lines (limit: under 50)"
done

# Memory: every file is in its MEMORY.md, every index entry has a file, every [[link]] resolves.
for m in "$C"/projects/*/memory; do
  [ -d "$m" ] || continue
  for f in "$m"/*.md; do
    [ -f "$f" ] || continue
    b=$(basename "$f")
    [ "$b" = MEMORY.md ] && continue
    grep -q "($b)" "$m/MEMORY.md" 2>/dev/null || note "MEMORY $m: $b is not in MEMORY.md"
  done
  if [ -f "$m/MEMORY.md" ]; then
    grep -o '([A-Za-z0-9_.-]*\.md)' "$m/MEMORY.md" | tr -d '()' | while read -r b; do
      [ -f "$m/$b" ] || note "MEMORY $m: MEMORY.md points to missing $b"
    done
  fi
done
names=$(grep -rh '^name:' "$C"/projects/*/memory/*.md 2>/dev/null | sed 's/name: *//')
grep -roh '\[\[[^]]*\]\]' "$C"/projects/*/memory 2>/dev/null | sort -u | tr -d '[]' | while read -r l; do
  printf '%s\n' "$names" | grep -qx "$l" || note "LINK [[$l]] has no memory with that name"
done

# Memory that records "Verified at HEAD <sha>" is stale when its repo has newer commits.
for pdir in "$C"/projects/*/; do
  name=$(basename "$pdir")
  repo=""
  for d in "$HOME"/*/; do
    p=${d%/}
    [ "${p//\//-}" = "$name" ] && repo=$p
  done
  { [ -n "$repo" ] && [ -d "$repo/.git" ]; } || continue
  for f in "$pdir"memory/*.md; do
    [ -f "$f" ] || continue
    sha=$(grep -o 'Verified at HEAD `[0-9a-f]\{7,\}`' "$f" | head -1 | grep -o '[0-9a-f]\{7,\}')
    [ -n "$sha" ] || continue
    if n=$(git -C "$repo" rev-list --count "$sha..HEAD" 2>/dev/null); then
      [ "$n" -gt 0 ] && note "STALE $f: $n commits in $repo since $sha"
    else
      note "STALE $f: $sha is not in $repo"
    fi
  done
done

# Settings files parse.
for f in "$C/settings.json" "$HOME"/*/.claude/settings.json "$HOME"/*/.claude/settings.local.json; do
  [ -f "$f" ] || continue
  jq -e . "$f" >/dev/null 2>&1 || note "JSON $f does not parse"
done

# Agents: file name matches `name:`, and guides/agents.md mentions each one.
for f in "$C"/agents/*.md; do
  [ -f "$f" ] || continue
  n=$(sed -n 's/^name: //p' "$f" | head -1)
  [ "$n" = "$(basename "$f" .md)" ] || note "AGENT $f: name '$n' differs from the file name"
  [ -f "$C/guides/agents.md" ] || continue
  grep -q "\`$n\`" "$C/guides/agents.md" || note "AGENT $n is not mentioned in guides/agents.md"
done

# Rules without `paths` load every session.
for f in "$C"/rules/*.md; do
  [ -f "$f" ] || continue
  grep -q '^paths:' "$f" || note "RULE $f has no paths, so it loads every session"
done

# Files named in the global config exist.
grep -rhoE '(rules|guides)/[a-z-]+\.md' "$C/CLAUDE.md" "$C/rules" "$C/guides" "$C/agents" 2>/dev/null | sort -u | while read -r r; do
  [ -f "$C/$r" ] || note "REF $r is named in the config but does not exist"
done

# Installed plugins that are not enabled.
jq -r '.plugins | keys[]' "$C/plugins/installed_plugins.json" 2>/dev/null | while read -r p; do
  jq -e --arg p "$p" '.enabledPlugins[$p] == true' "$C/settings.json" >/dev/null 2>&1 || note "PLUGIN $p is installed but not enabled"
done
