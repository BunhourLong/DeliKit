#!/bin/sh
# Score run folders against the held-out suites.
# usage: sh score.sh <run-dir>...
# A plan run holds the four task folders; a single-task run is named <task>-<anything>.
here=$(cd "$(dirname "$0")" && pwd)
one() {
  suite=$here/heldout/$1
  [ -d "$suite" ] || suite=$here/../pilot/heldout/$1
  python3 "$here/../pilot/score.py" "$suite/heldout_test.py" "$2"
}
for d in "$@"; do
  n=$(basename "$d")
  if [ -f "$d/PLAN.md" ]; then
    for t in ignore semver jsonpatch split; do echo "$n $t $(one "$t" "$d/$t")"; done
  else
    echo "$n $(one "${n%%-*}" "$d")"
  fi
done
