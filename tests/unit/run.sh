#!/bin/sh
# The plain tests, their groups at the same time. Needs uv: https://docs.astral.sh/uv
cd "$(dirname "$0")" || exit 1
for group in Forecasts "Cooks Carryover" "Rest Pressed Beginning Phones Heat" "Stored Sensors Limit Long" "ByItself Thickness" Fire; do
  # shellcheck disable=SC2086
  uv run --no-project --python 3.14 --with numpy python test_cook.py $group & all="$all $!"
done
for file in packets report words; do
  uv run --no-project --python 3.14 --with numpy python test_$file.py & all="$all $!"
done
for one in $all; do wait "$one" || failed=1; done
exit ${failed:-0}
