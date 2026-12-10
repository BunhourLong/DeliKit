#!/bin/sh
# Link every skill in skills/ into each agent host found on this machine. Safe to run again.
# usage: sh install.sh
here=$(cd "$(dirname "$0")" && pwd)
found=
rc=0
for host in "$HOME/.claude" "$HOME/.codex" "$HOME/.config/opencode" "$HOME/.agents" "$HOME/.gemini" "$HOME/.t3/userdata/providers/antigravity"/*/config; do
  [ -d "$host" ] || continue
  found=1
  if ! mkdir -p "$host/skills"; then rc=1; continue; fi
  for skill in "$here"/skills/*; do
    [ -f "$skill/SKILL.md" ] || continue
    name=$(basename "$skill")
    target=$host/skills/$name
    # repair a stale link left from the old top-level delikit/ layout
    if [ -L "$target" ]; then
      old=$(readlink "$target")
      if [ "${old%/}" = "$here/$name" ]; then
        if rm "$target" && ln -s "$skill" "$target"; then echo "updated $target"; else rc=1; fi
        continue
      fi
      if [ ! -e "$target" ]; then echo "broken  $target (dangling link; not overwritten)"; continue; fi
      echo "kept    $target"
      continue
    fi
    # never replace something already there
    if [ -e "$target" ]; then echo "kept    $target"; continue; fi
    if ln -s "$skill" "$target"; then echo "linked  $target"; else rc=1; fi
  done
done
[ -n "$found" ] || echo "no agent host folder found; copy $here/skills/* into your host's skills folder"
exit "$rc"
