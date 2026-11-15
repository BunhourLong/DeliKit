#!/bin/sh
# Link the skill into every agent host found on this machine. Safe to run again.
# usage: sh install.sh
here=$(cd "$(dirname "$0")" && pwd)
found=
for host in "$HOME/.claude" "$HOME/.codex" "$HOME/.config/opencode" "$HOME/.agents"; do
  [ -d "$host" ] || continue
  found=1
  target=$host/skills/delikit
  # never replace something already there, whatever it points to
  if [ -e "$target" ] || [ -L "$target" ]; then echo "kept    $target"; continue; fi
  mkdir -p "$host/skills" && ln -s "$here/delikit" "$target" && echo "linked  $target"
done
[ -n "$found" ] || echo "no agent host folder found; copy $here/delikit into your host's skills folder"
