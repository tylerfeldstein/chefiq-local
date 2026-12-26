#!/bin/sh
# The tests inside Home Assistant, in three throwaway containers without a network. Give the image that you run, if it is another one:
#   tests/inside/run.sh ghcr.io/home-assistant/home-assistant:2026.12
cd "$(dirname "$0")/../.." || exit 1
image=${1:-ghcr.io/home-assistant/home-assistant:stable}
for group in managing cooking robust; do
  docker run --rm --network none --memory 700m -v "$PWD:/repository:ro" --entrypoint python3 "$image" /repository/tests/inside/test_$group.py & all="$all $!"
done
for one in $all; do wait "$one" || failed=1; done
exit ${failed:-0}
