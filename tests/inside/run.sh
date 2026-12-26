#!/bin/sh
# The tests inside Home Assistant, in throwaway containers without a network, three at a time. Give the image that you run, if it is another one:
#   tests/inside/run.sh ghcr.io/home-assistant/home-assistant:2026.12
cd "$(dirname "$0")/../.." || exit 1
image=${1:-ghcr.io/home-assistant/home-assistant:stable}
for file in tests/inside/test_*.py; do echo "$file"; done |
  xargs -P 3 -I {} docker run --rm --init --network none --memory 700m -v "$PWD:/repository:ro" --entrypoint python3 "$image" /repository/{}
