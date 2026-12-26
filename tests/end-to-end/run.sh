#!/bin/sh
# The integration in a real Home Assistant with pretended thermometers, phones and a base station, driven as people do it, in Chrome too. Needs
# Docker, Node 24 and Chrome; nothing is installed. Each file has a house of its own (dev/house), and two of them run side by side, 8 minutes in all:
#   tests/end-to-end/run.sh                  all of them
#   tests/end-to-end/run.sh cooking page     some, one after the other
# Pictures of every step are left in the folders of the houses, chefiq-house-8129 and chefiq-house-8130 among the temporary files, or below HOUSE=/some/folder.
cd "$(dirname "$0")" || exit 1
folder=${HOUSE:-${TMPDIR:-/tmp}}
row() {   # the port, then the files. What a file says comes when it is done, so that nothing gets mixed
  port=$1 failed=0; shift
  for file in "$@"; do
    said=$(HOUSE_PORT=$port HOUSE=$folder/chefiq-house-$port node --test "$file.test.mjs" 2>&1) || failed=1
    printf '%s\n%s\n' "---- $file" "$said"
  done
  return $failed
}
[ $# -eq 0 ] || { row 8129 "$@"; exit; }
row 8130 day cooking station lasting & other=$!
row 8129 hard settings page; first=$?
wait $other && exit $first
