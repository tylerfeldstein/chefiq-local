#!/bin/sh
# Checks the notes of the version in the manifest against docs/developers/releasing.md. With "publish" it then makes the release on GitHub.
cd "$(dirname "$0")/.." || exit 1
version=$(sed -n 's/.*"version": "\(.*\)".*/\1/p' custom_components/chefiq_local/manifest.json) notes=docs/releases/$version.md bad=0
say() { echo "  $1"; bad=1; }
echo "Version $version"
if [ -f "$notes" ]; then
  for part in "What changes for you" "Good to know" "What you have to do" "Update, or go back"; do
    # the heading has to be there, with at least one line of text below it
    awk -v h="## $part" '$0 == h { on = 1; next } /^## / { on = 0 } on && NF { found = 1 } END { exit !found }' "$notes" || say "$notes has no part \"$part\", or it is empty"
  done
  awk '/^## / { exit } NF { found = 1 } END { exit !found }' "$notes" || say "$notes does not begin with what this release is about"
else
  say "$notes is missing"
fi
[ $bad = 0 ] || { echo "No release: docs/developers/releasing.md has the standard for the notes."; exit 1; }
[ "$1" = publish ] || { echo; cat "$notes"; exit; }
[ -z "$(git status --porcelain)" ] || { echo "There are changes that are not committed."; exit 1; }
[ "$(git branch --show-current)" = main ] || { echo "This is not main."; exit 1; }
repository=tylerfeldstein/chefiq-local
gh release view "$version" -R $repository >/dev/null 2>&1 && { echo "$version is published already."; exit 1; }
git push origin main && git push github main && gh release create "$version" -R $repository --target "$(git rev-parse HEAD)" --title "$version" --notes-file "$notes" || exit 1
[ "$(gh release view -R $repository --json tagName -q .tagName)" = "$version" ] && echo "$version is the latest release."
