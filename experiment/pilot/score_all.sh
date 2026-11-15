#!/bin/sh
# Score every saved run: delivered code, and the first/ snapshot when present.
cd "$(dirname "$0")"
for d in results/*; do
  n=$(basename "$d"); t=${n%%-*}
  first=-; [ -d "$d/first" ] && first=$(python3 score.py "$PWD/heldout/$t/heldout_test.py" "$d/first" | cut -d' ' -f1)
  echo "$n delivered $(python3 score.py "$PWD/heldout/$t/heldout_test.py" "$d") first $first"
done
